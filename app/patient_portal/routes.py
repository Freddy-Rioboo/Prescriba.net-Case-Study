"""Patient Portal routes secured with SHA-256 hashed expiring tokens & rate limiting ([SEC-02])."""
from __future__ import annotations

from datetime import datetime, timezone

from flask import flash, redirect, render_template, request, session, url_for

from ..extensions import db
from ..models import Patients, PatientToken
from ..pediatria.models import PediatricRecord
from ..optometry.models import OptMedicalRecord
from ..ginecobstetra.models import PerinatologyStudy
from ..security.hardening import auth_rate_limiter, hash_patient_token
from . import patient_portal_bp


@patient_portal_bp.route("/login", methods=["GET", "POST"])
def portal_login():
    if request.method == "POST":
        client_ip = request.remote_addr or "127.0.0.1"
        allowed, retry_after = auth_rate_limiter.is_allowed(f"portal:{client_ip}", limit=5, window_seconds=60)
        if not allowed:
            flash(f"Demasiados intentos en el Portal del Paciente. Espera {retry_after}s.", "danger")
            return render_template("patient_side/patient_login.html"), 429

        first_name = (request.form.get("first_name") or "").strip().lower()
        raw_token = (request.form.get("token") or "").strip().upper()
        digest = hash_patient_token(raw_token)

        token_row = PatientToken.query.filter_by(token_hash=digest).first()
        now = datetime.now(timezone.utc)
        if token_row:
            exp = token_row.expires_at
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if exp > now and token_row.patient and token_row.patient.name.strip().lower() == first_name:
                session["portal_patient_id"] = token_row.patient.id
                session["portal_login_ts"] = now.timestamp()
                return redirect(url_for("patient_portal.portal_home"))

        flash("Nombre o código temporal inválido/caducado. Consulta el Sandbox Outbox para un token vigente.", "danger")

    return render_template("patient_side/patient_login.html")


@patient_portal_bp.route("/home")
def portal_home():
    patient_id = session.get("portal_patient_id")
    login_ts = session.get("portal_login_ts")
    if not patient_id or not login_ts:
        return redirect(url_for("patient_portal.portal_login"))

    # Strict 15-minute session timeout for patients
    if datetime.now(timezone.utc).timestamp() - float(login_ts) > 900:
        session.pop("portal_patient_id", None)
        session.pop("portal_login_ts", None)
        flash("Tu sesión del Portal del Paciente expiró (15 min).", "info")
        return redirect(url_for("patient_portal.portal_login"))

    patient = db.session.get(Patients, patient_id)
    if not patient:
        return redirect(url_for("patient_portal.portal_login"))

    ped_records = PediatricRecord.query.filter_by(patient_id=patient.id).order_by(PediatricRecord.consultation_date.desc()).all()
    opt_records = OptMedicalRecord.query.filter_by(patient_id=patient.id).order_by(OptMedicalRecord.consultation_date.desc()).all()
    peri_studies = PerinatologyStudy.query.filter_by(patient_id=patient.id).order_by(PerinatologyStudy.study_date.desc()).all()

    return render_template(
        "patient_side/portal_home.html",
        patient=patient,
        ped_records=ped_records,
        opt_records=opt_records,
        peri_studies=peri_studies,
    )


@patient_portal_bp.route("/logout", methods=["POST"])
def portal_logout():
    session.pop("portal_patient_id", None)
    session.pop("portal_login_ts", None)
    return redirect(url_for("patient_portal.portal_login"))
