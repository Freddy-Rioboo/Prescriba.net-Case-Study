"""Pediatrics clinical routes: WHO LMS growth charts, Dose Ceiling API, and ReportLab Rx PDF."""
from __future__ import annotations

from datetime import date

from flask import Response, flash, jsonify, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..models import Patients
from ..security.hardening import require_patient_ownership, resolve_owner_doctor_id, specialty_required
from ..services.pdf_common import build_clinical_pdf
from . import pediatria_bp
from .models import PediatricRecord
from .services import (
    PEDIATRIC_DRUG_CATALOG,
    build_oms_reference_curves,
    calculate_chronological_age,
    calculate_corrected_age,
    calculate_safe_pediatric_dose,
    evaluate_anthropometry,
)


@pediatria_bp.route("/")
@login_required
@specialty_required("pediatrics")
def workspace():
    owner_id = resolve_owner_doctor_id(current_user)
    patients = Patients.query.filter_by(doctor_id=owner_id).order_by(Patients.created_at.desc()).all()
    recent_records = (
        PediatricRecord.query.filter_by(doctor_id=owner_id)
        .order_by(PediatricRecord.consultation_date.desc(), PediatricRecord.id.desc())
        .limit(10)
        .all()
    )
    return render_template(
        "pediatria/workspace.html",
        patients=patients,
        recent_records=recent_records,
        drug_catalog=PEDIATRIC_DRUG_CATALOG,
    )


@pediatria_bp.route("/patient/<int:patient_id>")
@login_required
@specialty_required("pediatrics")
def patient_detail(patient_id: int):
    patient = db.session.get(Patients, patient_id)
    require_patient_ownership(patient)

    records = (
        PediatricRecord.query.filter_by(patient_id=patient.id)
        .order_by(PediatricRecord.consultation_date.asc(), PediatricRecord.id.asc())
        .all()
    )
    today = date.today()
    chrono_age = calculate_chronological_age(patient.birth_date, today) if patient.birth_date else (patient.age or "")
    corr_age = (
        calculate_corrected_age(patient.birth_date, today, patient.gestational_weeks_at_birth)
        if patient.birth_date and patient.gestational_weeks_at_birth
        else ""
    )

    curves_wfa = build_oms_reference_curves("weight_for_age", patient.gender or "Masculino")
    patient_points = []
    for rec in records:
        if isinstance(rec.anthropometry_json, dict):
            w_kg = rec.anthropometry_json.get("weight_kg")
            age_m = rec.anthropometry_json.get("age_months")
            if w_kg is not None and age_m is not None:
                patient_points.append({"x": round(float(age_m), 2), "y": round(float(w_kg), 2)})

    return render_template(
        "pediatria/patient_detail.html",
        patient=patient,
        records=records,
        chrono_age=chrono_age,
        corr_age=corr_age,
        curves_wfa=curves_wfa,
        patient_points=patient_points,
        drug_catalog=PEDIATRIC_DRUG_CATALOG,
    )


@pediatria_bp.route("/consultation/new/<int:patient_id>", methods=["GET", "POST"])
@login_required
@specialty_required("pediatrics")
def new_consultation(patient_id: int):
    patient = db.session.get(Patients, patient_id)
    require_patient_ownership(patient)
    mode = (request.args.get("mode") or request.form.get("consultation_mode") or "control").strip()

    if request.method == "POST":
        raw_date = (request.form.get("consultation_date") or "").strip()
        consult_date = date.fromisoformat(raw_date) if raw_date else date.today()
        weight_raw = (request.form.get("weight") or "").strip()
        height_raw = (request.form.get("height") or "").strip()
        hc_raw = (request.form.get("circumference_head") or "").strip()

        chrono_age = (
            calculate_chronological_age(patient.birth_date, consult_date) if patient.birth_date else (patient.age or "")
        )
        corr_age = (
            calculate_corrected_age(patient.birth_date, consult_date, patient.gestational_weeks_at_birth)
            if patient.birth_date and patient.gestational_weeks_at_birth
            else ""
        )
        anthro = evaluate_anthropometry(
            weight_raw=weight_raw,
            height_raw=height_raw,
            head_circ_raw=hc_raw,
            birth_date=patient.birth_date,
            consultation_date=consult_date,
            gender=patient.gender or "Masculino",
        )

        rec = PediatricRecord(
            doctor_id=resolve_owner_doctor_id(current_user),
            patient_id=patient.id,
            consultation_date=consult_date,
            consultation_mode=mode,
            age_at_date=chrono_age,
            corrected_age_at_date=corr_age,
            weight=weight_raw,
            height=height_raw,
            circumference_head=hc_raw,
            temperature=(request.form.get("temperature") or "").strip(),
            reason=(request.form.get("reason") or "").strip(),
            physical_exam=(request.form.get("physical_exam") or "").strip(),
            diagnosis=(request.form.get("diagnosis") or "").strip(),
            prescription=(request.form.get("prescription") or "").strip(),
            anthropometry_json=anthro,
        )
        db.session.add(rec)
        db.session.commit()
        session.pop("prefill_triage_notes", None)
        flash("Consulta pediátrica guardada con percentiles OMS LMS cifrados (AES-256-GCM).", "success")
        return redirect(url_for("pediatria.patient_detail", patient_id=patient.id))

    prefill_reason = session.get("prefill_triage_notes", "")
    return render_template(
        "pediatria/new_consultation.html",
        patient=patient,
        mode=mode,
        today=date.today().isoformat(),
        prefill_reason=prefill_reason,
        drug_catalog=PEDIATRIC_DRUG_CATALOG,
    )


