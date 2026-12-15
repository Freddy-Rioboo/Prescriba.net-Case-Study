"""Waiting Room queue model."""
from __future__ import annotations

from datetime import datetime, timezone

from ..extensions import db
from ..security.encryption import EncryptedString


class WaitingRoomEntry(db.Model):
    __tablename__ = "waiting_room_entries"

    id = db.Column(db.Integer, primary_key=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey("medic_profiles.id"), nullable=False, index=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    consultation_type = db.Column(db.String(64), nullable=False)
    triage_notes = db.Column(EncryptedString(aad_context="WaitingRoomEntry.triage_notes"), nullable=True)
    status = db.Column(db.String(32), default="waiting", nullable=False)  # waiting | in_progress | done
    arrived_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    patient = db.relationship("Patients", lazy="joined")
