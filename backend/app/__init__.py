"""Flask application factory for the Aavas BSA Analyser backend."""

import logging
from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException
from app.config import Config
from app.extensions import cors, db


def create_app(config_class=Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Configure safe logging (avoid logging request bodies or customer narrations)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    db.init_app(app)
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
        supports_credentials=True,
    )

    # Register blueprints
    from app.routes.auth import auth_bp
    from app.routes.dashboard import dashboard_bp
    from app.routes.statements import statements_bp
    from app.routes.transactions import transactions_bp
    from app.routes.analysis import analysis_bp
    from app.routes.reports import reports_bp
    from app.routes.settings import settings_bp

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(dashboard_bp, url_prefix="/api/dashboard")
    app.register_blueprint(statements_bp, url_prefix="/api/statements")
    app.register_blueprint(transactions_bp, url_prefix="/api")
    app.register_blueprint(analysis_bp, url_prefix="/api")
    app.register_blueprint(reports_bp, url_prefix="/api")
    app.register_blueprint(settings_bp, url_prefix="/api/settings")

    @app.route("/api/health", methods=["GET"])
    def health():
        return jsonify({
            "status": "ok",
            "service": "Aavas BSA Analyser API",
            "ollama_enabled": app.config["OLLAMA_ENABLED"],
            "ollama_model": app.config["OLLAMA_MODEL"],
        })

    # Global error handlers (never expose tracebacks/secrets)
    @app.errorhandler(413)
    def file_too_large(_e):
        return jsonify({"error": f"Uploaded file exceeds maximum limit of {app.config['MAX_UPLOAD_MB']} MB."}), 413

    @app.errorhandler(HTTPException)
    def handle_http_exception(e: HTTPException):
        return jsonify({"error": e.description or "Request error."}), e.code

    @app.errorhandler(Exception)
    def handle_unexpected_exception(e: Exception):
        app.logger.error("Unhandled server error: %s", type(e).__name__)
        return jsonify({"error": "An internal server error occurred."}), 500

    with app.app_context():
        db.create_all()
        if app.config.get("SEED_DEFAULT_USERS"):
            _seed_default_users(app)

    return app


def _seed_default_users(app: Flask):
    from app.models import User
    from app.utils.auth import hash_password

    defaults = [
        (
            app.config["DEFAULT_ADMIN_USERNAME"],
            "admin@aavas-bsa.internal",
            "BSA Administrator",
            app.config["DEFAULT_ADMIN_PASSWORD"],
            "admin",
        ),
        (
            app.config["DEFAULT_ANALYST_USERNAME"],
            "analyst@aavas-bsa.internal",
            "Credit Analyst",
            app.config["DEFAULT_ANALYST_PASSWORD"],
            "analyst",
        ),
    ]
    created = False
    for username, email, full_name, password, role in defaults:
        if not User.query.filter_by(username=username).first():
            db.session.add(
                User(
                    username=username,
                    email=email,
                    full_name=full_name,
                    password_hash=hash_password(password),
                    role=role,
                    is_active=True,
                )
            )
            created = True
    if created:
        db.session.commit()