@pediatria_bp.route("/api/dose-calculator", methods=["POST"])
@login_required
@specialty_required("pediatrics")
def api_dose_calculator():
    payload = request.get_json(silent=True) or {}
    drug_code = str(payload.get("drug_key") or payload.get("drug_code") or "paracetamol").strip().lower()
    drug = PEDIATRIC_DRUG_CATALOG.get(drug_code, PEDIATRIC_DRUG_CATALOG["paracetamol"])
    try:
        weight_kg = float(payload.get("weight_kg") or 0)
        dose_mg_kg = float(payload.get("dose_mg_kg") or drug["recommended_mg_kg"])
        presentation_mg = float(payload.get("concentration_mg") or drug["default_presentation_mg"])
        presentation_ml = float(payload.get("concentration_ml") or drug["default_presentation_ml"])
        interval_hours = int(payload.get("interval_hours") or drug["default_interval_hours"])
    except (TypeError, ValueError):
        return jsonify({"ok": False, "error": "Parámetros numéricos inválidos."}), 400

    try:
        result = calculate_safe_pediatric_dose(
            weight_kg=weight_kg,
            dose_mg_kg=dose_mg_kg,
            presentation_mg=presentation_mg,
            presentation_ml=presentation_ml,
            interval_hours=interval_hours,
            drug_code=drug_code,
        )
    except ValueError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400

    return jsonify({"ok": True, "result": result})


@pediatria_bp.route("/record/<int:record_id>/pdf")
@login_required
@specialty_required("pediatrics")
def download_prescription_pdf(record_id: int):
    rec = db.session.get(PediatricRecord, record_id)
    if rec is None:
        return redirect(url_for("pediatria.workspace"))
    require_patient_ownership(rec.patient)

    anthro = rec.anthropometry_json or {}
    bmi_txt = f"IMC: {anthro.get('bmi')} kg/m²" if anthro.get("bmi") else "IMC: —"
    pdf_bytes = build_clinical_pdf(
        document_title="Receta y Control Pediátrico",
        doctor_name=rec.doctor.display_title,
        doctor_specialty=rec.doctor.specialty,
        doctor_license=rec.doctor.license_number or "PED-DEMO-01",
        patient_name=rec.patient.full_name,
        patient_meta=f"Edad: {rec.age_at_date or '—'} | {bmi_txt}",
        table_data=[
            ["Peso", "Talla", "Perímetro Cefálico", "Temperatura", "Edad Corregida"],
            [
                rec.weight or "—",
                rec.height or "—",
                rec.circumference_head or "—",
                rec.temperature or "—",
                rec.corrected_age_at_date or "N/A",
            ],
        ],
        sections=[
            ("Diagnóstico", rec.diagnosis or "Control pediátrico sano"),
            ("Prescripción e Indicaciones", rec.prescription or "Sin medicación indicada"),
        ],
    )
    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={"Content-Disposition": f'inline; filename="prescripcion_pediatrica_{rec.id}.pdf"'},
    )
