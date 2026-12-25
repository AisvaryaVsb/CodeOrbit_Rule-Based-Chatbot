"""Main Flask application factory and entry point for RuleWise AI."""

from __future__ import annotations

import uuid

from flask import Flask, jsonify, render_template, session

from chatbot.response_engine import ResponseEngine
from config import Config
from database.db import DatabaseManager
from routes.admin_routes import admin_bp
from routes.analytics_routes import analytics_bp
from routes.chat_routes import chat_bp
from routes.history_routes import history_bp


def create_app(config_object: type[Config] = Config) -> Flask:
    """Create and configure the RuleWise AI Flask application."""
    app = Flask(__name__)
    app.config.from_object(config_object)

    db = DatabaseManager(
        db_path=app.config["DATABASE_PATH"],
        rules_dir=app.config["RULES_DIR"],
    )
    db.init_db(
        default_admin_user=app.config["DEFAULT_ADMIN_USERNAME"],
        default_admin_pass=app.config["DEFAULT_ADMIN_PASSWORD"],
    )

    engine = ResponseEngine(
        rules_dir=app.config["RULES_DIR"],
        rule_provider=lambda: db.list_rules(include_disabled=True),
    )

    app.extensions["db"] = db
    app.extensions["engine"] = engine

    app.register_blueprint(chat_bp)
    app.register_blueprint(history_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(admin_bp)

    @app.context_processor
    def inject_global_context():
        if "session_key" not in session:
            session["session_key"] = str(uuid.uuid4())
        settings = db.get_settings(str(session["session_key"]))
        return {
            "app_name": app.config["APP_NAME"],
            "app_tagline": app.config["APP_TAGLINE"],
            "user_settings": settings,
            "is_admin": bool(session.get("is_admin")),
            "admin_user": session.get("admin_user"),
        }

    # ------------------------------------------------------------------
    # Frontend Page Routes
    # ------------------------------------------------------------------
    @app.route("/")
    def index():
        return render_template("index.html", active_page="dashboard")

    @app.route("/chat")
    def chat_page():
        return render_template("chat.html", active_page="chat")

    @app.route("/history")
    def history_page():
        return render_template("history.html", active_page="history")

    @app.route("/analytics")
    def analytics_page():
        return render_template("analytics.html", active_page="analytics")

    @app.route("/rules")
    def rules_page():
        return render_template("rules.html", active_page="rules")

    @app.route("/admin")
    def admin_page():
        return render_template("admin.html", active_page="admin")

    @app.route("/playground")
    def playground_page():
        return render_template("playground.html", active_page="playground")

    @app.route("/settings")
    def settings_page():
        return render_template("settings.html", active_page="settings")

    @app.errorhandler(404)
    def not_found(_err):
        return jsonify({"error": "Resource not found."}), 404

    @app.errorhandler(500)
    def server_error(_err):
        return jsonify({"error": "An internal server error occurred."}), 500

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
