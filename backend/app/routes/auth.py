"""Authentication endpoints."""

from flask import Blueprint, g, jsonify, request
from app.models import User
from app.utils.auth import create_access_token, log_audit, require_auth, verify_password

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["POST"])
def login():
    payload = request.get_json(silent=True) or {}
    identifier = str(payload.get("username") or payload.get("email") or "").strip()
    password = str(payload.get("password") or "")

    if not identifier or not password:
        return jsonify({"error": "Username/email and password are required."}), 400

    user = User.query.filter(
        (User.username == identifier) | (User.email == identifier)
    ).first()

    if not user or not user.is_active or not verify_password(password, user.password_hash):
        log_audit("LOGIN_FAILED", "user", None, details={"identifier": identifier[:60]}, user_id=None)
        return jsonify({"error": "Invalid credentials. Please check your username and password."}), 401

    token = create_access_token(user)
    log_audit("LOGIN_SUCCESS", "user", user.id, details={"role": user.role}, user_id=user.id)
    return jsonify({
        "token": token,
        "user": user.to_dict(),
    })


@auth_bp.route("/logout", methods=["POST"])
@require_auth
def logout():
    log_audit("LOGOUT", "user", g.current_user.id)
    return jsonify({"message": "Logged out successfully."})


@auth_bp.route("/me", methods=["GET"])
@require_auth
def me():
    return jsonify({"user": g.current_user.to_dict()})
