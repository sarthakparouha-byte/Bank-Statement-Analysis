"""Transaction listing, filtering, manual correction, and validation endpoints."""

import json
from flask import Blueprint, g, jsonify, request
from pydantic import ValidationError
from app.extensions import db
from app.models import BankStatement, Transaction
from app.services.categorizer import ALL_CATEGORIES
from app.services.validator import validate_transactions
from app.utils.auth import log_audit, require_auth
from app.utils.formatters import parse_indian_date
from app.utils.schemas import TransactionUpdateSchema

transactions_bp = Blueprint("transactions", __name__)


@transactions_bp.route("/categories", methods=["GET"])
@require_auth
def list_categories():
    return jsonify({"categories": ALL_CATEGORIES})


@transactions_bp.route("/statements/<int:statement_id>/transactions", methods=["GET"])
@require_auth
def list_transactions(statement_id: int):
    stmt = db.session.get(BankStatement, statement_id)
    if not stmt:
        return jsonify({"error": "Statement not found."}), 404

    query = Transaction.query.filter_by(statement_id=statement_id)

    search = (request.args.get("search") or "").strip()
    if search:
        like = f"%{search}%"
        query = query.filter(
            (Transaction.narration.ilike(like))
            | (Transaction.reference_number.ilike(like))
            | (Transaction.counterparty.ilike(like))
        )

    category = (request.args.get("category") or "").strip().upper()
    if category and category != "ALL":
        query = query.filter(Transaction.category == category)

    tx_type = (request.args.get("type") or "").strip().upper()
    if tx_type in {"CREDIT", "DEBIT"}:
        query = query.filter(Transaction.transaction_type == tx_type)

    val_status = (request.args.get("validation_status") or "").strip().upper()
    if val_status and val_status != "ALL":
        query = query.filter(Transaction.validation_status == val_status)

    sort_by = request.args.get("sort_by", "transaction_date")
    sort_dir = request.args.get("sort_dir", "asc").lower()
    allowed_sort = {
        "transaction_date": Transaction.transaction_date,
        "debit": Transaction.debit,
        "credit": Transaction.credit,
        "balance": Transaction.balance,
        "category": Transaction.category,
        "confidence": Transaction.confidence,
        "validation_status": Transaction.validation_status,
        "row_index": Transaction.row_index,
    }
    col = allowed_sort.get(sort_by, Transaction.transaction_date)
    if sort_dir == "desc":
        query = query.order_by(col.desc(), Transaction.row_index.desc())
    else:
        query = query.order_by(col.asc(), Transaction.row_index.asc())

    page = max(1, int(request.args.get("page", 1)))
    per_page = min(500, max(1, int(request.args.get("per_page", 50))))
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)

    return jsonify({
        "items": [t.to_dict() for t in pagination.items],
        "total": pagination.total,
        "page": pagination.page,
        "per_page": pagination.per_page,
        "pages": pagination.pages,
    })


@transactions_bp.route("/transactions/<int:tx_id>", methods=["PUT"])
@require_auth
def update_transaction(tx_id: int):
    tx = db.session.get(Transaction, tx_id)
    if not tx:
        return jsonify({"error": "Transaction not found."}), 404

    payload = request.get_json(silent=True) or {}
    try:
        data = TransactionUpdateSchema.model_validate(payload)
    except ValidationError as exc:
        return jsonify({"error": "Invalid transaction update payload.", "details": exc.errors()}), 400

    # Preserve originally extracted values before the very first edit
    if not tx.original_values_json:
        tx.original_values_json = json.dumps({
            "transaction_date": tx.transaction_date.isoformat() if tx.transaction_date else None,
            "narration": tx.original_narration,
            "reference_number": tx.reference_number,
            "debit": tx.debit,
            "credit": tx.credit,
            "balance": tx.balance,
            "category": tx.category,
        })

    changed_fields = []
    if data.transaction_date is not None:
        parsed_d = parse_indian_date(data.transaction_date)
        if parsed_d is None:
            return jsonify({"error": "Invalid transaction_date format."}), 400
        tx.transaction_date = parsed_d
        changed_fields.append("transaction_date")

    if data.narration is not None:
        tx.narration = data.narration.strip()
        changed_fields.append("narration")

    if data.reference_number is not None:
        tx.reference_number = data.reference_number.strip() or None
        changed_fields.append("reference_number")

    if data.debit is not None:
        tx.debit = round(float(data.debit), 2)
        changed_fields.append("debit")

    if data.credit is not None:
        tx.credit = round(float(data.credit), 2)
        changed_fields.append("credit")

    if "balance" in payload:
        tx.balance = round(float(data.balance), 2) if data.balance is not None else None
        changed_fields.append("balance")

    if data.debit is not None or data.credit is not None:
        tx.transaction_type = "CREDIT" if float(tx.credit or 0) > float(tx.debit or 0) else "DEBIT"

    if data.category is not None:
        tx.category = data.category.strip().upper()
        tx.confidence = 1.0  # Human-verified category
        changed_fields.append("category")

    if data.is_flagged is not None:
        tx.is_flagged = data.is_flagged
        if data.is_flagged:
            tx.validation_status = "FLAGGED"
        changed_fields.append("is_flagged")

    if data.validation_status is not None:
        tx.validation_status = data.validation_status
        changed_fields.append("validation_status")

    if data.edit_notes is not None:
        tx.edit_notes = data.edit_notes.strip()

    tx.is_edited = True
    db.session.commit()

    log_audit(
        "TRANSACTION_UPDATED",
        "transaction",
        tx.id,
        details={"statement_id": tx.statement_id, "changed_fields": changed_fields},
    )

    return jsonify({"transaction": tx.to_dict()})


@transactions_bp.route("/statements/<int:statement_id>/validate", methods=["POST"])
@require_auth
def revalidate_statement(statement_id: int):
    stmt = db.session.get(BankStatement, statement_id)
    if not stmt:
        return jsonify({"error": "Statement not found."}), 404

    tx_rows = Transaction.query.filter_by(statement_id=statement_id).order_by(Transaction.row_index.asc()).all()
    if not tx_rows:
        return jsonify({"error": "No transactions found to validate."}), 400

    tx_dicts = [t.to_dict() for t in tx_rows]
    notes = json.loads(stmt.extraction_notes_json) if stmt.extraction_notes_json else []
    validated, val_summary = validate_transactions(
        tx_dicts,
        opening_balance=stmt.opening_balance,
        closing_balance=stmt.closing_balance,
        extraction_notes=notes,
    )

    for model, vdict in zip(tx_rows, validated):
        model.is_duplicate = vdict["is_duplicate"]
        if not model.is_flagged:
            model.validation_status = vdict["validation_status"]
        model.validation_notes = vdict["validation_notes"]

    stmt.validation_summary_json = json.dumps(val_summary)
    db.session.commit()

    log_audit("STATEMENT_VALIDATED", "bank_statement", stmt.id, details={"status": val_summary.get("reconciliation_status")})
    return jsonify({"validation_summary": val_summary})
