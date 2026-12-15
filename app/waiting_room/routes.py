"""Waiting Room routes: queue management and prefill routing into clinical specialties."""
from __future__ import annotations

from flask import flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..models import MedicProfile, Patients
from ..security.hardening import require_patient_ownership, resolve_owner_doctor_id
from ..services.consultation_types import get_consultation_types
from ..services.prefill_adapters import resolve_consultation_redirect
from . import waiting_room_bp
from .models import WaitingRoomEntry


def _owner_specialty_code(owner_id: int) -> str:
    doc = db.session.get(MedicProfile, owner_id)
    if doc and doc.specialty_rel:
        return doc.specialty_rel.code
    return "PED"


@waiting_room_bp.route("/", methods=["GET"])
@login_required
def queue():
    owner_id = resolve_owner_doctor_id(current_user)
    entries = (
        WaitingRoomEntry.query.filter_by(doctor_id=owner_id)
        .order_by(WaitingRoomEntry.arrived_at.asc())
        .all()
    )
    patients = Patients.query.filter_by(doctor_id=owner_id).order_by(Patients.name.asc()).all()
    spec_code = _owner_specialty_code(owner_id)
    consultation_types = get_consultation_types(spec_code)
    return render_template(
        "waiting_room/queue.html",
        entries=entries,
        patients=patients,
        consultation_types=consultation_types,
        spec_code=spec_code,
    )


@waiting_room_bp.route("/add", methods=["POST"])
@login_required
def add_entry():
    owner_id = resolve_owner_doctor_id(current_user)
    patient_id = request.form.get("patient_id", type=int)
    consultation_type = (request.form.get("consultation_type") or "").strip()
    triage_notes = (request.form.get("triage_notes") or "").strip()

    patient = db.session.get(Patients, patient_id) if patient_id else None
    if patient is None:
        flash("Selecciona un paciente válido.", "warning")
        return redirect(url_for("waiting_room.queue"))
    require_patient_ownership(patient)

    entry = WaitingRoomEntry(
        doctor_id=owner_id,
        patient_id=patient.id,
        consultation_type=consultation_type or "ped_control",
        triage_notes=triage_notes,
        status="waiting",
    )
    db.session.add(entry)
    db.session.commit()
    flash(f"{patient.full_name} añadido a la sala de espera.", "success")
    return redirect(url_for("waiting_room.queue"))


@waiting_room_bp.route("/attend/<int:entry_id>", methods=["POST"])
@login_required
def attend_entry(entry_id: int):
    owner_id = resolve_owner_doctor_id(current_user)
    entry = db.session.get(WaitingRoomEntry, entry_id)
    if entry is None or entry.doctor_id != owner_id:
        flash("Registro no encontrado.", "warning")
        return redirect(url_for("waiting_room.queue"))

    entry.status = "in_progress"
    db.session.commit()

    # Store prefill context in session for specialty form
    session["prefill_triage_notes"] = entry.triage_notes or ""
    session["prefill_waiting_entry_id"] = entry.id

    if getattr(current_user, "rol", None) and current_user.rol.value == "assistant":
        flash("Paciente marcado en atención (los asistentes no acceden al historial clínico).", "info")
        return redirect(url_for("waiting_room.queue"))

    return redirect(resolve_consultation_redirect(entry.consultation_type, entry.patient_id))
