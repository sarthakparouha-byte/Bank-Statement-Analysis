"""Bank statement upload, listing, processing, status, preview, and deletion endpoints."""

import os
import uuid
from pathlib import Path
from flask import Blueprint, current_app, g, jsonify, request, send_file
from werkzeug.utils import secure_filename
from app.extensions import db
from app.models import BankStatement, Customer
from app.services.pipeline import run_statement_pipeline, start_pipeline_async
from app.utils.auth import log_audit, require_auth
from app.utils.formatters import safe_resolve_upload_path

statements_bp = Blueprint("statements", __name__)


def _allowed_file(filename: str) -> bool:
    if "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in current_app.config["ALLOWED_EXTENSIONS"]


@statements_bp.route("/upload", methods=["POST"])
@require_auth
def upload_statement():
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded. Attach a PDF, CSV, or XLSX statement."}), 400

    file = request.files["file"]
    if not file or not file.filename:
        return jsonify({"error": "Empty filename provided."}), 400

    original_name = secure_filename(file.filename)
    if not original_name or not _allowed_file(original_name):
        return jsonify({"error": "Unsupported file type. Allowed formats: PDF, CSV, XLSX, XLS."}), 400

    customer_ref = (request.form.get("customer_reference") or "").strip()
    customer_name = (request.form.get("customer_name") or "").strip() or None
    app_ref = (request.form.get("application_reference") or "").strip() or None
    bank_name = (request.form.get("bank_name") or "").strip() or "Unknown Bank"
    account_type = (request.form.get("account_type") or "SAVINGS").strip().upper()
    expected_period = (request.form.get("statement_period") or "").strip() or None
    auto_process = (request.form.get("auto_process") or "false").lower() in ("1", "true", "yes")

    if not customer_ref:
        return jsonify({"error": "Customer name or internal customer reference is required."}), 400

    # Find or create customer (allows multiple statements & bank accounts per customer)
    customer = Customer.query.filter_by(customer_reference=customer_ref).first()
    if not customer:
        customer = Customer(
            customer_reference=customer_ref,
            customer_name=customer_name or customer_ref,
            application_reference=app_ref,
        )
        db.session.add(customer)
        db.session.flush()
    else:
        if customer_name and not customer.customer_name:
            customer.customer_name = customer_name
        if app_ref and not customer.application_reference:
            customer.application_reference = app_ref

    ext = original_name.rsplit(".", 1)[1].lower()
    stored_name = f"{uuid.uuid4().hex}.{ext}"
    upload_path = safe_resolve_upload_path(current_app.config["UPLOAD_FOLDER"], stored_name)
    file.save(str(upload_path))
    file_size = os.path.getsize(str(upload_path))

    if file_size == 0:
        upload_path.unlink(missing_ok=True)
        return jsonify({"error": "Uploaded file is empty."}), 400

    statement = BankStatement(
        customer_id=customer.id,
        uploaded_by_id=g.current_user.id,
        bank_name=bank_name,
        account_type=account_type,
        expected_period=expected_period,
        original_filename=original_name,
        stored_filename=stored_name,
        file_path=str(upload_path),
        file_type=ext,
        file_size=file_size,
        processing_status="UPLOADED",
        processing_stage="Uploaded document",
        processing_progress=10,
    )
    db.session.add(statement)
    db.session.commit()

    log_audit(
        "STATEMENT_UPLOADED",
        "bank_statement",
        statement.id,
        details={"file_type": ext, "file_size": file_size, "customer_ref": customer_ref},
    )

    if auto_process:
        app_obj = current_app._get_current_object()
        start_pipeline_async(app_obj, statement.id, run_llm=True)

    return jsonify({"statement": statement.to_dict(include_counts=True)}), 201


