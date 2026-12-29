"""Dashboard metrics and recent analysis endpoints."""

from flask import Blueprint, jsonify
from app.extensions import db
from app.models import BankStatement, Transaction
from app.utils.auth import require_auth

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/stats", methods=["GET"])
@require_auth
def get_stats():
    total_statements = BankStatement.query.count()
    total_transactions = db.session.query(db.func.count(Transaction.id)).scalar() or 0
    awaiting_review = BankStatement.query.filter(
        BankStatement.processing_status.in_(["NEEDS_REVIEW", "UPLOADED"])
    ).count()
    completed = BankStatement.query.filter_by(processing_status="COMPLETED").count()
    failed = BankStatement.query.filter_by(processing_status="FAILED").count()
    in_progress = BankStatement.query.filter(
        BankStatement.processing_status.in_(
            ["EXTRACTING", "PARSING", "VALIDATING", "CATEGORISING", "ANALYSING", "AI_INTERPRETING"]
        )
    ).count()

    return jsonify({
        "total_statements": total_statements,
        "total_transactions": int(total_transactions),
        "awaiting_review": awaiting_review,
        "completed_analyses": completed,
        "failed_analyses": failed,
        "in_progress": in_progress,
    })


@dashboard_bp.route("/recent-analyses", methods=["GET"])
@require_auth
def get_recent_analyses():
    statements = (
        BankStatement.query.order_by(BankStatement.created_at.desc()).limit(10).all()
    )
    return jsonify({
        "items": [s.to_dict(include_counts=True) for s in statements],
    })
