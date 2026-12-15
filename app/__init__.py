"""Application Factory for Prescriba Case Study & Live Sandbox (`demo.prescriba.net`).

Architectural highlights:
  - Strict Application Factory pattern (`create_app`) replacing legacy monolith coupling.
  - Automatic SQLite WAL mode + busy_timeout + foreign_keys PRAGMAs for concurrent threads.
  - Reverse-proxy awareness (`ProxyFix`) and Flask-Talisman security headers for Render + Cloudflare.
  - Composite Flask-Login user loader (`doctor:<id>` / `assistant:<id>`) preventing ID collisions.
  - Explicit Blueprint registration (zero silent exception swallowing).
  - Built-in `/health` (Render zero-downtime check) and `/robots.txt` (`Disallow: /` in Sandbox mode).
"""
from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from typing import Any

from flask import Flask, Response, flash, g, jsonify, redirect, request, session, url_for
from flask_login import current_user, logout_user
from flask_wtf.csrf import generate_csrf
from sqlalchemy import event
from sqlalchemy.engine import Engine
from werkzeug.middleware.proxy_fix import ProxyFix

from .config import CONFIG_MAP, ProductionConfig
from .extensions import csrf, db, login_manager

logger = logging.getLogger(__name__)


def _configure_logging(app: Flask) -> None:
    level = logging.DEBUG if app.config.get("DEBUG") else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    app.logger.setLevel(level)


def _enable_sqlite_wal_pragmas() -> None:
    """Enable WAL journal mode, busy timeout, and FK enforcement on all SQLite connections."""

    @event.listens_for(Engine, "connect")
    def _set_sqlite_pragma(dbapi_connection: Any, _connection_record: Any) -> None:
        module_name = type(dbapi_connection).__module__
        if "sqlite3" not in module_name:
            return
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.execute("PRAGMA synchronous=NORMAL;")
            cursor.execute("PRAGMA busy_timeout=5000;")
            cursor.execute("PRAGMA foreign_keys=ON;")
        finally:
            cursor.close()


_SQLITE_LISTENER_ATTACHED = False


