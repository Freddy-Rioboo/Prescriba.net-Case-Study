"""Medical Report routes enforcing strict `nh3` HTML sanitization ([SEC-01]) and AES-256-GCM."""
from __future__ import annotations

from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..models import MedicalReport, Patients
from ..security.hardening import require_patient_ownership, resolve_owner_doctor_id, sanitize_clinical_html
from . import medical_report_bp


@medical_report_bp.route("/", methods=["GET", "POST"])
@login_required
def list_and_create():
    owner_id = resolve_owner_doctor_id(current_user)
    if current_user.rol.value == "assistant":
        flash("Los asistentes no tienen acceso a informes clínicos.", "warning")
        return redirect(url_for("core.dashboard"))

    if request.method == "POST":
        patient_id = request.form.get("patient_id", type=int)
        patient = db.session.get(Patients, patient_id) if patient_id else None
        require_patient_ownership(patient)

        title = (request.form.get("title") or "Informe Clínico").strip()[:160]
        raw_html = request.form.get("report_html") or ""
        clean_html = sanitize_clinical_html(raw_html)

        spec_code = current_user.specialty_rel.code if current_user.specialty_rel else "PED"
        report = MedicalReport(
            doctor_id=owner_id,
            patient_id=patient.id,
            title=title,
            specialty_code=spec_code,
            report_html=clean_html,
        )
        db.session.add(report)
        db.session.commit()
        flash("Informe médico sanitizado (nh3 anti-XSS) y cifrado con AES-256-GCM.", "success")
        return redirect(url_for("medical_report.list_and_create"))

    patients = Patients.query.filter_by(doctor_id=owner_id).order_by(Patients.name.asc()).all()
    reports = (
        MedicalReport.query.filter_by(doctor_id=owner_id)
        .order_by(MedicalReport.created_at.desc())
        .all()
    )
    return render_template("medical_report/index.html", patients=patients, reports=reports)
