"""Optometry clinical & privacy tests (Audit 5): RX 0.25D, ADD positive, IOP, transposition, encryption & PDFs."""
from __future__ import annotations

from decimal import Decimal
import pytest
from sqlalchemy import text

from app.extensions import db
from app.optometry.models import OptMedicalRecord, WorkOrder, WorkOrderPayment
from app.optometry.services import (
    OptometryClinicalValidationError,
    classify_iop,
    transpose_rx,
    validate_and_normalize_rx,
)


def test_spherocylindrical_transposition_and_rx_validation():
    t = transpose_rx("-2.00", "-1.00", 180)
    assert Decimal(str(t["sphere"])) == Decimal("-3.00")
    assert Decimal(str(t["cylinder"])) == Decimal("1.00")
    assert int(t["axis"]) == 90

    # Negative ADD must be rejected
    with pytest.raises(OptometryClinicalValidationError):
        validate_and_normalize_rx(sphere="-1.00", cylinder=None, axis=None, add_power="-1.50")

    # Non-0.25 step must be rejected
    with pytest.raises(OptometryClinicalValidationError):
        validate_and_normalize_rx(sphere="-1.10", cylinder=None, axis=None, add_power=None)


def test_iop_glaucoma_classification():
    assert classify_iop(24.0)["badge_class"] == "danger"
    assert classify_iop(16.0)["badge_class"] == "success"
    assert classify_iop(4.5)["badge_class"] == "warning"
    assert classify_iop(4.5)["is_alert"] is True


def test_optometry_encrypted_on_disk_and_work_order_recalc(app_instance):
    """[SEC-04] OptMedicalRecord.diagnosis must be stored as AES-256-GCM ciphertext in SQLite."""
    with app_instance.app_context():
        rec = OptMedicalRecord.query.first()
        assert rec is not None
        raw = db.session.execute(
            text("SELECT diagnosis FROM opt_medical_records WHERE id = :rid"),
            {"rid": rec.id},
        ).scalar_one()
        assert raw.startswith("v2:")

        wo = WorkOrder.query.first()
        assert wo is not None
        wo.payments.append(WorkOrderPayment(amount=Decimal("500.00"), note="Overpayment guard"))
        wo.recalc_amounts()
        assert wo.balance_amount == Decimal("0.00")
        assert wo.status == "paid"


def test_optometry_independent_glasses_pdf_vs_clinical_report(client):
    client.post("/demo-login/optometry", follow_redirects=True)
    glasses_pdf = client.get("/optometry/record/1/pdf/glasses")
    clinical_pdf = client.get("/optometry/record/1/pdf/clinical")
    assert glasses_pdf.status_code == 200 and glasses_pdf.data.startswith(b"%PDF-")
    assert clinical_pdf.status_code == 200 and clinical_pdf.data.startswith(b"%PDF-")
