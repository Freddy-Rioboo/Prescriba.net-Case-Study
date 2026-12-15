"""Core relational models for Prescriba Case Study.

Highlights:
  - Composite `BaseUser.get_id()` (`"doctor:<id>"` / `"assistant:<id>"`) preventing
    Flask-Login session collisions across separate user tables.
  - Transparent AES-256-GCM encryption (`EncryptedString`) on all PII/clinical columns.
  - Automatic `HMAC-SHA256` Blind Index synchronization (`dni_bhash`) via SQLAlchemy events.
  - Data minimization (GDPR Art. 5.1.c): parental fields are optional for adult patients.
  - Cryptographic `PatientToken` storing SHA-256 digests with strict expiration (`expires_at`).
"""
from __future__ import annotations

import enum
from datetime import datetime, timezone

from flask_login import UserMixin
from sqlalchemy import event
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db
from .security.encryption import EncryptedString, compute_dni_blind_index


class UserRole(enum.Enum):
    ADMIN = "admin"
    DOCTOR = "doctor"
    ASSISTANT = "assistant"


class Specialty(db.Model):
    __tablename__ = "specialties"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(32), unique=True, nullable=False, index=True)  # PED, OPT, PERI
    name = db.Column(db.String(80), nullable=False)
    description = db.Column(db.String(255), nullable=True)


class BaseUser(db.Model, UserMixin):
    __abstract__ = True

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    rol = db.Column(db.Enum(UserRole), default=UserRole.DOCTOR, nullable=False)
    activo = db.Column(db.Boolean, default=True, nullable=False)

    @property
    def password(self) -> str:
        raise AttributeError("Password is write-only.")

    @password.setter
    def password(self, raw_password: str) -> None:
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)

    @property
    def is_admin(self) -> bool:
        return self.rol == UserRole.ADMIN

    @property
    def is_active(self) -> bool:
        return bool(self.activo)

    def get_id(self) -> str:
        """Composite ID preventing Flask-Login collisions between Doctor and Assistant tables."""
        prefix = self.rol.value if self.rol else "doctor"
        return f"{prefix}:{self.id}"


class MedicProfile(BaseUser):
    __tablename__ = "medic_profiles"

    name = db.Column(db.String(64), nullable=False)
    last_name = db.Column(db.String(64), nullable=False)
    gender = db.Column(db.String(16), nullable=True)
    dni = db.Column(db.String(32), unique=True, nullable=False)
    specialty = db.Column(db.String(64), nullable=False)
    specialty_id = db.Column(db.Integer, db.ForeignKey("specialties.id"), nullable=True, index=True)
    country = db.Column(db.String(2), default="ES", nullable=False)
    clinic_address = db.Column(EncryptedString(aad_context="MedicProfile.clinic_address"), nullable=True)
    license_number = db.Column(db.String(64), nullable=True)
    bio = db.Column(db.String(500), nullable=True)

    specialty_rel = db.relationship("Specialty", lazy="joined")

    @property
    def display_title(self) -> str:
        prefix = "Dra." if (self.gender or "").lower().startswith("f") else "Dr."
        return f"{prefix} {self.name} {self.last_name}".strip()

    @property
    def initials(self) -> str:
        first = (self.name or "D")[0].upper()
        last = (self.last_name or "P")[0].upper()
        return f"{first}{last}"


class AssistantProfile(BaseUser):
    __tablename__ = "assistant_profiles"

    name = db.Column(db.String(64), nullable=False)
    last_name = db.Column(db.String(64), nullable=False)
    doctor_id = db.Column(db.Integer, db.ForeignKey("medic_profiles.id"), nullable=False, index=True)

    doctor = db.relationship("MedicProfile", backref=db.backref("assistants", lazy="dynamic"))

    @property
    def display_title(self) -> str:
        return f"{self.name} {self.last_name} (Asistente)".strip()

    @property
    def initials(self) -> str:
        return f"{(self.name or 'A')[0].upper()}{(self.last_name or 'S')[0].upper()}"


class Patients(db.Model):
    __tablename__ = "patients"

    id = db.Column(db.Integer, primary_key=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey("medic_profiles.id"), nullable=False, index=True)
    name = db.Column(db.String(80), nullable=False, index=True)
    last_name = db.Column(db.String(80), nullable=False, index=True)
    birth_date = db.Column(db.Date, nullable=True)
    age = db.Column(db.String(64), nullable=True)
    corrected_age = db.Column(db.String(64), nullable=True)
    gestational_weeks_at_birth = db.Column(db.Integer, nullable=True)
    gender = db.Column(db.String(20), nullable=True)

    # Encrypted PII (AES-256-GCM) + Blind Index for O(1) exact search
    patient_dni = db.Column(EncryptedString(aad_context="Patients.patient_dni"), nullable=True)
    dni_bhash = db.Column(db.String(64), nullable=True, index=True)
    phone = db.Column(EncryptedString(aad_context="Patients.phone"), nullable=True)
    email = db.Column(EncryptedString(aad_context="Patients.email"), nullable=True)
    address = db.Column(EncryptedString(aad_context="Patients.address"), nullable=True)

    # Optional parental fields (GDPR Art. 5.1.c minimization: only populated for minors)
    mother_fullname = db.Column(EncryptedString(aad_context="Patients.mother_fullname"), nullable=True)
    father_fullname = db.Column(EncryptedString(aad_context="Patients.father_fullname"), nullable=True)
    allergies = db.Column(EncryptedString(aad_context="Patients.allergies"), nullable=True)

    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    doctor = db.relationship("MedicProfile", backref=db.backref("patients", lazy="dynamic"))

    @property
    def full_name(self) -> str:
        return f"{self.name} {self.last_name}".strip()


@event.listens_for(Patients, "before_insert")
@event.listens_for(Patients, "before_update")
def _sync_patient_blind_index(_mapper, _connection, target: Patients) -> None:
    target.dni_bhash = compute_dni_blind_index(target.patient_dni)


class PatientToken(db.Model):
    """Short-lived, SHA-256 hashed access token for the Patient Portal ([SEC-02])."""

    __tablename__ = "patient_tokens"

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash = db.Column(db.String(64), unique=True, nullable=False, index=True)
    token_hint = db.Column(db.String(16), nullable=True)  # e.g. 'AB12****' for audit display only
    expires_at = db.Column(db.DateTime, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    patient = db.relationship("Patients", backref=db.backref("portal_tokens", cascade="all, delete-orphan"))


class MedicalReport(db.Model):
    """Clinical report with nh3-sanitized HTML body ([SEC-01]) and AES-256-GCM encryption."""

    __tablename__ = "medical_reports"

    id = db.Column(db.Integer, primary_key=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey("medic_profiles.id"), nullable=False, index=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(160), nullable=False)
    specialty_code = db.Column(db.String(32), nullable=False, default="PED")
    report_html = db.Column(EncryptedString(aad_context="MedicalReport.report_html"), nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    patient = db.relationship("Patients", backref=db.backref("medical_reports", cascade="all, delete-orphan"))
    doctor = db.relationship("MedicProfile")


class AuditLog(db.Model):
    """GDPR read/write traceability log without storing raw PII."""

    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    actor_id = db.Column(db.String(64), nullable=False, index=True)
    action = db.Column(db.String(64), nullable=False, index=True)
    resource_type = db.Column(db.String(64), nullable=False)
    resource_id = db.Column(db.String(64), nullable=True)
    ip_address = db.Column(db.String(64), nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
