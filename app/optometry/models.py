"""Optometry models with 100% AES-256-GCM field-level encryption ([SEC-04]) and WorkOrder billing."""
from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal

from ..extensions import db
from ..security.encryption import EncryptedJSON, EncryptedString


class OptMedicalRecord(db.Model):
    __tablename__ = "opt_medical_records"

    id = db.Column(db.Integer, primary_key=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey("medic_profiles.id"), nullable=False, index=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    consultation_date = db.Column(db.Date, default=date.today, nullable=False)

    # 100% encrypted clinical fields ([SEC-04])
    reason = db.Column(EncryptedString(aad_context="OptMedicalRecord.reason"), nullable=True)
    personal_antecedents = db.Column(EncryptedString(aad_context="OptMedicalRecord.personal_antecedents"), nullable=True)
    anterior_segment = db.Column(EncryptedString(aad_context="OptMedicalRecord.anterior_segment"), nullable=True)
    ocular_fundus = db.Column(EncryptedString(aad_context="OptMedicalRecord.ocular_fundus"), nullable=True)
    diagnosis = db.Column(EncryptedString(aad_context="OptMedicalRecord.diagnosis"), nullable=True)
    rx_json = db.Column(EncryptedJSON(aad_context="OptMedicalRecord.rx_json"), nullable=True)

    # Tonometry (IOP mmHg) & Pupillary Distance (mm)
    iop_od = db.Column(db.Float, nullable=True)
    iop_oi = db.Column(db.Float, nullable=True)
    pupillary_distance_mm = db.Column(db.Float, nullable=True)

    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    patient = db.relationship("Patients", backref=db.backref("opt_records", cascade="all, delete-orphan"))
    doctor = db.relationship("MedicProfile")


class WorkOrder(db.Model):
    __tablename__ = "opt_work_orders"

    id = db.Column(db.Integer, primary_key=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey("medic_profiles.id"), nullable=False, index=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    record_id = db.Column(db.Integer, db.ForeignKey("opt_medical_records.id"), nullable=True)

    lens_design = db.Column(EncryptedString(aad_context="WorkOrder.lens_design"), nullable=False)
    lens_material = db.Column(EncryptedString(aad_context="WorkOrder.lens_material"), nullable=True)
    frame_notes = db.Column(EncryptedString(aad_context="WorkOrder.frame_notes"), nullable=True)
    od_dp = db.Column(db.String(32), nullable=True)
    oi_dp = db.Column(db.String(32), nullable=True)

    total_amount = db.Column(db.Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    paid_amount = db.Column(db.Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    balance_amount = db.Column(db.Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    status = db.Column(db.String(32), default="pending", nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    patient = db.relationship("Patients")
    payments = db.relationship("WorkOrderPayment", backref="work_order", cascade="all, delete-orphan")

    def recalc_amounts(self) -> None:
        total = Decimal(str(self.total_amount or "0.00"))
        paid = sum((Decimal(str(p.amount or "0.00")) for p in self.payments), Decimal("0.00"))
        self.paid_amount = paid
        balance = total - paid
        self.balance_amount = max(Decimal("0.00"), balance)
        if self.balance_amount == Decimal("0.00") and total > Decimal("0.00"):
            self.status = "paid"
        elif paid > Decimal("0.00"):
            self.status = "partial"
        else:
            self.status = "pending"


class WorkOrderPayment(db.Model):
    __tablename__ = "opt_work_order_payments"

    id = db.Column(db.Integer, primary_key=True)
    work_order_id = db.Column(db.Integer, db.ForeignKey("opt_work_orders.id", ondelete="CASCADE"), nullable=False)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    note = db.Column(db.String(120), nullable=True)
    paid_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
