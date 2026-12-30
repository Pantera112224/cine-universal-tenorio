"""Cine Universal Tenorio: aplicación web de cine hecha con Flask."""
import os
import secrets
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlsplit

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from . import auth, booking, catalog
from .db import close_db, connect, init_db, is_postgres
from .errors import ApiError

ROOT = Path(__file__).resolve().parent.parent


def _load_env(path):
    """Lee el archivo .env sin pisar las variables que ya existan."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        key, sep, value = line.partition("=")
        if sep and not key.strip().startswith("#"):
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def _secret_key(folder):
    """Usa SECRET_KEY o crea una clave propia que no se sube a GitHub."""
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    path = folder / "secret.key"
    if not path.exists():
        path.write_text(secrets.token_hex(32), encoding="ascii")
    return path.read_text(encoding="ascii").strip()


def _shared_secret(database):
    """En internet hay varias copias del servidor: comparten la clave por la base de datos."""
    con = connect(database)
    try:
        con.execute(
            "INSERT INTO meta(key,value) VALUES('session_secret',?) ON CONFLICT(key) DO NOTHING",
            (secrets.token_hex(32),),
        )
        return con.execute("SELECT value FROM meta WHERE key='session_secret'").fetchone()["value"]
    finally:
        con.close()


def _setup_page():
    """Aviso claro si se publica en Vercel sin haber conectado la base de datos."""
    app = Flask(__name__, static_folder=None)

    @app.route("/", defaults={"path": ""})
    @app.route("/<path:path>")
    def pending(path):
        return (
            "<!DOCTYPE html><html lang=es><meta charset=utf-8><title>Falta un paso</title>"
            "<body style='font:18px/1.6 system-ui;max-width:36em;margin:15vh auto;padding:0 20px'>"
            "<h1>Falta conectar la base de datos</h1><p>En Vercel abre tu proyecto, entra en Storage, crea una "
            "base de datos Neon, conéctala a este proyecto y vuelve a publicarlo (Redeploy).</p>", 503,
        )

    return app


def create_app(overrides=None):
    online = os.environ.get("VERCEL") == "1"
    database_url = os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL") or ""
    if online and not overrides and not is_postgres(database_url):
        return _setup_page()
    app = Flask(__name__, static_folder=str(ROOT / "public" / "static"), static_url_path="/static")
    overrides = overrides or {}
    if not overrides.get("TESTING"):
        _load_env(ROOT / ".env")
        if online:
            app.config.update(SECRET_KEY=os.environ.get("SECRET_KEY"), DATABASE=database_url)
        else:
            data = Path(os.environ.get("DATA_DIR") or ROOT / "instance")
            data.mkdir(parents=True, exist_ok=True)
            app.config.update(SECRET_KEY=_secret_key(data), DATABASE=str(data / "cine.db"))
    app.config.update(
        TMDB_API_KEY=os.environ.get("TMDB_API_KEY", ""),
        TMDB_LANGUAGE=os.environ.get("TMDB_LANGUAGE") or "es-MX",
        TMDB_REGION=os.environ.get("TMDB_REGION") or "US",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=online or os.environ.get("COOKIE_SECURE") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(days=14),
        MAX_CONTENT_LENGTH=64 * 1024,
        # En Vercel el trabajo de fondo se detiene al responder.
        REFRESH_IN_REQUEST=online,
    )
    app.config.update(overrides)
    init_db(app.config["DATABASE"])
    if not app.config["SECRET_KEY"]:
        app.config["SECRET_KEY"] = _shared_secret(app.config["DATABASE"])
    if online:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    app.teardown_appcontext(close_db)
    for module in (auth, catalog, booking):
        app.register_blueprint(module.bp)

    @app.before_request
    def same_origin():
        """Rechaza cambios pedidos desde otras páginas (CSRF)."""
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return
        origin = request.headers.get("Origin")
        if origin and urlsplit(origin).netloc != request.host:
            raise ApiError("Petición no permitida.", 403)

    @app.after_request
    def headers(res):
        res.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data: https://image.tmdb.org https://i.ytimg.com; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src https://fonts.gstatic.com; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
        )
        res.headers["X-Content-Type-Options"] = "nosniff"
        res.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if request.path.startswith("/api/"):
            res.headers["Cache-Control"] = "no-store"
        return res

    @app.errorhandler(ApiError)
    def api_error(exc):
        return jsonify(error=exc.message, field=exc.field), exc.status

    @app.errorhandler(Exception)
    def unexpected(exc):
        if isinstance(exc, HTTPException):
            if not request.path.startswith("/api/"):
                return exc
            return jsonify(error="No se pudo completar la petición."), exc.code
        app.logger.exception("Error inesperado")
        return jsonify(error="Algo falló en el servidor. Inténtalo otra vez."), 500

    @app.get("/")
    def index():
        return render_template("index.html")

    return app
