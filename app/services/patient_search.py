"""Parameterized multitenant patient search using Blind Index (HMAC-SHA256) + ORM filters.

Fixes [CRIT-02] (strict `doctor_id` isolation), [CRIT-03] (zero string-interpolated SQL),
and [MED-02] (paginated results instead of unbounded `.all()`).
"""
from __future__ import annotations

from sqlalchemy import or_

from ..models import Patients
from ..security.encryption import compute_dni_blind_index


def search_patients_paginated(doctor_id: int, query: str = "", page: int = 1, per_page: int = 12):
    """Search a doctor's patients by name or encrypted DNI (via HMAC Blind Index)."""
    stmt = Patients.query.filter(Patients.doctor_id == doctor_id)
    cleaned = (query or "").strip()
    if cleaned:
        pattern = f"%{cleaned}%"
        dni_hash = compute_dni_blind_index(cleaned)
        conditions = [
            Patients.name.ilike(pattern),
            Patients.last_name.ilike(pattern),
        ]
        if dni_hash:
            conditions.append(Patients.dni_bhash == dni_hash)
        stmt = stmt.filter(or_(*conditions))

    return stmt.order_by(Patients.created_at.desc(), Patients.id.desc()).paginate(
        page=max(1, page),
        per_page=max(1, min(per_page, 50)),
        error_out=False,
    )
