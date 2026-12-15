"""Perinatology clinical routes: interpolated percentiles, safe PDF parser & ReportLab PDF."""
from __future__ import annotations

from datetime import date

from flask import Response, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..models import Patients
from ..security.hardening import require_patient_ownership, resolve_owner_doctor_id, specialty_required
from ..services.pdf_common import build_clinical_pdf
from . import ginecobstetra_bp
from .models import PerinatologyStudy
from .percentile import evaluate_perinatology_study
from .synthetic_pdf_parser import parse_ultrasound_pdf


def build_sample_ultrasound_pdf_bytes() -> bytes:
    """Generate a 100% synthetic T2/T3 ultrasound report PDF on-the-fly for live demo testing."""
    return build_clinical_pdf(
        document_title="Synthetic Ultrasound Biometry Report (Sample for Parser Demo)",
        doctor_name="Ultrasound Equipment Simulator (GE-Style Synthetic)",
        doctor_specialty="Perinatology Demo Generator",
        doctor_license="SYNTH-US-2026",
        patient_name="Paciente Sintética Demo",
        patient_meta="GA: 28+4 | Trimester: T3",
        sections=[
            (
                "Biometry & Doppler Measurements",
                "EG: 28+4\n"
                "BPD: 72.4 mm\n"
                "HC: 268.0 mm\n"
                "AC: 244.5 mm\n"
                "FL: 5.4 cm\n"
                "CLAV: 29.5 mm\n"
                "ATRIUM: 6.8 mm\n"
                "EFW: 1265 g\n"
                "UA-PI: 1.12\n"
                "DV-PI: 0.64\n"
                "OFTALMICA OD: 32.0 cm/s\n"
                "OFTALMICA OI: 34.0 cm/s",
            )
        ],
    )


@ginecobstetra_bp.route("/")
@login_required
@specialty_required("perinatology")
def workspace():
    owner_id = resolve_owner_doctor_id(current_user)
    patients = Patients.query.filter_by(doctor_id=owner_id).order_by(Patients.name.asc()).all()
    studies = (
        PerinatologyStudy.query.filter_by(doctor_id=owner_id)
        .order_by(PerinatologyStudy.study_date.desc(), PerinatologyStudy.id.desc())
        .limit(12)
        .all()
    )
    return render_template("ginecobstetra/workspace.html", patients=patients, studies=studies)


@ginecobstetra_bp.route("/sample-ultrasound.pdf")
@login_required
@specialty_required("perinatology")
def download_sample_ultrasound_pdf():
    pdf_bytes = build_sample_ultrasound_pdf_bytes()
    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="synthetic_ultrasound_sample.pdf"'},
    )


@ginecobstetra_bp.route("/api/parse-ultrasound", methods=["POST"])
@login_required
@specialty_required("perinatology")
def api_parse_ultrasound():
    if request.form.get("use_sample") == "1":
        raw_bytes = build_sample_ultrasound_pdf_bytes()
    else:
        uploaded = request.files.get("ultrasound_pdf")
        if not uploaded:
            return jsonify({"ok": False, "error": "No se adjuntó ningún archivo PDF."}), 400
        raw_bytes = uploaded.read()

    try:
        parsed = parse_ultrasound_pdf(raw_bytes)
    except (ValueError, TimeoutError) as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
    return jsonify({"ok": True, "parsed": parsed})


