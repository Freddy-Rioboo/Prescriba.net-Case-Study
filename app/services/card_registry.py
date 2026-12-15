"""Modular Dashboard Card Registry supporting general and specialty-scoped cards."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class DashboardCard:
    key: str
    title: str
    title_en: str
    description: str
    description_en: str
    route: str
    icon: str
    target_specialties: Optional[tuple[str, ...]] = None
    required_roles: tuple[str, ...] = ("doctor", "assistant")
    badge: str = ""


class CardRegistry:
    """Declarative registry allowing new specialties to plug into the Dashboard cleanly."""

    def __init__(self) -> None:
        self._cards: list[DashboardCard] = []

    def register(self, card: DashboardCard) -> None:
        self._cards = [c for c in self._cards if c.key != card.key]
        self._cards.append(card)

    def list_for_context(self, specialty_code: str, role_value: str) -> list[DashboardCard]:
        spec = (specialty_code or "").upper()
        result: list[DashboardCard] = []
        for card in self._cards:
            if card.target_specialties is not None and spec not in card.target_specialties:
                continue
            if role_value != "admin" and role_value not in card.required_roles:
                continue
            result.append(card)
        return result


card_registry = CardRegistry()

# General cards
card_registry.register(
    DashboardCard(
        key="patients",
        title="Pacientes",
        title_en="Patients",
        description="Directorio cifrado con búsqueda Blind Index (HMAC-SHA256) y paginación.",
        description_en="Encrypted directory with Blind Index (HMAC-SHA256) lookup & pagination.",
        route="/patients",
        icon="groups",
        target_specialties=None,
        required_roles=("doctor", "assistant"),
    )
)
card_registry.register(
    DashboardCard(
        key="waiting_room",
        title="Sala de Espera",
        title_en="Waiting Room",
        description="Cola de llegada, triaje y prellenado automático hacia la especialidad.",
        description_en="Arrival queue, triage, and prefill routing into clinical forms.",
        route="/waiting-room/",
        icon="event_seat",
        target_specialties=None,
        required_roles=("doctor", "assistant"),
    )
)
card_registry.register(
    DashboardCard(
        key="reports",
        title="Informes Médicos",
        title_en="Medical Reports",
        description="Editor clínico protegido contra XSS con nh3 y cifrado AES-256-GCM.",
        description_en="Clinical report editor sanitized with nh3 & AES-256-GCM at rest.",
        route="/reports/",
        icon="description",
        target_specialties=None,
        required_roles=("doctor",),
    )
)

# Specialty-scoped cards
card_registry.register(
    DashboardCard(
        key="pediatria_workspace",
        title="Pediatría · Consultas & OMS",
        title_en="Pediatrics · Consultations & WHO",
        description="Edad neonatal en días, AAP prematuros, curvas OMS LMS y calculadora Dose Ceiling.",
        description_en="Neonatal age in days, AAP prematurity, WHO LMS charts & Dose Ceiling calculator.",
        route="/pediatria/",
        icon="child_care",
        target_specialties=("PED",),
        required_roles=("doctor",),
        badge="WHO LMS",
    )
)
card_registry.register(
    DashboardCard(
        key="optometry_workspace",
        title="Optometría · Refracción & Taller",
        title_en="Optometry · Refraction & Lab Orders",
        description="RX validada (0.25 D), alertas PIO/glaucoma, transposición y órdenes de taller.",
        description_en="Validated RX (0.25 D), IOP glaucoma alerts, transposition & lab work orders.",
        route="/optometry/",
        icon="visibility",
        target_specialties=("OPT",),
        required_roles=("doctor",),
        badge="AES-GCM",
    )
)
card_registry.register(
    DashboardCard(
        key="perinatology_workspace",
        title="Perinatología · Biometría & PDF",
        title_en="Perinatology · Biometry & PDF Parser",
        description="Extracción segura de ecografías PDF, interpolación 24+6 y percentiles citados.",
        description_en="Safe ultrasound PDF ingestion, 24+6 day interpolation & cited percentiles.",
        route="/ginecobstetra/",
        icon="pregnant_woman",
        target_specialties=("PERI",),
        required_roles=("doctor",),
        badge="PDF Parser",
    )
)
