"""Core routes: Auth, 1-Click Recruiter Demo Login, Dashboard, Patients, Outbox, Sandbox Reset."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import logging

from flask import current_app, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user

from ..adapters.demo_reset import reset_sandbox_database
from ..adapters.mail import MailMessage, sandbox_outbox
from ..extensions import db
from ..models import AssistantProfile, AuditLog, MedicProfile, Patients, PatientToken
from ..security.hardening import (
    auth_rate_limiter,
    generate_patient_token,
    hash_patient_token,
    require_patient_ownership,
    resolve_owner_doctor_id,
)
from ..security.redaction import redact_patient_for_role
from ..services.card_registry import card_registry
from ..services.patient_search import search_patients_paginated
from . import core_bp

logger = logging.getLogger(__name__)

DEMO_ACCOUNTS = {
    "pediatrics": ("dra.martin@demo.prescriba.net", "doctor"),
    "optometry": ("dr.mendoza@demo.prescriba.net", "doctor"),
    "perinatology": ("dra.vega@demo.prescriba.net", "doctor"),
    "assistant": ("asistente@demo.prescriba.net", "assistant"),
}


def _record_audit(action: str, resource_type: str, resource_id: str = "") -> None:
    actor = current_user.get_id() if current_user.is_authenticated else "anonymous"
    entry = AuditLog(
        actor_id=actor,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id),
        ip_address=request.remote_addr or "127.0.0.1",
    )
    db.session.add(entry)


@core_bp.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("core.dashboard"))
    return redirect(url_for("core.login"))


@core_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("core.dashboard"))

    if request.method == "POST":
        client_ip = request.remote_addr or "127.0.0.1"
        allowed, retry_after = auth_rate_limiter.is_allowed(f"login:{client_ip}", limit=15, window_seconds=60)
        if not allowed:
            flash(f"Demasiados intentos de acceso. Intenta nuevamente en {retry_after}s.", "danger")
            return render_template("auth/login.html"), 429

        identifier = (request.form.get("identifier") or "").strip().lower()
        password = request.form.get("password") or ""

        user = (
            MedicProfile.query.filter((MedicProfile.email == identifier) | (MedicProfile.username == identifier)).first()
            or AssistantProfile.query.filter(
                (AssistantProfile.email == identifier) | (AssistantProfile.username == identifier)
            ).first()
        )
        if user and user.check_password(password):
            login_user(user, remember=False)
            session.permanent = True
            session["last_active_ts"] = datetime.now(timezone.utc).timestamp()
            _record_audit("login", "auth", user.get_id())
            db.session.commit()
            next_url = request.args.get("next")
            if next_url and next_url.startswith("/"):
                return redirect(next_url)
            return redirect(url_for("core.dashboard"))

        flash("Credenciales inválidas. Usa el acceso rápido Demo o revisa tu usuario y contraseña.", "danger")

    return render_template("auth/login.html")


@core_bp.route("/demo-login/<role_key>", methods=["POST"])
def demo_quick_login(role_key: str):
    """1-Click Recruiter Login for Pediatrics, Optometry, Perinatology, or Assistant."""
    if not current_app.config.get("SANDBOX_MODE", False):
        flash("El acceso rápido Demo solo está habilitado en modo Sandbox.", "warning")
        return redirect(url_for("core.login"))

    target = DEMO_ACCOUNTS.get(role_key)
    if not target:
        flash("Perfil demo desconocido.", "warning")
        return redirect(url_for("core.login"))

    email, kind = target
    user = (
        AssistantProfile.query.filter_by(email=email).first()
        if kind == "assistant"
        else MedicProfile.query.filter_by(email=email).first()
    )
    if not user:
        flash("Perfil demo no inicializado. Ejecutando reset del sandbox...", "info")
        reset_sandbox_database(current_app._get_current_object())
        user = (
            AssistantProfile.query.filter_by(email=email).first()
            if kind == "assistant"
            else MedicProfile.query.filter_by(email=email).first()
        )

    login_user(user, remember=False)
    session.permanent = True
    session["last_active_ts"] = datetime.now(timezone.utc).timestamp()
    _record_audit("demo_quick_login", "auth", role_key)
    db.session.commit()
    return redirect(url_for("core.dashboard"))


@core_bp.route("/logout", methods=["POST", "GET"])
@login_required
def logout():
    _record_audit("logout", "auth", current_user.get_id())
    db.session.commit()
    logout_user()
    session.clear()
    flash("Sesión cerrada correctamente.", "info")
    return redirect(url_for("core.login"))


@core_bp.route("/sandbox/lang/<lang_code>")
def toggle_language(lang_code: str):
    if lang_code in {"es", "en"}:
        session["sandbox_lang"] = lang_code
    return redirect(request.referrer or url_for("core.index"))


@core_bp.route("/sandbox/reset", methods=["POST"])
def reset_sandbox():
    if not current_app.config.get("SANDBOX_MODE", False):
        return redirect(url_for("core.index"))
    was_logged_in = current_user.is_authenticated
    if was_logged_in:
        logout_user()
    session.clear()
    reset_sandbox_database(current_app._get_current_object())
    flash("Sandbox restaurado a su estado clínico sintético inicial.", "success")
    return redirect(url_for("core.login"))


@core_bp.route("/sandbox/outbox")
def view_outbox():
    messages = sandbox_outbox.list_messages()
    return render_template("core/outbox.html", messages=messages)


@core_bp.route("/dashboard")
@login_required
def dashboard():
    owner_id = resolve_owner_doctor_id(current_user)
    owner_doc = db.session.get(MedicProfile, owner_id)
    spec_code = owner_doc.specialty_rel.code if owner_doc and owner_doc.specialty_rel else "PED"
    role_val = current_user.rol.value if current_user.rol else "doctor"

    cards = card_registry.list_for_context(spec_code, role_val)
    total_patients = Patients.query.filter_by(doctor_id=owner_id).count()
    recent_patients = (
        Patients.query.filter_by(doctor_id=owner_id)
        .order_by(Patients.created_at.desc())
        .limit(5)
        .all()
    )
    redacted_recent = [redact_patient_for_role(p, role_val) for p in recent_patients]
    return render_template(
        "dashboard/dashboard.html",
        cards=cards,
        spec_code=spec_code,
        owner_doc=owner_doc,
        total_patients=total_patients,
        recent_patients=redacted_recent,
    )


@core_bp.route("/patients", methods=["GET", "POST"])
@login_required
def patients_list():
    owner_id = resolve_owner_doctor_id(current_user)
    role_val = current_user.rol.value if current_user.rol else "doctor"

    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        last_name = (request.form.get("last_name") or "").strip()
        if not name or not last_name:
            flash("Nombre y apellido son obligatorios.", "warning")
            return redirect(url_for("core.patients_list"))

        raw_birth = (request.form.get("birth_date") or "").strip()
        birth_date = None
        if raw_birth:
            try:
                birth_date = date.fromisoformat(raw_birth)
            except ValueError:
                birth_date = None

        pat = Patients(
            doctor_id=owner_id,
            name=name,
            last_name=last_name,
            birth_date=birth_date,
            gender=(request.form.get("gender") or "Femenino").strip(),
            patient_dni=(request.form.get("patient_dni") or "").strip() or None,
            phone=(request.form.get("phone") or "").strip() or None,
            email=(request.form.get("email") or "").strip() or None,
            allergies=(request.form.get("allergies") or "").strip() or None,
        )
        db.session.add(pat)
        db.session.flush()
        _record_audit("create_patient", "Patients", str(pat.id))
        db.session.commit()
        flash(f"Paciente {pat.full_name} registrado con cifrado AES-256-GCM y Blind Index.", "success")
        return redirect(url_for("core.patients_list"))

    q = (request.args.get("q") or "").strip()
    page = request.args.get("page", 1, type=int)
    pagination = search_patients_paginated(owner_id, query=q, page=page, per_page=10)
    owner_doc = db.session.get(MedicProfile, owner_id)
    spec_code = owner_doc.specialty_rel.code if owner_doc and owner_doc.specialty_rel else "PED"

    return render_template(
        "core/patients.html",
        pagination=pagination,
        query=q,
        role_val=role_val,
        spec_code=spec_code,
    )


@core_bp.route("/patients/<int:patient_id>/portal-token", methods=["POST"])
@login_required
def issue_patient_portal_token(patient_id: int):
    """Generate a cryptographic 12-char Patient Portal token stored as SHA-256 + 7d expiry."""
    if current_user.rol.value == "assistant":
        flash("Solo el facultativo puede emitir tokens de acceso al Portal del Paciente.", "warning")
        return redirect(url_for("core.patients_list"))

    patient = db.session.get(Patients, patient_id)
    require_patient_ownership(patient)

    raw_token = generate_patient_token(12)
    expires = datetime.now(timezone.utc) + timedelta(days=7)
    record = PatientToken(
        patient_id=patient.id,
        token_hash=hash_patient_token(raw_token),
        token_hint=f"{raw_token[:4]}********",
        expires_at=expires,
    )
    db.session.add(record)
    _record_audit("issue_portal_token", "Patients", str(patient.id))
    db.session.commit()

    portal_url = url_for("patient_portal.portal_login", _external=False)
    sandbox_outbox.send(
        MailMessage(
            recipient=patient.email or f"{patient.name.lower()}@synthetic.demo",
            subject=f"Acceso al Portal del Paciente · Prescriba ({patient.full_name})",
            body_text=(
                f"Hola {patient.name}, tu médico ha generado un código temporal seguro (válido 7 días) "
                f"para consultar tus recetas e informes en el Portal del Paciente."
            ),
            action_url=portal_url,
            token_preview=f"Nombre: {patient.name} | Código: {raw_token}",
        )
    )
    flash(
        f"Token criptográfico generado ({raw_token[:4]}********) y enviado al Sandbox Outbox para probar el Portal del Paciente.",
        "success",
    )
    return redirect(url_for("core.view_outbox"))
