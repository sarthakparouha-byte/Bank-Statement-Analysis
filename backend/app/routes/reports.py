"""PDF and Excel BSA report download endpoints."""

import json
import re
from flask import Blueprint, jsonify, send_file
from app.extensions import db
from app.models import AnalysisResult, BankStatement, Transaction
from app.reports import generate_excel_report, generate_pdf_report
from app.utils.auth import log_audit, require_auth

reports_bp = Blueprint("reports", __name__)


def _safe_filename(prefix: str, ref: str, ext: str) -> str:
    clean_ref = re.sub(r"[^A-Za-z0-9_\-]", "_", ref or "statement")[:40]
    return f"{prefix}_{clean_ref}.{ext}"


def _load_report_context(statement_id: int):
    stmt = db.session.get(BankStatement, statement_id)
    if not stmt:
        return None, None, None, (jsonify({"error": "Statement not found."}), 404)
    latest = AnalysisResult.query.filter_by(statement_id=statement_id).order_by(AnalysisResult.created_at.desc()).first()
    if not latest:
        return None, None, None, (jsonify({"error": "Run financial analysis before downloading reports."}), 400)
    tx_rows = Transaction.query.filter_by(statement_id=statement_id).order_by(Transaction.transaction_date.asc(), Transaction.row_index.asc()).all()
    return stmt, json.loads(latest.analysis_json), [t.to_dict() for t in tx_rows], None


@reports_bp.route("/statements/<int:statement_id>/report/pdf", methods=["GET"])
@require_auth
def download_pdf_report(statement_id: int):
    stmt, analysis, txns, err = _load_report_context(statement_id)
    if err:
        return err

    pdf_buffer = generate_pdf_report(stmt.to_dict(include_counts=True), analysis, txns)
    fname = _safe_filename("AAVAS_BSA_Report", stmt.customer.customer_reference if stmt.customer else str(stmt.id), "pdf")
    log_audit("REPORT_PDF_DOWNLOADED", "bank_statement", stmt.id)
    return send_file(
        pdf_buffer,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=fname,
    )


@reports_bp.route("/statements/<int:statement_id>/report/excel", methods=["GET"])
@require_auth
def download_excel_report(statement_id: int):
    stmt, analysis, txns, err = _load_report_context(statement_id)
    if err:
        return err

    xlsx_buffer = generate_excel_report(stmt.to_dict(include_counts=True), analysis, txns)
    fname = _safe_filename("AAVAS_BSA_Report", stmt.customer.customer_reference if stmt.customer else str(stmt.id), "xlsx")
    log_audit("REPORT_EXCEL_DOWNLOADED", "bank_statement", stmt.id)
    return send_file(
        xlsx_buffer,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name=fname,
    )
