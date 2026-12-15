"""Pediatrics domain models with AES-256-GCM encryption and structured WHO LMS anthropometry."""
from __future__ import annotations

from datetime import date, datetime, timezone

from ..extensions import db
from ..security.encryption import EncryptedJSON, EncryptedString


class PediatricRecord(db.Model):
    __tablename__ = "medical_records"

    id = db.Column(db.Integer, primary_key=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey("medic_profiles.id"), nullable=False, index=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    consultation_date = db.Column(db.Date, default=date.today, nullable=False)
    consultation_mode = db.Column(db.String(32), default="control", nullable=False)  # control | triage
    age_at_date = db.Column(db.String(64), nullable=True)
    corrected_age_at_date = db.Column(db.String(64), nullable=True)

    weight = db.Column(db.String(32), nullable=True)
    height = db.Column(db.String(32), nullable=True)
    circumference_head = db.Column(db.String(32), nullable=True)
    temperature = db.Column(db.String(32), nullable=True)

    # Encrypted clinical notes & WHO LMS evaluation
    reason = db.Column(EncryptedString(aad_context="PediatricRecord.reason"), nullable=True)
    physical_exam = db.Column(EncryptedString(aad_context="PediatricRecord.physical_exam"), nullable=True)
    diagnosis = db.Column(EncryptedString(aad_context="PediatricRecord.diagnosis"), nullable=True)
    prescription = db.Column(EncryptedString(aad_context="PediatricRecord.prescription"), nullable=True)
    anthropometry_json = db.Column(EncryptedJSON(aad_context="PediatricRecord.anthropometry_json"), nullable=True)

    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    patient = db.relationship("Patients", backref=db.backref("pediatric_records", cascade="all, delete-orphan"))
    doctor = db.relationship("MedicProfile")

    @property
    def bmi(self):
        if isinstance(self.anthropometry_json, dict):
            return self.anthropometry_json.get("bmi")
        return None