@ginecobstetra_bp.route("/study/new/<int:patient_id>", methods=["GET", "POST"])
@login_required
@specialty_required("perinatology")
def new_study(patient_id: int):
    patient = db.session.get(Patients, patient_id)
    require_patient_ownership(patient)
    trimester = (request.args.get("trimester") or request.form.get("trimester") or "T2").upper()

    if request.method == "POST":
        ga_raw = (request.form.get("gestational_age_raw") or "28+4").strip()
        efw_g = request.form.get("efw_g", type=float)
        atrium_mm = request.form.get("atrium_mm", type=float)
        umbilical_pi = request.form.get("umbilical_pi", type=float)
        dv_pi = request.form.get("ductus_venosus_pi", type=float)
        ophth_vps = request.form.get("ophthalmic_mean_vps", type=float)

        try:
            evaluation = evaluate_perinatology_study(
                gestational_age_raw=ga_raw,
                efw_g=efw_g,
                atrium_mm=atrium_mm,
                umbilical_pi=umbilical_pi,
                ductus_venosus_pi=dv_pi,
            )
        except ValueError as exc:
            flash(str(exc), "danger")
            return render_template("ginecobstetra/new_study.html", patient=patient, trimester=trimester)

        study = PerinatologyStudy(
            doctor_id=resolve_owner_doctor_id(current_user),
            patient_id=patient.id,
            study_date=date.today(),
            trimester=trimester,
            gestational_age_raw=ga_raw,
            bpd_mm=request.form.get("bpd_mm", type=float),
            hc_mm=request.form.get("hc_mm", type=float),
            ac_mm=request.form.get("ac_mm", type=float),
            fl_mm=request.form.get("fl_mm", type=float),
            efw_g=efw_g,
            atrium_mm=atrium_mm,
            umbilical_pi=umbilical_pi,
            ductus_venosus_pi=dv_pi,
            ophthalmic_mean_vps=ophth_vps,
            percentiles_json=evaluation,
            clinical_notes=(request.form.get("clinical_notes") or "").strip(),
        )
        db.session.add(study)
        db.session.commit()
        flash("Estudio perinatal guardado con interpolación lineal de días y cifrado AES-256-GCM.", "success")
        return redirect(url_for("ginecobstetra.workspace"))

    return render_template("ginecobstetra/new_study.html", patient=patient, trimester=trimester)


@ginecobstetra_bp.route("/study/<int:study_id>/pdf")
@login_required
@specialty_required("perinatology")
def download_study_pdf(study_id: int):
    study = db.session.get(PerinatologyStudy, study_id)
    if study is None:
        return redirect(url_for("ginecobstetra.workspace"))
    require_patient_ownership(study.patient)

    pct = study.percentiles_json or {}
    efw_info = pct.get("efw") or {}
    alerts = pct.get("alerts") or []
    alerts_txt = "\n".join(f"• {a['message']}" for a in alerts) if alerts else "Sin alertas hemodinámicas ni biométricas."

    pdf_bytes = build_clinical_pdf(
        document_title=f"Informe Perinatológico ({study.trimester})",
        doctor_name=study.doctor.display_title,
        doctor_specialty=study.doctor.specialty,
        doctor_license=study.doctor.license_number or "PERI-DEMO-01",
        patient_name=study.patient.full_name,
        patient_meta=f"EG: {study.gestational_age_raw} | Motor: {study.engine_version}",
        table_data=[
            ["DBP (mm)", "CC (mm)", "CA (mm)", "Fémur (mm)", "PFE (g)", "Percentil EFW"],
            [
                str(study.bpd_mm or "—"),
                str(study.hc_mm or "—"),
                str(study.ac_mm or "—"),
                str(study.fl_mm or "—"),
                str(study.efw_g or "—"),
                f"P{efw_info.get('percentile')}" if efw_info.get("percentile") is not None else "—",
            ],
        ],
        sections=[
            ("Doppler & Neurosonografía", f"Atrio cerebral: {study.atrium_mm or '—'} mm | IP Umbilical: {study.umbilical_pi or '—'} | IP Ductus: {study.ductus_venosus_pi or '—'} | Art. Oftálmica (Media OD/OI): {study.ophthalmic_mean_vps or '—'} cm/s"),
            ("Alertas Clínicas", alerts_txt),
            ("Conclusión / Notas", study.clinical_notes or "Evolución gestacional acorde."),
        ],
    )
    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={"Content-Disposition": f'inline; filename="informe_perinatal_{study.id}.pdf"'},
    )
