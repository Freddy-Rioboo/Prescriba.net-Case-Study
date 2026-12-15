"""Optometry clinical routes: validated RX (0.25 D), IOP alerts, Work Orders & dual PDFs."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from flask import Response, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..models import Patients
from ..security.hardening import require_patient_ownership, resolve_owner_doctor_id, specialty_required
from ..services.pdf_common import build_clinical_pdf
from . import optometry_bp
from .models import OptMedicalRecord, WorkOrder, WorkOrderPayment
from .services import (
    OptometryClinicalValidationError,
    classify_iop,
    format_rx_table_row,
    transpose_rx,
    validate_and_normalize_rx,
    validate_pupillary_distance,
)


@optometry_bp.route("/")
@login_required
@specialty_required("optometry")
def workspace():
    owner_id = resolve_owner_doctor_id(current_user)
    patients = Patients.query.filter_by(doctor_id=owner_id).order_by(Patients.name.asc()).all()
    records = (
        OptMedicalRecord.query.filter_by(doctor_id=owner_id)
        .order_by(OptMedicalRecord.consultation_date.desc(), OptMedicalRecord.id.desc())
        .limit(12)
        .all()
    )
    orders = (
        WorkOrder.query.filter_by(doctor_id=owner_id)
        .order_by(WorkOrder.created_at.desc())
        .limit(10)
        .all()
    )
    return render_template(
        "optometry/workspace.html",
        patients=patients,
        records=records,
        orders=orders,
        classify_iop=classify_iop,
    )


@optometry_bp.route("/consultation/new/<int:patient_id>", methods=["GET", "POST"])
@login_required
@specialty_required("optometry")
def new_consultation(patient_id: int):
    patient = db.session.get(Patients, patient_id)
    require_patient_ownership(patient)

    if request.method == "POST":
        try:
            rx_od = validate_and_normalize_rx(
                sphere=request.form.get("od_sphere"),
                cylinder=request.form.get("od_cylinder"),
                axis=request.form.get("od_axis"),
                add_power=request.form.get("od_add"),
            )
            rx_oi = validate_and_normalize_rx(
                sphere=request.form.get("oi_sphere"),
                cylinder=request.form.get("oi_cylinder"),
                axis=request.form.get("oi_axis"),
                add_power=request.form.get("oi_add"),
            )
            dp_raw = (request.form.get("pupillary_distance_mm") or "").strip()
            dp_val = validate_pupillary_distance(dp_raw) if dp_raw else None
        except OptometryClinicalValidationError as exc:
            flash(f"Validación óptica: {exc}", "danger")
            return render_template("optometry/new_consultation.html", patient=patient, form_data=request.form)

        iop_od = request.form.get("iop_od", type=float)
        iop_oi = request.form.get("iop_oi", type=float)

        rec = OptMedicalRecord(
            doctor_id=resolve_owner_doctor_id(current_user),
            patient_id=patient.id,
            consultation_date=date.today(),
            reason=(request.form.get("reason") or "").strip(),
            personal_antecedents=(request.form.get("personal_antecedents") or "").strip(),
            anterior_segment=(request.form.get("anterior_segment") or "").strip(),
            ocular_fundus=(request.form.get("ocular_fundus") or "").strip(),
            diagnosis=(request.form.get("diagnosis") or "").strip(),
            rx_json={
                "OD": {k: (str(v) if v is not None else None) for k, v in rx_od.items()},
                "OI": {k: (str(v) if v is not None else None) for k, v in rx_oi.items()},
            },
            iop_od=iop_od,
            iop_oi=iop_oi,
            pupillary_distance_mm=float(dp_val) if dp_val is not None else None,
        )
        db.session.add(rec)
        db.session.commit()
        flash("Consulta optométrica validada y cifrada (AES-256-GCM) correctamente.", "success")
        return redirect(url_for("optometry.workspace"))

    return render_template("optometry/new_consultation.html", patient=patient, form_data={})


@optometry_bp.route("/api/transpose", methods=["POST"])
@login_required
@specialty_required("optometry")
def api_transpose():
    payload = request.get_json(silent=True) or {}
    try:
        res = transpose_rx(payload.get("sphere"), payload.get("cylinder"), payload.get("axis"))
    except OptometryClinicalValidationError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
    return jsonify({"ok": True, "result": {k: (str(v) if v is not None else None) for k, v in res.items()}})


@optometry_bp.route("/work-orders/new/<int:patient_id>", methods=["POST"])
@login_required
@specialty_required("optometry")
def new_work_order(patient_id: int):
    patient = db.session.get(Patients, patient_id)
    require_patient_ownership(patient)
    total = Decimal(str(request.form.get("total_amount") or "120.00"))
    initial_payment = Decimal(str(request.form.get("initial_payment") or "0.00"))

    order = WorkOrder(
        doctor_id=resolve_owner_doctor_id(current_user),
        patient_id=patient.id,
        lens_design=(request.form.get("lens_design") or "Monofocal Antirreflejo").strip(),
        lens_material=(request.form.get("lens_material") or "Policarbonato 1.59").strip(),
        frame_notes=(request.form.get("frame_notes") or "Montura acetato").strip(),
        od_dp=(request.form.get("od_dp") or "31.5").strip(),
        oi_dp=(request.form.get("oi_dp") or "31.5").strip(),
        total_amount=total,
    )
    db.session.add(order)
    db.session.flush()
    if initial_payment > Decimal("0.00"):
        order.payments.append(WorkOrderPayment(amount=initial_payment, note="Abono inicial"))
    order.recalc_amounts()
    db.session.commit()
    flash("Orden de trabajo óptica creada correctamente.", "success")
    return redirect(url_for("optometry.workspace"))


def _rx_table(rec: OptMedicalRecord) -> list[list[str]]:
    rx = rec.rx_json or {}
    rows = [["Ojo", "Esfera (SPH)", "Cilindro (CYL)", "Eje (AXIS)", "Adición (ADD)", "AV"]]
    for eye in ("OD", "OI"):
        item = rx.get(eye) or {}
        rows.append(
            format_rx_table_row(
                eye,
                item.get("sphere"),
                item.get("cylinder"),
                item.get("axis"),
                item.get("add_power"),
                item.get("visual_acuity"),
            )
        )
    return rows


@optometry_bp.route("/record/<int:record_id>/pdf/glasses")
@login_required
@specialty_required("optometry")
def download_glasses_prescription_pdf(record_id: int):
    """Independent Optical Prescription PDF hiding sensitive medical antecedents ([BAJA-03])."""
    rec = db.session.get(OptMedicalRecord, record_id)
    if rec is None:
        return redirect(url_for("optometry.workspace"))
    require_patient_ownership(rec.patient)

    dp_txt = f"DP: {rec.pupillary_distance_mm:.1f} mm" if rec.pupillary_distance_mm else "DP: —"
    pdf_bytes = build_clinical_pdf(
        document_title="Prescripción Óptica (Receta Exclusiva para Óptica)",
        doctor_name=rec.doctor.display_title,
        doctor_specialty=rec.doctor.specialty,
        doctor_license=rec.doctor.license_number or "OPT-DEMO-01",
        patient_name=rec.patient.full_name,
        patient_meta=f"Fecha: {rec.consultation_date.isoformat()} | {dp_txt}",
        table_data=_rx_table(rec),
        sections=[
            (
                "Privacidad Clínica (RGPD)",
                "Este documento contiene únicamente la fórmula óptica necesaria para confección de lentes, "
                "excluyendo antecedentes médicos, biomicroscopía y fondo de ojo.",
            )
        ],
    )
    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={"Content-Disposition": f'inline; filename="receta_optica_{rec.id}.pdf"'},
    )


@optometry_bp.route("/record/<int:record_id>/pdf/clinical")
@login_required
@specialty_required("optometry")
def download_clinical_report_pdf(record_id: int):
    """Full Optometry Clinical Report PDF including IOP, biomicroscopy, and ocular fundus."""
    rec = db.session.get(OptMedicalRecord, record_id)
    if rec is None:
        return redirect(url_for("optometry.workspace"))
    require_patient_ownership(rec.patient)

    iop_txt = f"PIO OD: {rec.iop_od or '—'} mmHg | PIO OI: {rec.iop_oi or '—'} mmHg"
    pdf_bytes = build_clinical_pdf(
        document_title="Informe Clínico Optométrico Completo",
        doctor_name=rec.doctor.display_title,
        doctor_specialty=rec.doctor.specialty,
        doctor_license=rec.doctor.license_number or "OPT-DEMO-01",
        patient_name=rec.patient.full_name,
        patient_meta=iop_txt,
        table_data=_rx_table(rec),
        sections=[
            ("Antecedentes Personales", rec.personal_antecedents or "Sin antecedentes relevantes"),
            ("Biomicroscopía (Segmento Anterior)", rec.anterior_segment or "Sin alteraciones"),
            ("Fondo de Ojo", rec.ocular_fundus or "Papila y mácula conservadas"),
            ("Diagnóstico", rec.diagnosis or "Ametropía corregida"),
        ],
    )
    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={"Content-Disposition": f'inline; filename="informe_optometria_{rec.id}.pdf"'},
    )
