"""Perinatology study model with AES-256-GCM encryption for notes & calculated percentiles."""
from __future__ import annotations

from datetime import date, datetime, timezone

from ..extensions import db
from ..security.encryption import EncryptedJSON, EncryptedString


class PerinatologyStudy(db.Model):
    __tablename__ = "perinatology_studies"

    id = db.Column(db.Integer, primary_key=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey("medic_profiles.id"), nullable=False, index=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    study_date = db.Column(db.Date, default=date.today, nullable=False)
    trimester = db.Column(db.String(8), default="T2", nullable=False)  # T1 | T2 | T3 | ECO
    gestational_age_raw = db.Column(db.String(16), nullable=False)  # e.g. '24+6'

    # Structured biometric measurements (mm / g / Doppler indices)
    crl_mm = db.Column(db.Float, nullable=True)
    bpd_mm = db.Column(db.Float, nullable=True)
    hc_mm = db.Column(db.Float, nullable=True)
    ac_mm = db.Column(db.Float, nullable=True)
    fl_mm = db.Column(db.Float, nullable=True)
    efw_g = db.Column(db.Float, nullable=True)
    atrium_mm = db.Column(db.Float, nullable=True)
    umbilical_pi = db.Column(db.Float, nullable=True)
    ductus_venosus_pi = db.Column(db.Float, nullable=True)
    ophthalmic_mean_vps = db.Column(db.Float, nullable=True)

    # Encrypted clinical outputs & provenance tracking
    percentiles_json = db.Column(EncryptedJSON(aad_context="PerinatologyStudy.percentiles_json"), nullable=True)
    parser_warnings_json = db.Column(EncryptedJSON(aad_context="PerinatologyStudy.parser_warnings_json"), nullable=True)
    clinical_notes = db.Column(EncryptedString(aad_context="PerinatologyStudy.clinical_notes"), nullable=True)
    engine_version = db.Column(db.String(32), default="Perinatology-Ref-v2-LinearGA", nullable=False)

    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    patient = db.relationship("Patients", backref=db.backref("perinatology_studies", cascade="all, delete-orphan"))
    doctor = db.relationship("MedicProfile")