@statements_bp.route("", methods=["GET"])
@require_auth
def list_statements():
    search = (request.args.get("search") or "").strip()
    status = (request.args.get("status") or "").strip().upper()
    customer_ref = (request.args.get("customer_reference") or "").strip()
    page = max(1, int(request.args.get("page", 1)))
    per_page = min(100, max(1, int(request.args.get("per_page", 20))))

    query = BankStatement.query.join(Customer)
    if search:
        like = f"%{search}%"
        query = query.filter(
            (Customer.customer_reference.ilike(like))
            | (Customer.customer_name.ilike(like))
            | (Customer.application_reference.ilike(like))
            | (BankStatement.bank_name.ilike(like))
            | (BankStatement.original_filename.ilike(like))
        )
    if status and status != "ALL":
        query = query.filter(BankStatement.processing_status == status)
    if customer_ref:
        query = query.filter(Customer.customer_reference == customer_ref)

    pagination = query.order_by(BankStatement.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    return jsonify({
        "items": [s.to_dict(include_counts=True) for s in pagination.items],
        "total": pagination.total,
        "page": pagination.page,
        "per_page": pagination.per_page,
        "pages": pagination.pages,
    })


@statements_bp.route("/<int:statement_id>", methods=["GET"])
@require_auth
def get_statement(statement_id: int):
    stmt = db.session.get(BankStatement, statement_id)
    if not stmt:
        return jsonify({"error": "Statement not found."}), 404
    return jsonify({"statement": stmt.to_dict(include_counts=True)})


@statements_bp.route("/<int:statement_id>/file", methods=["GET"])
@require_auth
def download_original_file(statement_id: int):
    stmt = db.session.get(BankStatement, statement_id)
    if not stmt:
        return jsonify({"error": "Statement not found."}), 404
    try:
        safe_path = safe_resolve_upload_path(current_app.config["UPLOAD_FOLDER"], stmt.stored_filename)
    except ValueError:
        return jsonify({"error": "Invalid file path."}), 400
    if not safe_path.exists():
        return jsonify({"error": "Stored document file no longer exists."}), 404
    return send_file(str(safe_path), download_name=stmt.original_filename, as_attachment=False)


@statements_bp.route("/<int:statement_id>/process", methods=["POST"])
@require_auth
def process_statement(statement_id: int):
    stmt = db.session.get(BankStatement, statement_id)
    if not stmt:
        return jsonify({"error": "Statement not found."}), 404

    payload = request.get_json(silent=True) or {}
    run_sync = bool(payload.get("sync", False))
    run_llm = bool(payload.get("run_llm", True))

    app_obj = current_app._get_current_object()
    log_audit("STATEMENT_PROCESS_STARTED", "bank_statement", stmt.id, details={"sync": run_sync, "run_llm": run_llm})

    if run_sync:
        run_statement_pipeline(app_obj, stmt.id, run_llm=run_llm)
        db.session.refresh(stmt)
        return jsonify({"statement": stmt.to_dict(include_counts=True)})

    start_pipeline_async(app_obj, stmt.id, run_llm=run_llm)
    return jsonify({
        "message": "Statement processing started.",
        "statement": stmt.to_dict(include_counts=True),
    }), 202


@statements_bp.route("/<int:statement_id>/status", methods=["GET"])
@require_auth
def get_processing_status(statement_id: int):
    stmt = db.session.get(BankStatement, statement_id)
    if not stmt:
        return jsonify({"error": "Statement not found."}), 404
    return jsonify({
        "id": stmt.id,
        "processing_status": stmt.processing_status,
        "processing_stage": stmt.processing_stage,
        "processing_progress": stmt.processing_progress,
        "error_message": stmt.error_message,
        "is_ocr_used": stmt.is_ocr_used,
        "file_type": stmt.file_type,
        "transaction_count": stmt.transactions.count(),
    })


@statements_bp.route("/<int:statement_id>", methods=["DELETE"])
@require_auth
def delete_statement(statement_id: int):
    stmt = db.session.get(BankStatement, statement_id)
    if not stmt:
        return jsonify({"error": "Statement not found."}), 404

    if g.current_user.role not in ("admin", "analyst"):
        return jsonify({"error": "Insufficient permissions to delete statements."}), 403

    try:
        safe_path = safe_resolve_upload_path(current_app.config["UPLOAD_FOLDER"], stmt.stored_filename)
        if safe_path.exists():
            safe_path.unlink(missing_ok=True)
    except ValueError:
        pass

    stmt_id = stmt.id
    db.session.delete(stmt)
    db.session.commit()
    log_audit("STATEMENT_DELETED", "bank_statement", stmt_id)
    return jsonify({"message": "Statement and associated data deleted."})
