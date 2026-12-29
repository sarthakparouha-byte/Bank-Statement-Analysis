"""System status, Ollama health, audit logs, and admin user management endpoints."""

import os
from flask import Blueprint, current_app, jsonify, request
from app.ai.llm_analyzer import check_ollama_health
from app.extensions import db
from app.models import AuditLog, User
from app.parsers.ocr_parser import _resolve_tesseract_cmd
from app.utils.auth import hash_password, log_audit, require_auth, require_role

settings_bp = Blueprint("settings", __name__)


@settings_bp.route("/status", methods=["GET"])
@require_auth
def system_status():
    ollama = check_ollama_health(
        current_app.config["OLLAMA_BASE_URL"],
        current_app.config["OLLAMA_MODEL"],
        timeout=3,
    ) if current_app.config["OLLAMA_ENABLED"] else {
        "reachable": False,
        "configured_model": current_app.config["OLLAMA_MODEL"],
        "model_available": False,
        "installed_models": [],
        "disabled": True,
    }

    tess_cmd = _resolve_tesseract_cmd(current_app.config.get("TESSERACT_CMD", ""))
    tess_available = os.path.exists(tess_cmd) if os.path.isabs(tess_cmd) else False
    if not tess_available:
        import shutil
        tess_available = shutil.which("tesseract") is not None

    return jsonify({
        "ollama": ollama,
        "ollama_enabled": current_app.config["OLLAMA_ENABLED"],
        "ollama_base_url": current_app.config["OLLAMA_BASE_URL"],
        "ollama_model": current_app.config["OLLAMA_MODEL"],
        "ocr": {
            "tesseract_available": tess_available,
            "dpi": current_app.config["OCR_DPI"],
        },
        "storage": {
            "max_upload_mb": current_app.config["MAX_UPLOAD_MB"],
            "retention_days": current_app.config["RETENTION_DAYS"],
            "database_engine": current_app.config["SQLALCHEMY_DATABASE_URI"].split(":")[0],
        },
    })


@settings_bp.route("/audit-logs", methods=["GET"])
@require_role("admin")
def get_audit_logs():
    limit = min(200, max(1, int(request.args.get("limit", 50))))
    logs = AuditLog.query.order_by(AuditLog.timestamp.desc()).limit(limit).all()
    return jsonify({"items": [l.to_dict() for l in logs]})


@settings_bp.route("/users", methods=["GET"])
@require_role("admin")
def list_users():
    users = User.query.order_by(User.created_at.asc()).all()
    return jsonify({"items": [u.to_dict() for u in users]})


@settings_bp.route("/users", methods=["POST"])
@require_role("admin")
def create_user():
    payload = request.get_json(silent=True) or {}
    username = str(payload.get("username") or "").strip()
    password = str(payload.get("password") or "")
    email = str(payload.get("email") or "").strip() or None
    full_name = str(payload.get("full_name") or username).strip()
    role = str(payload.get("role") or "analyst").strip().lower()

    if not username or len(password) < 8:
        return jsonify({"error": "Username is required and password must be at least 8 characters."}), 400
    if role not in {"admin", "analyst", "viewer"}:
        return jsonify({"error": "Role must be admin, analyst, or viewer."}), 400
    if User.query.filter_by(username=username).first():
        return jsonify({"error": "Username already exists."}), 409

    user = User(
        username=username,
        email=email,
        full_name=full_name,
        password_hash=hash_password(password),
        role=role,
        is_active=True,
    )
    db.session.add(user)
    db.session.commit()
    log_audit("USER_CREATED", "user", user.id, details={"role": role})
    return jsonify({"user": user.to_dict()}), 201
