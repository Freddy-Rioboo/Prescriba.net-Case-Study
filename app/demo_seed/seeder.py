"""Idempotent synthetic clinical seeder populating all 3 specialties + Assistant + Patient Portal.

100% fictional patients, encrypted at rest with AES-256-GCM + HMAC-SHA256 Blind Index.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from ..adapters.demo_reset import mark_seeded_now
from ..adapters.mail import MailMessage, sandbox_outbox
from ..extensions import db
from ..ginecobstetra.models import PerinatologyStudy
from ..ginecobstetra.percentile import evaluate_perinatology_study
from ..models import AssistantProfile, MedicalReport, MedicProfile, Patients, PatientToken, Specialty, UserRole
from ..optometry.models import OptMedicalRecord, WorkOrder, WorkOrderPayment
from ..pediatria.models import PediatricRecord
from ..pediatria.services import calculate_chronological_age, calculate_corrected_age, evaluate_anthropometry
from ..security.hardening import hash_patient_token, sanitize_clinical_html
from ..waiting_room.models import WaitingRoomEntry

DEMO_PASSWORD = "PrescribaDemo2026!"
DEMO_PORTAL_TOKEN = "PRESDEMO2026"


def ensure_demo_seeded() -> dict[str, str] | None:
    """Seed synthetic clinical data only if the SQLite database is currently empty."""
    if MedicProfile.query.first() is not None:
        return None
    summary = seed_demo_data()
    mark_seeded_now()
    return summary


def seed_demo_data() -> dict[str, str]:
    """Populate specialties, 3 demo doctors, 1 assistant, synthetic patients, consultations & tokens."""
    spec_ped = Specialty(code="PED", name="Pediatría", description="Atención neonatal, infantil y curvas OMS")
    spec_opt = Specialty(code="OPT", name="Optometría", description="Refracción, tonometría y taller óptico")
    spec_peri = Specialty(code="PERI", name="Perinatología", description="Medicina materno-fetal y biometría Doppler")
    db.session.add_all([spec_ped, spec_opt, spec_peri])
    db.session.flush()

    doc_ped = MedicProfile(
        username="dra_martin",
        email="dra.martin@demo.prescriba.net",
        name="Elena",
        last_name="Martín",
        gender="Femenino",
        dni="DOC-PED-001",
        specialty="Pediatría",
        specialty_id=spec_ped.id,
        rol=UserRole.DOCTOR,
        license_number="ES-PED-202601",
        clinic_address="Clínica Demo Atlántico, A Coruña",
    )
    doc_ped.password = DEMO_PASSWORD

    doc_opt = MedicProfile(
        username="dr_mendoza",
        email="dr.mendoza@demo.prescriba.net",
        name="Carlos",
        last_name="Mendoza",
        gender="Masculino",
        dni="DOC-OPT-002",
        specialty="Optometría",
        specialty_id=spec_opt.id,
        rol=UserRole.DOCTOR,
        license_number="ES-OPT-202602",
        clinic_address="Centro Visual Demo Norte, Madrid",
    )
    doc_opt.password = DEMO_PASSWORD

    doc_peri = MedicProfile(
        username="dra_vega",
        email="dra.vega@demo.prescriba.net",
        name="Sofía",
        last_name="Vega",
        gender="Femenino",
        dni="DOC-PERI-003",
        specialty="Perinatología",
        specialty_id=spec_peri.id,
        rol=UserRole.DOCTOR,
        license_number="ES-PERI-202603",
        clinic_address="Unidad Materno-Fetal Demo, Valencia",
    )
    doc_peri.password = DEMO_PASSWORD

    db.session.add_all([doc_ped, doc_opt, doc_peri])
    db.session.flush()

    asst = AssistantProfile(
        username="asistente_demo",
        email="asistente@demo.prescriba.net",
        name="Lucía",
        last_name="Ríos",
        doctor_id=doc_ped.id,
        rol=UserRole.ASSISTANT,
    )
    asst.password = DEMO_PASSWORD
    db.session.add(asst)

    today = date.today()

    # ------------------------------------------------------------------
    # 1. PEDIATRICS SYNTHETIC PATIENTS (Neonate, Preterm AAP, Toddler with OMS history)
    # ------------------------------------------------------------------
    p_neo = Patients(
        doctor_id=doc_ped.id,
        name="Mateo",
        last_name="Navarro Demo",
        birth_date=today - timedelta(days=14),
        age="14 días",
        gender="Masculino",
        patient_dni="PED-1001",
        phone="+34 600 100 001",
        email="familia.navarro@synthetic.demo",
        mother_fullname="Laura Navarro (Ficticio)",
        allergies="Ninguna conocida",
    )
    p_preterm = Patients(
        doctor_id=doc_ped.id,
        name="Valeria",
        last_name="Serrano Demo",
        birth_date=today - timedelta(days=95),
        age=calculate_chronological_age(today - timedelta(days=95), today),
        corrected_age=calculate_corrected_age(today - timedelta(days=95), today, 32),
        gestational_weeks_at_birth=32,
        gender="Femenino",
        patient_dni="PED-1002",
        email="familia.serrano@synthetic.demo",
        mother_fullname="Carmen Serrano (Ficticio)",
        allergies="Ninguna",
    )
    p_toddler = Patients(
        doctor_id=doc_ped.id,
        name="Lucas",
        last_name="Campos Demo",
        birth_date=today - timedelta(days=540),
        age=calculate_chronological_age(today - timedelta(days=540), today),
        gender="Masculino",
        patient_dni="PED-1003",
        email="familia.campos@synthetic.demo",
        mother_fullname="Marta Campos (Ficticio)",
        allergies="Penicilina (rash leve)",
    )
    db.session.add_all([p_neo, p_preterm, p_toddler])
    db.session.flush()

    # Historical OMS growth controls for Lucas (so Chart.js shows an evolutionary growth curve)
    for months_ago, w_kg, h_cm, hc_cm, diag, rx in [
        (15, "6.2 kg", "61.5 cm", "40.8 cm", "Control sano 3 meses", "Vitamina D3 400 UI/día"),
        (12, "7.9 kg", "67.8 cm", "43.4 cm", "Control sano 6 meses · Inicio AC", "Vitamina D3 400 UI/día"),
        (6, "9.7 kg", "76.0 cm", "46.1 cm", "Control sano 12 meses", "Esquema vacunal al día"),
        (0, "11.1 kg", "82.4 cm", "47.6 cm", "Control sano 18 meses · Crecimiento P50 OMS", "Paracetamol 100mg/ml: 1.6 ml cada 6h si fiebre >38.5°C"),
    ]:
        c_date = today - timedelta(days=months_ago * 30)
        anthro = evaluate_anthropometry(
            weight_raw=w_kg,
            height_raw=h_cm,
            head_circ_raw=hc_cm,
            birth_date=p_toddler.birth_date,
            consultation_date=c_date,
            gender="Masculino",
        )
        db.session.add(
            PediatricRecord(
                doctor_id=doc_ped.id,
                patient_id=p_toddler.id,
                consultation_date=c_date,
                age_at_date=calculate_chronological_age(p_toddler.birth_date, c_date),
                weight=w_kg,
                height=h_cm,
                circumference_head=hc_cm,
                temperature="36.6 °C",
                reason="Control periódico de crecimiento y neurodesarrollo",
                diagnosis=diag,
                prescription=rx,
                anthropometry_json=anthro,
            )
        )

    # Neonate record
    db.session.add(
        PediatricRecord(
            doctor_id=doc_ped.id,
            patient_id=p_neo.id,
            consultation_date=today,
            age_at_date="14 días",
            weight="3.6 kg",
            height="51.2 cm",
            circumference_head="35.4 cm",
            temperature="36.7 °C",
            reason="Control neonatal de los 14 días",
            diagnosis="Recién nacido sano con ganancia ponderal adecuada",
            prescription="Lactancia materna exclusiva a demanda · Vitamina D3 400 UI/día",
            anthropometry_json=evaluate_anthropometry(
                weight_raw="3.6 kg",
                height_raw="51.2 cm",
                head_circ_raw="35.4 cm",
                birth_date=p_neo.birth_date,
                consultation_date=today,
                gender="Masculino",
            ),
        )
    )

    # ------------------------------------------------------------------
    # 2. OPTOMETRY SYNTHETIC PATIENTS (Validated RX, Glaucoma IOP Alert, Work Order)
    # ------------------------------------------------------------------
    p_opt1 = Patients(
        doctor_id=doc_opt.id,
        name="Andrés",
        last_name="Morales Demo",
        birth_date=date(1978, 5, 14),
        age="48 años",
        gender="Masculino",
        patient_dni="OPT-2001",
        email="andres.morales@synthetic.demo",
    )
    p_opt2 = Patients(
        doctor_id=doc_opt.id,
        name="Beatriz",
        last_name="Delgado Demo",
        birth_date=date(1992, 9, 22),
        age="34 años",
        gender="Femenino",
        patient_dni="OPT-2002",
        email="beatriz.delgado@synthetic.demo",
    )
    db.session.add_all([p_opt1, p_opt2])
    db.session.flush()

    opt_rec1 = OptMedicalRecord(
        doctor_id=doc_opt.id,
        patient_id=p_opt1.id,
        consultation_date=today - timedelta(days=2),
        reason="Visión borrosa de cerca y cefalea vespertina",
        personal_antecedents="Antecedente familiar de glaucoma (madre)",
        anterior_segment="Córnea transparente, cámara anterior amplia",
        ocular_fundus="Excavación papilar 0.5 AO, mácula conservada",
        diagnosis="Astigmatismo miópico compuesto + Presbicia · Sospecha hipertensión ocular (PIO OD 24 mmHg)",
        rx_json={
            "OD": {"sphere": "-1.75", "cylinder": "-0.75", "axis": "180", "add_power": "+1.75"},
            "OI": {"sphere": "-1.50", "cylinder": "-0.50", "axis": "175", "add_power": "+1.75"},
        },
        iop_od=24.0,
        iop_oi=19.5,
        pupillary_distance_mm=63.0,
    )
    db.session.add(opt_rec1)
    db.session.flush()

    wo = WorkOrder(
        doctor_id=doc_opt.id,
        patient_id=p_opt1.id,
        record_id=opt_rec1.id,
        lens_design="Progresivo Digital Freeform + Filtro Luz Azul",
        lens_material="Alto Índice 1.67",
        frame_notes="Montura titanio gris oscuro",
        od_dp="31.5",
        oi_dp="31.5",
        total_amount=Decimal("240.00"),
    )
    db.session.add(wo)
    db.session.flush()
    wo.payments.append(WorkOrderPayment(amount=Decimal("100.00"), note="Anticipo taller"))
    wo.recalc_amounts()

    # ------------------------------------------------------------------
    # 3. PERINATOLOGY SYNTHETIC PATIENTS (Interpolated GA 24+6 & T3 Doppler)
    # ------------------------------------------------------------------
    p_peri1 = Patients(
        doctor_id=doc_peri.id,
        name="Isabel",
        last_name="Romero Demo",
        birth_date=date(1994, 3, 18),
        age="32 años",
        gender="Femenino",
        patient_dni="PERI-3001",
        email="isabel.romero@synthetic.demo",
    )
    p_peri2 = Patients(
        doctor_id=doc_peri.id,
        name="Daniela",
        last_name="Castro Demo",
        birth_date=date(1990, 11, 4),
        age="36 años",
        gender="Femenino",
        patient_dni="PERI-3002",
        email="daniela.castro@synthetic.demo",
    )
    db.session.add_all([p_peri1, p_peri2])
    db.session.flush()

    eval_t2 = evaluate_perinatology_study(
        gestational_age_raw="24+6",
        efw_g=765.0,
        atrium_mm=6.4,
        umbilical_pi=1.18,
        ductus_venosus_pi=0.69,
    )
    db.session.add(
        PerinatologyStudy(
            doctor_id=doc_peri.id,
            patient_id=p_peri1.id,
            study_date=today - timedelta(days=1),
            trimester="T2",
            gestational_age_raw="24+6",
            bpd_mm=62.5,
            hc_mm=229.0,
            ac_mm=205.0,
            fl_mm=45.2,
            efw_g=765.0,
            atrium_mm=6.4,
            umbilical_pi=1.18,
            ductus_venosus_pi=0.69,
            ophthalmic_mean_vps=33.0,
            percentiles_json=eval_t2,
            clinical_notes="Ecografía morfológica T2 normal. Percentil interpolado por días gestacionales (24+6).",
        )
    )

    # Waiting Room sample entries
    db.session.add_all(
        [
            WaitingRoomEntry(
                doctor_id=doc_ped.id,
                patient_id=p_preterm.id,
                consultation_type="ped_control",
                triage_notes="Control de prematura 32 sem · Revisión de peso y edad corregida AAP",
            ),
            WaitingRoomEntry(
                doctor_id=doc_opt.id,
                patient_id=p_opt2.id,
                consultation_type="opt_consult",
                triage_notes="Control anual lentes de contacto y tonometría",
            ),
            WaitingRoomEntry(
                doctor_id=doc_peri.id,
                patient_id=p_peri2.id,
                consultation_type="peri_t3",
                triage_notes="Ecografía Doppler 3er trimestre (trae reporte PDF del ecógrafo)",
            ),
        ]
    )

    # Medical report sanitized with nh3
    db.session.add(
        MedicalReport(
            doctor_id=doc_ped.id,
            patient_id=p_toddler.id,
            title="Informe de Control Pediátrico y Curva OMS",
            specialty_code="PED",
            report_html=sanitize_clinical_html(
                "<p>Paciente con desarrollo psicomotor acorde a edad y curva ponderal en <strong>P50 OMS</strong>.</p>"
                "<ul><li>Inmunizaciones al día</li><li>Sin signos de alarma</li></ul>"
            ),
        )
    )

    # Active Patient Portal token for Lucas Campos Demo
    db.session.add(
        PatientToken(
            patient_id=p_toddler.id,
            token_hash=hash_patient_token(DEMO_PORTAL_TOKEN),
            token_hint=f"{DEMO_PORTAL_TOKEN[:4]}********",
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        )
    )
    sandbox_outbox.send(
        MailMessage(
            recipient="familia.campos@synthetic.demo",
            subject="Acceso Demo al Portal del Paciente · Lucas Campos Demo",
            body_text="Usa estas credenciales sintéticas en el Portal del Paciente para probar el acceso cifrado con expiración.",
            action_url="/patient-portal/login",
            token_preview=f"Nombre: Lucas | Código: {DEMO_PORTAL_TOKEN}",
        )
    )

    db.session.commit()
    return {
        "doctors": "3",
        "assistants": "1",
        "patients": "7",
        "portal_token_hint": f"{DEMO_PORTAL_TOKEN[:4]}********",
    }