def create_app(config_name: str | None = None) -> Flask:
    """Create and configure a clean, isolated Flask application instance."""
    global _SQLITE_LISTENER_ATTACHED

    env_name = (config_name or os.getenv("FLASK_CONFIG") or "demo_sandbox").strip().lower()
    cfg_cls = CONFIG_MAP.get(env_name, CONFIG_MAP["demo_sandbox"])

    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config.from_object(cfg_cls)

    if cfg_cls is ProductionConfig:
        app.config["SQLALCHEMY_DATABASE_URI"] = ProductionConfig.resolve_database_uri()

    _configure_logging(app)

    if app.config.get("USE_PROXY_FIX"):
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)  # type: ignore[assignment]

    if not _SQLITE_LISTENER_ATTACHED:
        _enable_sqlite_wal_pragmas()
        _SQLITE_LISTENER_ATTACHED = True

    # Initialize core extensions
    db.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "core.login"
    login_manager.login_message = "Inicia sesión o usa un perfil de acceso rápido Demo."
    login_manager.login_message_category = "info"

    # Optional HTTPS/HSTS/CSP security headers via Flask-Talisman
    if app.config.get("ENABLE_TALISMAN"):
        from flask_talisman import Talisman

        Talisman(
            app,
            force_https=True,
            strict_transport_security=True,
            strict_transport_security_max_age=31536000,
            frame_options="SAMEORIGIN",
            content_security_policy=app.config.get("CSP_POLICY"),
        )

    # Ensure demo encryption defaults are active when running zero-config
    os.environ.setdefault(
        "ENCRYPTION_KEYS",
        "v1:ZGVtby1wcmVzY3JpYmEtYWVzMjU2LWtleS12MS0zMmI=;v2:ZGVtby1wcmVzY3JpYmEtYWVzMjU2LWtleS12Mi0zMmI=",
    )
    os.environ.setdefault("ACTIVE_KEY_ID", "v2")
    os.environ.setdefault("BLIND_INDEX_PEPPER", "demo-sandbox-blind-index-pepper-32b")

    from .security.encryption import refresh_encryption_flags

    refresh_encryption_flags()

    # Composite Flask-Login loader (prevents ID collisions between MedicProfile & AssistantProfile)
    from .models import AssistantProfile, MedicProfile

    @login_manager.user_loader
    def load_user(user_id: str):
        if not user_id or ":" not in user_id:
            return None
        role_prefix, raw_id = user_id.split(":", 1)
        try:
            pk = int(raw_id)
        except ValueError:
            return None
        if role_prefix == "assistant":
            return db.session.get(AssistantProfile, pk)
        return db.session.get(MedicProfile, pk)

    # Register blueprints explicitly (no silent import failures [Audit 1])
    from .core import core_bp
    from .ginecobstetra import ginecobstetra_bp
    from .medical_report import medical_report_bp
    from .optometry import optometry_bp
    from .patient_portal import patient_portal_bp
    from .pediatria import pediatria_bp
    from .waiting_room import waiting_room_bp

    app.register_blueprint(core_bp)
    app.register_blueprint(waiting_room_bp, url_prefix="/waiting-room")
    app.register_blueprint(pediatria_bp, url_prefix="/pediatria")
    app.register_blueprint(optometry_bp, url_prefix="/optometry")
    app.register_blueprint(ginecobstetra_bp, url_prefix="/ginecobstetra")
    app.register_blueprint(patient_portal_bp, url_prefix="/patient-portal")
    app.register_blueprint(medical_report_bp, url_prefix="/reports")

    # Request lifecycle hooks: idle timeout ([SEC-06]) + assistant parent doctor context
    @app.before_request
    def _request_context_and_idle_timeout():
        g.sandbox_lang = session.get("sandbox_lang", "es")
        g.parent_doctor = None

        if request.endpoint in {"health", "robots_txt", "static"}:
            return None

        if current_user.is_authenticated:
            now_ts = datetime.now(timezone.utc).timestamp()
            idle_limit = int(app.config.get("SESSION_IDLE_TIMEOUT_SECONDS", 1800))
            last_active = session.get("last_active_ts")
            if last_active is not None and (now_ts - float(last_active)) > idle_limit:
                logout_user()
                session.clear()
                flash("Sesión cerrada automáticamente por inactividad clínica.", "info")
                return redirect(url_for("core.login"))
            session["last_active_ts"] = now_ts

            if getattr(current_user, "rol", None) and current_user.rol.value == "assistant":
                g.parent_doctor = db.session.get(MedicProfile, current_user.doctor_id)
        return None

    # Inject CSRF token, sandbox helpers, and outbox count into all templates
    @app.context_processor
    def _inject_template_globals():
        from .adapters.mail import sandbox_outbox

        return {
            "csrf_token_value": generate_csrf() if app.config.get("WTF_CSRF_ENABLED", True) else "",
            "sandbox_mode": app.config.get("SANDBOX_MODE", True),
            "sandbox_lang": session.get("sandbox_lang", "es"),
            "outbox_count": len(sandbox_outbox.list_messages()),
        }

    # Healthcheck endpoint for Render / container probes
    @app.route("/health")
    def health():
        from .adapters.demo_reset import get_last_seed_iso

        return (
            jsonify(
                {
                    "status": "ok",
                    "app": "prescriba-case-study",
                    "mode": "demo_sandbox" if app.config.get("SANDBOX_MODE") else "production",
                    "encryption": "AES-256-GCM",
                    "db": "sqlite-wal" if "sqlite" in str(app.config["SQLALCHEMY_DATABASE_URI"]) else "postgresql",
                    "last_seeded_at": get_last_seed_iso(),
                }
            ),
            200,
        )

    # Prevent search engines from indexing demo.prescriba.net above www.prescriba.net
    @app.route("/robots.txt")
    def robots_txt():
        body = "User-agent: *\nDisallow: /\n" if app.config.get("SANDBOX_MODE") else "User-agent: *\nAllow: /\n"
        return Response(body, mimetype="text/plain")

    # Initialize database schema and idempotent synthetic clinical seed
    with app.app_context():
        db.create_all()
        if app.config.get("SANDBOX_MODE") and not app.config.get("TESTING"):
            from .demo_seed.seeder import ensure_demo_seeded

            ensure_demo_seeded()

    # Optional scheduled sandbox reset in hosted demo mode
    reset_hours = int(app.config.get("DEMO_AUTO_RESET_HOURS", 0) or 0)
    if app.config.get("SANDBOX_MODE") and not app.config.get("TESTING") and reset_hours > 0:
        from .adapters.demo_reset import start_sandbox_reset_scheduler

        start_sandbox_reset_scheduler(app, interval_hours=reset_hours)

    return app
