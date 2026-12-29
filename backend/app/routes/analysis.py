"""Financial analysis & LLM interpretation endpoints."""

from flask import Blueprint, current_app, jsonify, request
from app.extensions import db
from app.models import AnalysisResult, BankStatement
from app.services.pipeline import rerun_analysis_for_statement
from app.utils.auth import log_audit, require_auth

analysis_bp = Blueprint("analysis", __name__)


@analysis_bp.route("/statements/<int:statement_id>/analyse", methods=["POST"])
@require_auth
def run_analysis(statement_id: int):
    stmt = db.session.get(BankStatement, statement_id)
    if not stmt:
        return jsonify({"error": "Statement not found."}), 404

    if stmt.transactions.count() == 0:
        return jsonify({"error": "No extracted transactions available. Process the statement first."}), 400

    payload = request.get_json(silent=True) or {}
    run_llm = bool(payload.get("run_llm", True))

    app_obj = current_app._get_current_object()
    result_dict = rerun_analysis_for_statement(app_obj, stmt.id, run_llm=run_llm)
    if not result_dict:
        return jsonify({"error": "Unable to complete analysis."}), 500

    log_audit("ANALYSIS_EXECUTED", "bank_statement", stmt.id, details={"llm_status": result_dict.get("llm_status")})
    return jsonify({"analysis_result": result_dict})


@analysis_bp.route("/statements/<int:statement_id>/analysis", methods=["GET"])
@require_auth
def get_analysis(statement_id: int):
    stmt = db.session.get(BankStatement, statement_id)
    if not stmt:
        return jsonify({"error": "Statement not found."}), 404

    latest = AnalysisResult.query.filter_by(statement_id=statement_id).order_by(AnalysisResult.created_at.desc()).first()
    if not latest:
        return jsonify({"error": "No analysis available yet for this statement."}), 404

    return jsonify({
        "statement": stmt.to_dict(include_counts=True),
        "analysis_result": latest.to_dict(),
    })
