"""Shared ReportLab PDF layout helpers (eliminates style duplication across specialties)."""
from __future__ import annotations

from datetime import datetime, timezone
import io
from typing import Sequence

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

BRAND_PRIMARY = colors.HexColor("#0077B6")
BRAND_DARK = colors.HexColor("#144B5C")
BRAND_LIGHT = colors.HexColor("#E8F6FA")


def build_clinical_pdf(
    *,
    document_title: str,
    doctor_name: str,
    doctor_specialty: str,
    doctor_license: str,
    patient_name: str,
    patient_meta: str,
    sections: Sequence[tuple[str, str]],
    table_data: Sequence[Sequence[str]] | None = None,
    footer_note: str = "Prescriba Public Case Study · Synthetic Demo Data · Generated with ReportLab",
) -> bytes:
    """Render a clean, vector clinical PDF document in memory."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "PrescribaTitle",
        parent=styles["Heading1"],
        fontSize=15,
        textColor=BRAND_DARK,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "PrescribaSub",
        parent=styles["Normal"],
        fontSize=9.5,
        textColor=colors.HexColor("#4B5563"),
        spaceAfter=10,
    )
    heading_style = ParagraphStyle(
        "PrescribaHeading",
        parent=styles["Heading3"],
        fontSize=11,
        textColor=BRAND_PRIMARY,
        spaceBefore=8,
        spaceAfter=3,
    )
    body_style = ParagraphStyle(
        "PrescribaBody",
        parent=styles["Normal"],
        fontSize=10,
        leading=14,
        spaceAfter=6,
    )
    footer_style = ParagraphStyle(
        "PrescribaFooter",
        parent=styles["Normal"],
        fontSize=8,
        textColor=colors.grey,
        spaceBefore=18,
    )

    story = [
        Paragraph(f"<b>PRESCRIBA</b> · {document_title}", title_style),
        Paragraph(
            f"{doctor_name} | {doctor_specialty} | Colegiado/Reg: {doctor_license or 'DEMO-001'}<br/>"
            f"Fecha de emisión: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
            subtitle_style,
        ),
        Table(
            [[f"Paciente: {patient_name}", patient_meta]],
            colWidths=[9.5 * cm, 7.5 * cm],
            style=TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), BRAND_LIGHT),
                    ("BOX", (0, 0), (-1, -1), 0.75, BRAND_PRIMARY),
                    ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            ),
        ),
        Spacer(1, 10),
    ]

    if table_data:
        tbl = Table(table_data, repeatRows=1)
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), BRAND_DARK),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(tbl)
        story.append(Spacer(1, 10))

    for sec_title, sec_body in sections:
        story.append(Paragraph(sec_title, heading_style))
        safe_body = (sec_body or "—").replace("\n", "<br/>")
        story.append(Paragraph(safe_body, body_style))

    story.append(Paragraph(footer_note, footer_style))
    doc.build(story)
    return buf.getvalue()
