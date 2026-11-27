from pathlib import Path
import os
import threading

from flask import Flask, abort, jsonify, redirect, request, send_from_directory
from werkzeug.middleware.proxy_fix import ProxyFix

from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).resolve().parent.parent / ".env", override=True)

from routes.chat import chat_bp
from storage.qa_store import init_db



def create_app() -> Flask:
    project_root = Path(__file__).resolve().parent.parent
    app_env = os.getenv("APP_ENV", "development").strip().lower()
    is_production = app_env in {"prod", "production"}
    has_database_url = bool(os.getenv("DATABASE_URL", "").strip())

    cors_raw = os.getenv("CORS_ALLOW_ORIGIN", "")
    cors_origins = {origin.strip() for origin in cors_raw.split(",") if origin.strip()}
    if is_production and "*" in cors_origins:
        cors_origins = set()

    app = Flask(__name__)
    if is_production and not has_database_url:
        app.logger.error("DATABASE_URL is missing; API requests will return 503")
    if is_production and not cors_origins:
        app.logger.warning("CORS_ALLOW_ORIGIN is missing; cross-origin requests are disabled")
    app.register_blueprint(chat_bp)
    frontend_root = project_root / "frontend"
    force_https = os.getenv("FORCE_HTTPS", "true").strip().lower() == "true"

    # Make scheme/host reliable behind reverse proxies (Render/Railway/Fly/Nginx, etc.)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)  # type: ignore[assignment]

    app.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=is_production,
    )

    db_state = {"ready": False}
    db_lock = threading.Lock()

    def ensure_database() -> bool:
        if db_state["ready"]:
            return True
        if is_production and not has_database_url:
            return False
        with db_lock:
            if db_state["ready"]:
                return True
            if is_production and not has_database_url:
                return False
            try:
                init_db()
            except Exception:
                app.logger.exception("Database initialization failed")
                return False
            db_state["ready"] = True
            return True

    if not cors_origins:
        cors_origins = {"*"}

    @app.before_request
    def enforce_https():
        if is_production and force_https:
            forwarded_proto = request.headers.get("X-Forwarded-Proto", "")
            is_https = request.is_secure or forwarded_proto == "https"
            if not is_https:
                https_url = request.url.replace("http://", "https://", 1)
                return redirect(https_url, code=301)

        api_paths = ("/ask", "/history", "/top-searches", "/dashboard/", "/ai-status")
        if request.path.startswith(api_paths) and not ensure_database():
            return jsonify({"error": "database unavailable"}), 503

        return None

    @app.after_request
    def add_cors_headers(response):
        request_origin = request.headers.get("Origin", "")
        allow_all = "*" in cors_origins

        if allow_all:
            response.headers["Access-Control-Allow-Origin"] = "*"
        elif request_origin and request_origin in cors_origins:
            response.headers["Access-Control-Allow-Origin"] = request_origin
            response.headers["Vary"] = "Origin"

        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, DELETE, OPTIONS"

        # Security headers for production readiness.
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers[
            "Content-Security-Policy"
        ] = "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; connect-src 'self' https: http:;"

        if is_production:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains; preload"

        # Ensure UI updates are visible immediately and avoid stale assets in dev.
        path = request.path.lower()
        if path == "/" or path.endswith((".html", ".css", ".js")):
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"

        return response

    @app.get("/health")
    def health_check():
        return {"status": "ok"}

    @app.get("/")
    def serve_root():
        return send_from_directory(frontend_root, "index.html")

    @app.get("/<path:filename>")
    def serve_frontend_files(filename: str):
        # Serve files from frontend root first, then support legacy top-level URLs.
        for base_dir in (
            frontend_root,
            frontend_root / "assets",
            frontend_root / "css",
            frontend_root / "js",
            frontend_root / "pages",
        ):
            candidate = base_dir / filename
            if candidate.is_file():
                return send_from_directory(base_dir, filename)

        abort(404)

    return app


app = create_app()


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    app.run(host="0.0.0.0", port=port, debug=False, use_reloader=False)
