"""
⚡ PromptX v2 — Learn. Prompt. Build.
Entry point: initialises logging, registers blueprints, starts Flask.
"""

import os
import logging
import logging.handlers
from flask import Flask, render_template, request

# ── Bootstrap config first (raises if SECRET_KEY missing) ──
from config.settings import (
    SECRET_KEY, DEBUG, HOST, PORT, LOG_LEVEL, LOG_DIR, LOG_FILE
)

# ── Logging Setup ───────────────────────────────────────────

def setup_logging():
    os.makedirs(LOG_DIR, exist_ok=True)

    fmt = logging.Formatter(
        "%(asctime)s  %(levelname)-8s  %(name)-20s  %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Console handler
    console = logging.StreamHandler()
    console.setFormatter(fmt)

    # Rotating file handler (5 MB × 3 backups)
    file_handler = logging.handlers.RotatingFileHandler(
        LOG_FILE, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(fmt)

    root = logging.getLogger()
    root.setLevel(getattr(logging, LOG_LEVEL.upper(), logging.INFO))
    root.addHandler(console)
    root.addHandler(file_handler)

    # Silence noisy third-party loggers
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("werkzeug").setLevel(logging.WARNING)


setup_logging()
logger = logging.getLogger("promptx.app")


# ── App Factory ─────────────────────────────────────────────

def create_app() -> Flask:
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.secret_key = SECRET_KEY

    # ── Register Blueprints ──
    from routes.prompt_routes   import prompt_bp
    from routes.langchain_routes import langchain_bp
    from routes.labs_routes     import labs_bp

    app.register_blueprint(prompt_bp)
    app.register_blueprint(langchain_bp)
    app.register_blueprint(labs_bp)

    logger.info("Blueprints registered: prompt, langchain, labs")

    # ── Page Routes ──────────────────────────────────────────

    @app.route("/")
    def index():
        lesson = request.args.get("lesson", "zero-shot")
        return render_template("index.html", active_lesson=lesson)

    # ── Global Error Handlers ────────────────────────────────

    @app.errorhandler(404)
    def not_found(e):
        if request.path.startswith("/api/"):
            from flask import jsonify
            return jsonify({"error": "Endpoint not found.", "type": "not_found"}), 404
        return render_template("index.html", active_lesson="zero-shot"), 404

    @app.errorhandler(405)
    def method_not_allowed(e):
        from flask import jsonify
        return jsonify({"error": "Method not allowed.", "type": "method_not_allowed"}), 405

    @app.errorhandler(500)
    def internal_error(e):
        logger.exception("Unhandled 500 error: %s", e)
        from flask import jsonify
        return jsonify({"error": "Internal server error.", "type": "internal_error"}), 500

    # ── Request Lifecycle Logging ────────────────────────────

    @app.before_request
    def log_request():
        if request.path.startswith("/api/"):
            logger.debug("incoming %s %s", request.method, request.path)

    @app.after_request
    def add_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"]         = "DENY"
        response.headers["X-XSS-Protection"]        = "1; mode=block"
        return response

    logger.info(
        "PromptX v2 ready — debug=%s host=%s port=%d",
        DEBUG, HOST, PORT
    )
    return app


# ── Entry Point ─────────────────────────────────────────────

app = create_app()

if __name__ == "__main__":
    app.run(debug=DEBUG, host=HOST, port=PORT)
