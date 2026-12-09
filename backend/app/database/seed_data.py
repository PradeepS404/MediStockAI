from datetime import date, datetime, timedelta, timezone
import random
from typing import Any, Dict, List


def build_seed_data() -> Dict[str, Any]:
    """
    Build a deterministic, internally consistent synthetic healthcare dataset:
    - 3 facilities (A: Government General Hospital, B: District Medical Centre, C: Primary Healthcare Centre)
    - 24 essential medicines (including Medicine X, Medicine Y, Medicine Z with exact initial stock)
    - Batch records covering expired, <=7d, <=15d, <=30d, <=90d, and safe expiry windows
    - 90 days of daily consumption records aligned with ADC and current stock levels
    - Initial stock transfers, purchase orders, suppliers, notifications, profiles, and audit logs
    """
    rng = random.Random(20261209)
    today = date.today()
    now_iso = datetime.now(timezone.utc).isoformat()

    facilities: List[Dict[str, Any]] = [
        {
            "id": "fac-a",
            "code": "FAC-A",
            "name": "Facility A - Government General Hospital",
            "facility_type": "Government Hospital",
            "address": "14 Victoria Hospital Road, Kalasipalyam",
            "city": "Bengaluru",
            "state": "Karnataka",
            "latitude": 12.9716,
            "longitude": 77.5946,
            "contact_phone": "+91-80-2670-1150",
            "contact_email": "pharmacy.faca@medistock.demo",
            "manager_name": "Dr. Priya Nair",
            "status": "active",
            "created_at": now_iso,
            "updated_at": now_iso,
        },
        {
            "id": "fac-b",
            "code": "FAC-B",
            "name": "Facility B - District Medical Centre",
            "facility_type": "District Medical Centre",
            "address": "88 B.H. Road, Ashok Nagar",
            "city": "Tumakuru",
            "state": "Karnataka",
            "latitude": 13.3379,
            "longitude": 77.1173,
            "contact_phone": "+91-816-227-4410",
            "contact_email": "supply.facb@medistock.demo",
            "manager_name": "Rajesh Kulkarni",
            "status": "active",
            "created_at": now_iso,
            "updated_at": now_iso,
        },
        {
            "id": "fac-c",
            "code": "FAC-C",
            "name": "Facility C - Primary Healthcare Centre",
            "facility_type": "Primary Healthcare Centre",
            "address": "22 Irwin Road, Mandi Mohalla",
            "city": "Mysuru",
            "state": "Karnataka",
            "latitude": 12.2958,
            "longitude": 76.6394,
            "contact_phone": "+91-821-244-8890",
            "contact_email": "phc.facc@medistock.demo",
            "manager_name": "Anita Deshmukh",
            "status": "active",
            "created_at": now_iso,
            "updated_at": now_iso,
        },
    ]

    profiles: List[Dict[str, Any]] = [
        {
            "id": "usr-admin",
            "email": "admin@medistock.demo",
            "password": "Admin@123",
            "full_name": "Dr. Arvind Menon",
            "role": "ADMIN",
            "assigned_facility_id": None,
            "status": "active",
            "created_at": now_iso,
            "updated_at": now_iso,
        },
        {
            "id": "usr-fm-a",
            "email": "manager.a@medistock.demo",
            "password": "ManagerA@123",
            "full_name": "Dr. Priya Nair",
            "role": "FACILITY_MANAGER",
            "assigned_facility_id": "fac-a",
            "status": "active",
            "created_at": now_iso,
            "updated_at": now_iso,
        },
        {
            "id": "usr-fm-b",
            "email": "manager.b@medistock.demo",
            "password": "ManagerB@123",
            "full_name": "Rajesh Kulkarni",
            "role": "FACILITY_MANAGER",
            "assigned_facility_id": "fac-b",
            "status": "active",
            "created_at": now_iso,
            "updated_at": now_iso,
        },
        {
            "id": "usr-fm-c",
            "email": "manager.c@medistock.demo",
            "password": "ManagerC@123",
            "full_name": "Anita Deshmukh",
            "role": "FACILITY_MANAGER",
            "assigned_facility_id": "fac-c",
            "status": "active",
            "created_at": now_iso,
            "updated_at": now_iso,
        },
        {
            "id": "usr-po",
            "email": "procurement@medistock.demo",
            "password": "Procure@123",
            "full_name": "Vikram Rao",
            "role": "PROCUREMENT_OFFICER",
            "assigned_facility_id": None,
            "status": "active",
            "created_at": now_iso,
            "updated_at": now_iso,
        },
    ]

    suppliers: List[Dict[str, Any]] = [
        {
            "id": "sup-01",
            "name": "Apex BioPharma Distributors",
            "contact_name": "Suresh Iyer",
            "contact_email": "orders@apexbiopharma.demo",
            "contact_phone": "+91-80-4112-9001",
            "average_lead_time_days": 5,
            "reliability_score": 0.96,
            "status": "active",
        },
        {
            "id": "sup-02",
            "name": "MedLine Essential Generics",
            "contact_name": "Kavita Sharma",
            "contact_email": "supply@medlinegenerics.demo",
            "contact_phone": "+91-22-6789-3320",
            "average_lead_time_days": 6,
            "reliability_score": 0.93,
            "status": "active",
        },
        {
            "id": "sup-03",
            "name": "ColdChain Healthcare Logistics",
            "contact_name": "Deepak Verma",
            "contact_email": "coldchain@cchlogistics.demo",
            "contact_phone": "+91-40-2345-7788",
            "average_lead_time_days": 4,
            "reliability_score": 0.98,
            "status": "active",
        },
    ]

    # 24 medicines across categories
    # Tuple spec:
    # (id, code, name, generic, category, dosage, strength, unit, manufacturer, min_stk, safety_stk, cost, lead_days, desc)
    med_specs = [
        ("med-01", "MED-001", "Medicine X", "Amoxicillin Trihydrate", "Antibiotics", "Capsule", "500mg", "Packs", "Cipla Healthcare", 15, 25, 12.50, 6, "First-line broad-spectrum antibiotic (10-capsule strip). Critical essential medicine."),
        ("med-02", "MED-002", "Medicine Y", "Insulin Glargine", "Endocrine & Diabetes", "Injection Vial", "100 IU/mL", "Vials", "Biocon Biologics", 12, 20, 24.00, 5, "Long-acting basal insulin analog requiring 2-8C cold-chain storage."),
        ("med-03", "MED-003", "Medicine Z", "Paracetamol IV", "Analgesics", "Infusion Bottle", "1000mg/100mL", "Bottles", "Baxter India", 15, 25, 8.75, 4, "Intravenous antipyretic and analgesic for inpatient acute care."),
        ("med-04", "MED-004", "Ceftriaxone 1g", "Ceftriaxone Sodium", "Antibiotics", "Injection Vial", "1g", "Vials", "Sun Pharma", 20, 30, 6.40, 5, "Third-generation cephalosporin for severe bacterial infections."),
        ("med-05", "MED-005", "Metformin 500", "Metformin Hydrochloride", "Endocrine & Diabetes", "Tablet", "500mg", "Packs", "USV Ltd", 30, 50, 3.20, 4, "First-line oral antihyperglycemic medication (30-tablet pack)."),
        ("med-06", "MED-006", "Epinephrine 1mg", "Adrenaline Bitartrate", "Emergency Care", "Ampoule", "1mg/mL", "Ampoules", "Neon Labs", 15, 25, 4.80, 4, "Emergency vasopressor for anaphylaxis and cardiac resuscitation."),
        ("med-07", "MED-007", "Salbutamol Inhaler", "Salbutamol Sulfate", "Respiratory", "MDI Inhaler", "100mcg/dose", "Inhalers", "GSK Pharma", 18, 30, 7.50, 5, "Short-acting beta-2 agonist bronchodilator for acute bronchospasm."),
        ("med-08", "MED-008", "ORS WHO Formula", "Oral Rehydration Salts", "Pediatrics & GI", "Sachet", "20.5g", "Boxes", "FDC Limited", 40, 60, 5.10, 3, "Standard WHO osmolarity oral rehydration powder (20 sachets/box)."),
        ("med-09", "MED-009", "Atorvastatin 20", "Atorvastatin Calcium", "Cardiovascular", "Tablet", "20mg", "Packs", "Dr. Reddy's", 25, 40, 6.00, 5, "HMG-CoA reductase inhibitor for dyslipidemia and CV risk reduction."),
        ("med-10", "MED-010", "Amlodipine 5mg", "Amlodipine Besylate", "Cardiovascular", "Tablet", "5mg", "Packs", "Pfizer India", 30, 45, 4.20, 5, "Calcium channel blocker for essential hypertension management."),
        ("med-11", "MED-011", "Azithromycin 500", "Azithromycin Dihydrate", "Antibiotics", "Tablet", "500mg", "Packs", "Alembic Pharma", 15, 25, 9.30, 5, "Macrolide antibiotic for respiratory and community-acquired infections."),
        ("med-12", "MED-012", "Ondansetron 4mg", "Ondansetron HCl", "Pediatrics & GI", "Injection Ampoule", "2mg/mL", "Ampoules", "Cadila Healthcare", 20, 35, 3.90, 4, "5-HT3 receptor antagonist antiemetic for acute nausea and vomiting."),
        ("med-13", "MED-013", "Omeprazole 20", "Omeprazole", "Pediatrics & GI", "Capsule", "20mg", "Packs", "Zydus Lifesciences", 25, 40, 4.60, 4, "Proton pump inhibitor for peptic ulcer disease and GERD."),
        ("med-14", "MED-014", "Heparin 5000 IU", "Heparin Sodium", "Emergency Care", "Vial", "5000 IU/mL", "Vials", "Biological E", 12, 20, 14.50, 6, "Parenteral anticoagulant for DVT prophylaxis and acute coronary care."),
        ("med-15", "MED-015", "Dopamine 200mg", "Dopamine Hydrochloride", "Emergency Care", "Ampoule", "40mg/mL", "Ampoules", "Samarth Life", 10, 18, 11.20, 6, "Inotropic vasopressor for hemodynamic shock management."),
        ("med-16", "MED-016", "Oxytocin 10 IU", "Oxytocin", "Maternal Health", "Ampoule", "10 IU/mL", "Ampoules", "Novartis India", 15, 25, 5.40, 4, "Uterotonic essential medicine for postpartum hemorrhage prevention."),
        ("med-17", "MED-017", "Mag Sulfate 50%", "Magnesium Sulfate", "Maternal Health", "Ampoule", "500mg/mL", "Ampoules", "Troikaa Pharma", 15, 24, 4.90, 5, "First-line anticonvulsant for eclampsia and severe pre-eclampsia."),
        ("med-18", "MED-018", "Normal Saline 0.9%", "Sodium Chloride", "IV Fluids", "IV Bag", "500mL", "Bags", "Otsuka India", 60, 90, 2.50, 3, "Isotonic crystalloid fluid for volume resuscitation and drug dilution."),
        ("med-19", "MED-019", "Ringer Lactate", "Compound Sodium Lactate", "IV Fluids", "IV Bag", "500mL", "Bags", "Fresenius Kabi", 50, 80, 2.80, 3, "Balanced crystalloid solution for trauma and surgical fluid replacement."),
        ("med-20", "MED-020", "Furosemide 20mg", "Furosemide", "Cardiovascular", "Ampoule", "10mg/mL", "Ampoules", "Sanofi India", 20, 30, 3.60, 5, "Loop diuretic for acute pulmonary edema and heart failure."),
        ("med-21", "MED-021", "Hydrocortisone 100", "Hydrocortisone Sodium Succinate", "Emergency Care", "Vial", "100mg", "Vials", "Abbott India", 15, 25, 7.20, 5, "Parenteral corticosteroid for adrenal crisis and severe inflammation."),
        ("med-22", "MED-022", "Ciprofloxacin 500", "Ciprofloxacin HCl", "Antibiotics", "Tablet", "500mg", "Packs", "Lupin Ltd", 20, 35, 5.80, 5, "Fluoroquinolone antibiotic for complicated urinary and enteric infections."),
        ("med-23", "MED-023", "Budesonide Resp", "Budesonide", "Respiratory", "Respule", "0.5mg/2mL", "Packs", "AstraZeneca India", 15, 24, 13.00, 6, "Inhaled corticosteroid suspension for pediatric and adult asthma control."),
        ("med-24", "MED-024", "Tetanus Toxoid", "Tetanus Vaccine Adsorbed", "Vaccines", "Vial", "0.5mL", "Vials", "Serum Institute", 20, 30, 4.50, 7, "Active immunization against tetanus for wound prophylaxis."),
    ]

    medicines: List[Dict[str, Any]] = []
    for (
        mid, code, name, generic, cat, dosage, strength, unit, mfg,
        min_s, saf_s, cost, lead_d, desc
    ) in med_specs:
        medicines.append({
            "id": mid,
            "medicine_code": code,
            "name": name,
            "generic_name": generic,
            "category": cat,
            "dosage": dosage,
            "strength": strength,
            "unit_of_measurement": unit,
            "manufacturer": mfg,
            "minimum_stock_level": min_s,
            "safety_stock_level": saf_s,
            "unit_cost": cost,
            "default_lead_time_days": lead_d,
            "description": desc,
            "status": "active",
            "created_at": now_iso,
            "updated_at": now_iso,
        })

    # Per (facility_id, medicine_id) plan:
    # (physical_qty, reserved_qty, safety_override, daily_rate, batches: list of (batch_suffix, qty, reserved, exp_offset_days), history_days)
    # Note: Medicine X, Y, Z match exact prompt numbers!
    stock_plan: Dict[tuple, Dict[str, Any]] = {
        # Medicine X: A=5, B=100, C=20
        ("fac-a", "med-01"): {
            "safety": 15, "adc": 1.67, "history_days": 90,
            "batches": [("AX1", 5, 0, 120)],
        },
        ("fac-b", "med-01"): {
            "safety": 80, "adc": 5.0, "history_days": 90,
            # 100 physical, 0 reserved, safety=80, ADC=5.0, transport to A=1d -> 100 - 80 - 5 = 15 eligible!
            "batches": [("BX1", 85, 0, 180), ("BX2", 15, 0, 55)],
        },
        ("fac-c", "med-01"): {
            "safety": 18, "adc": 1.5, "history_days": 90,
            "batches": [("CX1", 20, 0, 95)],
        },

        # Medicine Y: A=80, B=10, C=15
        ("fac-a", "med-02"): {
            "safety": 35, "adc": 3.0, "history_days": 90,
            "batches": [("AY1", 55, 0, 140), ("AY2", 25, 0, 35)],
        },
        ("fac-b", "med-02"): {
            "safety": 20, "adc": 2.5, "history_days": 90,
            "batches": [("BY1", 10, 0, 85)],
        },
        ("fac-c", "med-02"): {
            "safety": 12, "adc": 1.2, "history_days": 90,
            "batches": [("CY1", 15, 0, 110)],
        },

        # Medicine Z: A=20, B=15, C=120
        ("fac-a", "med-03"): {
            "safety": 15, "adc": 1.5, "history_days": 90,
            "batches": [("AZ1", 20, 0, 130)],
        },
        ("fac-b", "med-03"): {
            "safety": 25, "adc": 3.0, "history_days": 90,
            "batches": [("BZ1", 15, 0, 100)],
        },
        ("fac-c", "med-03"): {
            "safety": 50, "adc": 4.0, "history_days": 90,
            "batches": [("CZ1", 80, 0, 160), ("CZ2", 40, 0, 48)],
        },

        # Med-04 Ceftriaxone: Fac A critical (6 units, ADC 3.0 -> 2 days), Fac B surplus, Fac C batch expiring soon!
        ("fac-a", "med-04"): {"safety": 25, "adc": 3.0, "history_days": 90, "batches": [("A04", 6, 0, 90)]},
        ("fac-b", "med-04"): {"safety": 30, "adc": 2.5, "history_days": 90, "batches": [("B04-1", 70, 0, 150), ("B04-2", 20, 0, 22)]},
        ("fac-c", "med-04"): {"safety": 15, "adc": 1.0, "history_days": 90, "batches": [("C04-EXP", 12, 0, 6), ("C04-2", 28, 0, 120)]},

        # Med-05 Metformin: Healthy across network, Fac B has one batch expiring in 25 days with excess
        ("fac-a", "med-05"): {"safety": 50, "adc": 4.0, "history_days": 90, "batches": [("A05", 140, 0, 210)]},
        ("fac-b", "med-05"): {"safety": 40, "adc": 2.0, "history_days": 90, "batches": [("B05-1", 45, 0, 14), ("B05-2", 65, 0, 190)]},
        ("fac-c", "med-05"): {"safety": 35, "adc": 2.2, "history_days": 90, "batches": [("C05", 90, 0, 175)]},

        # Med-06 Epinephrine: Fac C critical (2 units, ADC 1.0 -> 2 days), Fac A healthy, Fac B expired batch quarantined!
        ("fac-a", "med-06"): {"safety": 20, "adc": 1.2, "history_days": 90, "batches": [("A06", 54, 0, 165)]},
        ("fac-b", "med-06"): {"safety": 20, "adc": 1.5, "history_days": 90, "batches": [("B06-DEAD", 8, 0, -4), ("B06-OK", 32, 0, 140)]},
        ("fac-c", "med-06"): {"safety": 15, "adc": 1.0, "history_days": 90, "batches": [("C06", 2, 0, 80)]},

        # Med-07 Salbutamol: Fac B low, Fac A has reserved stock for pending transfer
        ("fac-a", "med-07"): {"safety": 25, "adc": 2.0, "history_days": 90, "batches": [("A07", 85, 10, 145)]},
        ("fac-b", "med-07"): {"safety": 25, "adc": 2.5, "history_days": 90, "batches": [("B07", 14, 0, 110)]},
        ("fac-c", "med-07"): {"safety": 20, "adc": 1.5, "history_days": 90, "batches": [("C07", 50, 0, 130)]},

        # Med-08 ORS: Healthy & expiring within 7 days at Fac A
        ("fac-a", "med-08"): {"safety": 50, "adc": 4.5, "history_days": 90, "batches": [("A08-S", 40, 0, 5), ("A08-L", 120, 0, 180)]},
        ("fac-b", "med-08"): {"safety": 50, "adc": 3.5, "history_days": 90, "batches": [("B08", 110, 0, 160)]},
        ("fac-c", "med-08"): {"safety": 40, "adc": 4.0, "history_days": 90, "batches": [("C08", 95, 0, 150)]},

        # Med-09 Atorvastatin: Fac B out of stock (0) -> CRITICAL!
        ("fac-a", "med-09"): {"safety": 35, "adc": 3.0, "history_days": 90, "batches": [("A09", 95, 0, 200)]},
        ("fac-b", "med-09"): {"safety": 30, "adc": 2.0, "history_days": 90, "batches": [("B09", 0, 0, 90)]},
        ("fac-c", "med-09"): {"safety": 25, "adc": 1.8, "history_days": 90, "batches": [("C09", 60, 0, 170)]},

        # Med-10..Med-24 varied profiles including zero-consumption & short-history edge cases
        ("fac-a", "med-10"): {"safety": 40, "adc": 3.2, "history_days": 90, "batches": [("A10", 105, 0, 220)]},
        ("fac-b", "med-10"): {"safety": 35, "adc": 2.5, "history_days": 90, "batches": [("B10", 52, 0, 140)]},
        ("fac-c", "med-10"): {"safety": 30, "adc": 2.0, "history_days": 90, "batches": [("C10", 18, 0, 95)]},

        ("fac-a", "med-11"): {"safety": 25, "adc": 2.2, "history_days": 90, "batches": [("A11", 48, 0, 130)]},
        ("fac-b", "med-11"): {"safety": 20, "adc": 1.8, "history_days": 90, "batches": [("B11", 65, 0, 175)]},
        ("fac-c", "med-11"): {"safety": 20, "adc": 2.0, "history_days": 90, "batches": [("C11", 10, 0, 26)]},

        ("fac-a", "med-12"): {"safety": 30, "adc": 2.8, "history_days": 90, "batches": [("A12", 72, 0, 160)]},
        ("fac-b", "med-12"): {"safety": 25, "adc": 2.0, "history_days": 90, "batches": [("B12", 44, 0, 82)]},
        ("fac-c", "med-12"): {"safety": 20, "adc": 1.4, "history_days": 90, "batches": [("C12", 40, 0, 115)]},

        ("fac-a", "med-13"): {"safety": 35, "adc": 3.5, "history_days": 90, "batches": [("A13", 110, 0, 190)]},
        ("fac-b", "med-13"): {"safety": 30, "adc": 2.5, "history_days": 90, "batches": [("B13", 75, 0, 150)]},
        ("fac-c", "med-13"): {"safety": 25, "adc": 1.5, "history_days": 90, "batches": [("C13", 48, 0, 140)]},

        ("fac-a", "med-14"): {"safety": 20, "adc": 1.8, "history_days": 90, "batches": [("A14", 42, 0, 120)]},
        ("fac-b", "med-14"): {"safety": 18, "adc": 1.4, "history_days": 90, "batches": [("B14", 12, 0, 75)]},
        ("fac-c", "med-14"): {"safety": 12, "adc": 0.0, "history_days": 90, "batches": [("C14", 24, 0, 160)]},  # Zero consumption edge case

        ("fac-a", "med-15"): {"safety": 18, "adc": 1.2, "history_days": 90, "batches": [("A15", 36, 0, 135)]},
        ("fac-b", "med-15"): {"safety": 15, "adc": 1.0, "history_days": 90, "batches": [("B15", 28, 0, 105)]},
        ("fac-c", "med-15"): {"safety": 12, "adc": 0.8, "history_days": 4, "batches": [("C15", 20, 0, 115)]},   # Insufficient history (<7d)

        ("fac-a", "med-16"): {"safety": 22, "adc": 2.0, "history_days": 90, "batches": [("A16", 62, 0, 88)]},
        ("fac-b", "med-16"): {"safety": 20, "adc": 1.6, "history_days": 90, "batches": [("B16", 38, 0, 130)]},
        ("fac-c", "med-16"): {"safety": 18, "adc": 1.5, "history_days": 90, "batches": [("C16", 9, 0, 60)]},

        ("fac-a", "med-17"): {"safety": 20, "adc": 1.5, "history_days": 90, "batches": [("A17", 50, 0, 155)]},
        ("fac-b", "med-17"): {"safety": 18, "adc": 1.3, "history_days": 90, "batches": [("B17", 40, 0, 145)]},
        ("fac-c", "med-17"): {"safety": 15, "adc": 1.0, "history_days": 90, "batches": [("C17", 28, 0, 28)]},

        ("fac-a", "med-18"): {"safety": 80, "adc": 8.0, "history_days": 90, "batches": [("A18", 220, 0, 240)]},
        ("fac-b", "med-18"): {"safety": 70, "adc": 6.5, "history_days": 90, "batches": [("B18", 160, 0, 200)]},
        ("fac-c", "med-18"): {"safety": 50, "adc": 4.0, "history_days": 90, "batches": [("C18", 105, 0, 180)]},

        ("fac-a", "med-19"): {"safety": 75, "adc": 7.0, "history_days": 90, "batches": [("A19", 180, 0, 210)]},
        ("fac-b", "med-19"): {"safety": 60, "adc": 5.5, "history_days": 90, "batches": [("B19", 145, 0, 195)]},
        ("fac-c", "med-19"): {"safety": 45, "adc": 3.5, "history_days": 90, "batches": [("C19", 22, 0, 90)]},

        ("fac-a", "med-20"): {"safety": 25, "adc": 2.2, "history_days": 90, "batches": [("A20", 64, 0, 165)]},
        ("fac-b", "med-20"): {"safety": 22, "adc": 1.8, "history_days": 90, "batches": [("B20", 45, 0, 140)]},
        ("fac-c", "med-20"): {"safety": 18, "adc": 1.2, "history_days": 90, "batches": [("C20-EXP", 6, 0, -2), ("C20-2", 30, 0, 125)]},

        ("fac-a", "med-21"): {"safety": 22, "adc": 2.0, "history_days": 90, "batches": [("A21", 56, 0, 175)]},
        ("fac-b", "med-21"): {"safety": 20, "adc": 1.6, "history_days": 90, "batches": [("B21", 42, 0, 150)]},
        ("fac-c", "med-21"): {"safety": 15, "adc": 1.2, "history_days": 90, "batches": [("C21", 26, 0, 120)]},

        ("fac-a", "med-22"): {"safety": 30, "adc": 2.5, "history_days": 90, "batches": [("A22", 78, 0, 185)]},
        ("fac-b", "med-22"): {"safety": 25, "adc": 2.0, "history_days": 90, "batches": [("B22", 60, 0, 160)]},
        ("fac-c", "med-22"): {"safety": 20, "adc": 1.8, "history_days": 90, "batches": [("C22", 12, 0, 72)]},

        ("fac-a", "med-23"): {"safety": 20, "adc": 1.8, "history_days": 90, "batches": [("A23", 48, 0, 110)]},
        ("fac-b", "med-23"): {"safety": 18, "adc": 1.5, "history_days": 90, "batches": [("B23", 40, 0, 12)]},
        ("fac-c", "med-23"): {"safety": 15, "adc": 1.0, "history_days": 90, "batches": [("C23", 32, 0, 130)]},

        ("fac-a", "med-24"): {"safety": 25, "adc": 2.0, "history_days": 90, "batches": [("A24", 68, 0, 200)]},
        ("fac-b", "med-24"): {"safety": 22, "adc": 1.8, "history_days": 90, "batches": [("B24", 54, 0, 170)]},
        ("fac-c", "med-24"): {"safety": 20, "adc": 1.5, "history_days": 90, "batches": [("C24", 42, 0, 70)]},
    }

    inventory: List[Dict[str, Any]] = []
    batches: List[Dict[str, Any]] = []
    consumption_records: List[Dict[str, Any]] = []
    transactions: List[Dict[str, Any]] = []

    inv_idx = 1
    batch_idx = 1
    cons_idx = 1
    tx_idx = 1

    for fac in facilities:
        fid = fac["id"]
        for med in medicines:
            mid = med["id"]
            spec = stock_plan[(fid, mid)]
            batch_defs = spec["batches"]
            physical_qty = sum(b[1] for b in batch_defs)
            reserved_qty = sum(b[2] for b in batch_defs)
            inv_id = f"inv-{inv_idx:03d}"
            inv_idx += 1

            inventory.append({
                "id": inv_id,
                "facility_id": fid,
                "medicine_id": mid,
                "physical_quantity": physical_qty,
                "reserved_quantity": reserved_qty,
                "safety_stock_override": spec["safety"],
                "last_updated_at": now_iso,
                "created_at": now_iso,
                "updated_at": now_iso,
            })

            first_batch_id = None
            for b_code, b_qty, b_res, exp_days in batch_defs:
                b_id = f"bat-{batch_idx:03d}"
                batch_idx += 1
                if first_batch_id is None:
                    first_batch_id = b_id
                exp_date = today + timedelta(days=exp_days)
                batches.append({
                    "id": b_id,
                    "inventory_id": inv_id,
                    "facility_id": fid,
                    "medicine_id": mid,
                    "batch_number": f"B-{med['medicine_code'][-3:]}-{b_code}",
                    "quantity": b_qty,
                    "reserved_quantity": b_res,
                    "expiry_date": exp_date.isoformat(),
                    "received_date": (today - timedelta(days=30)).isoformat(),
                    "quarantined": exp_days < 0,
                    "created_at": now_iso,
                    "updated_at": now_iso,
                })

            # Initial stock ledger baseline entry
            transactions.append({
                "id": f"tx-{tx_idx:04d}",
                "facility_id": fid,
                "medicine_id": mid,
                "batch_id": first_batch_id,
                "transaction_type": "STOCK_IN",
                "quantity_delta": physical_qty,
                "quantity_before": 0,
                "quantity_after": physical_qty,
                "reference_type": "SEED_OPENING",
                "reference_id": None,
                "reason": "Opening baseline inventory snapshot (simulated)",
                "performed_by": "usr-admin",
                "performed_by_name": "Dr. Arvind Menon",
                "created_at": (datetime.now(timezone.utc) - timedelta(days=30)).isoformat(),
            })
            tx_idx += 1

            # Historical consumption records
            adc = spec["adc"]
            h_days = spec["history_days"]
            if adc > 0:
                # Generate exact/near-exact daily quantities over h_days so last 30d mean matches ADC cleanly
                for d_back in range(h_days, 0, -1):
                    c_date = today - timedelta(days=d_back)
                    # Deterministic fractional accumulator + slight realistic weekday variation
                    if mid == "med-01" and fid == "fac-a":
                        # 50 units over last 30 days -> ADC = 1.67
                        qty = 2 if (d_back % 3 != 0) else 1
                    elif mid == "med-01" and fid == "fac-b":
                        qty = 5
                    else:
                        base = int(adc)
                        frac = adc - base
                        jitter = 1 if rng.random() < frac else 0
                        qty = max(0, base + jitter)
                        if qty == 0 and d_back <= 5 and adc >= 0.5:
                            qty = 1
                    if qty > 0:
                        consumption_records.append({
                            "id": f"cons-{cons_idx:05d}",
                            "facility_id": fid,
                            "medicine_id": mid,
                            "batch_id": first_batch_id,
                            "quantity": qty,
                            "consumed_date": c_date.isoformat(),
                            "notes": "Clinical ward dispensation",
                            "recorded_by": "usr-admin",
                            "created_at": now_iso,
                        })
                        cons_idx += 1

    # Seed Stock Transfers (including 1 Pending Approval reserving 10 units of Med-07 at Fac A, plus 2 Completed historical transfers)
    stock_transfers: List[Dict[str, Any]] = [
        {
            "id": "trf-001",
            "transfer_code": "TRF-2026-001",
            "source_facility_id": "fac-a",
            "destination_facility_id": "fac-b",
            "medicine_id": "med-07",
            "batch_id": "bat-019",
            "batch_number": "B-007-A07",
            "expiry_date": (today + timedelta(days=145)).isoformat(),
            "quantity": 10,
            "status": "Pending Approval",
            "transport_time_days": 1.0,
            "recommendation_reason": "Facility B Salbutamol Inhaler below safety stock (14 units, 5.6 days). Facility A holds surplus above safety stock.",
            "requested_by": "usr-fm-b",
            "approved_by": None,
            "approved_at": None,
            "completed_by": None,
            "completed_at": None,
            "rejection_reason": None,
            "status_history": [
                {"status": "Draft", "at": (datetime.now(timezone.utc) - timedelta(hours=6)).isoformat(), "by": "Rajesh Kulkarni", "note": "Draft created from redistribution suggestion"},
                {"status": "Pending Approval", "at": (datetime.now(timezone.utc) - timedelta(hours=5)).isoformat(), "by": "Rajesh Kulkarni", "note": "Submitted for Admin authorization (10 units reserved at Facility A)"},
            ],
            "created_at": (datetime.now(timezone.utc) - timedelta(hours=6)).isoformat(),
            "updated_at": (datetime.now(timezone.utc) - timedelta(hours=5)).isoformat(),
        },
        {
            "id": "trf-002",
            "transfer_code": "TRF-2026-002",
            "source_facility_id": "fac-c",
            "destination_facility_id": "fac-b",
            "medicine_id": "med-18",
            "batch_number": "B-018-C18",
            "batch_id": "bat-056",
            "expiry_date": (today + timedelta(days=180)).isoformat(),
            "quantity": 25,
            "status": "Completed",
            "transport_time_days": 1.5,
            "recommendation_reason": "Pre-monsoon surge buffer transfer of Normal Saline 0.9%.",
            "requested_by": "usr-fm-b",
            "approved_by": "usr-admin",
            "approved_at": (datetime.now(timezone.utc) - timedelta(days=8)).isoformat(),
            "completed_by": "usr-admin",
            "completed_at": (datetime.now(timezone.utc) - timedelta(days=6)).isoformat(),
            "rejection_reason": None,
            "status_history": [
                {"status": "Pending Approval", "at": (datetime.now(timezone.utc) - timedelta(days=9)).isoformat(), "by": "Rajesh Kulkarni", "note": "Submitted"},
                {"status": "Approved", "at": (datetime.now(timezone.utc) - timedelta(days=8)).isoformat(), "by": "Dr. Arvind Menon", "note": "Approved"},
                {"status": "Completed", "at": (datetime.now(timezone.utc) - timedelta(days=6)).isoformat(), "by": "Dr. Arvind Menon", "note": "Received and verified at Facility B"},
            ],
            "created_at": (datetime.now(timezone.utc) - timedelta(days=9)).isoformat(),
            "updated_at": (datetime.now(timezone.utc) - timedelta(days=6)).isoformat(),
        },
        {
            "id": "trf-003",
            "transfer_code": "TRF-2026-003",
            "source_facility_id": "fac-a",
            "destination_facility_id": "fac-c",
            "medicine_id": "med-13",
            "batch_id": "bat-038",
            "batch_number": "B-013-A13",
            "expiry_date": (today + timedelta(days=190)).isoformat(),
            "quantity": 15,
            "status": "Approved",
            "transport_time_days": 1.5,
            "recommendation_reason": "Scheduled quarterly stock balancing of Omeprazole 20mg.",
            "requested_by": "usr-fm-c",
            "approved_by": "usr-admin",
            "approved_at": (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(),
            "completed_by": None,
            "completed_at": None,
            "rejection_reason": None,
            "status_history": [
                {"status": "Pending Approval", "at": (datetime.now(timezone.utc) - timedelta(days=2)).isoformat(), "by": "Anita Deshmukh", "note": "Requested"},
                {"status": "Approved", "at": (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(), "by": "Dr. Arvind Menon", "note": "Approved for dispatch"},
            ],
            "created_at": (datetime.now(timezone.utc) - timedelta(days=2)).isoformat(),
            "updated_at": (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(),
        },
        {
            "id": "trf-004",
            "transfer_code": "TRF-2026-004",
            "source_facility_id": "fac-b",
            "destination_facility_id": "fac-c",
            "medicine_id": "med-05",
            "batch_id": "bat-014",
            "batch_number": "B-005-B05-2",
            "expiry_date": (today + timedelta(days=190)).isoformat(),
            "quantity": 12,
            "status": "Rejected",
            "transport_time_days": 1.5,
            "recommendation_reason": "Requested Metformin top-up; Facility C inventory later verified healthy.",
            "requested_by": "usr-fm-c",
            "approved_by": "usr-admin",
            "approved_at": None,
            "completed_by": None,
            "completed_at": None,
            "rejection_reason": "Facility C already holds 90 units (40+ days of stock); transfer unnecessary.",
            "status_history": [
                {"status": "Pending Approval", "at": (datetime.now(timezone.utc) - timedelta(days=5)).isoformat(), "by": "Anita Deshmukh", "note": "Requested"},
                {"status": "Rejected", "at": (datetime.now(timezone.utc) - timedelta(days=4)).isoformat(), "by": "Dr. Arvind Menon", "note": "Rejected: Facility C stock healthy"},
            ],
            "created_at": (datetime.now(timezone.utc) - timedelta(days=5)).isoformat(),
            "updated_at": (datetime.now(timezone.utc) - timedelta(days=4)).isoformat(),
        },
    ]

    # Seed Purchase Orders
    purchase_orders: List[Dict[str, Any]] = [
        {
            "id": "po-001",
            "po_number": "PO-2026-101",
            "facility_id": "fac-b",
            "supplier_id": "sup-01",
            "medicine_id": "med-09",
            "recommended_quantity": 75,
            "ordered_quantity": 75,
            "received_quantity": 0,
            "unit_cost": 6.00,
            "total_estimated_cost": 450.00,
            "status": "Ordered",
            "suggested_reorder_date": (today - timedelta(days=2)).isoformat(),
            "expected_delivery_date": (today + timedelta(days=3)).isoformat(),
            "reason": "Facility B out of stock on Atorvastatin 20; supplier order dispatched.",
            "created_by": "usr-po",
            "approved_by": "usr-admin",
            "approved_at": (datetime.now(timezone.utc) - timedelta(days=2)).isoformat(),
            "received_at": None,
            "created_at": (datetime.now(timezone.utc) - timedelta(days=2)).isoformat(),
            "updated_at": (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(),
        },
        {
            "id": "po-002",
            "po_number": "PO-2026-102",
            "facility_id": "fac-a",
            "medicine_id": "med-04",
            "supplier_id": "sup-02",
            "recommended_quantity": 80,
            "ordered_quantity": 80,
            "received_quantity": 0,
            "unit_cost": 6.40,
            "total_estimated_cost": 512.00,
            "status": "Pending Approval",
            "suggested_reorder_date": today.isoformat(),
            "expected_delivery_date": (today + timedelta(days=5)).isoformat(),
            "reason": "Ceftriaxone 1g critically low at Facility A (6 units, ~2 days left). Combined with redistribution recommended.",
            "created_by": "usr-po",
            "approved_by": None,
            "approved_at": None,
            "received_at": None,
            "created_at": (datetime.now(timezone.utc) - timedelta(hours=8)).isoformat(),
            "updated_at": (datetime.now(timezone.utc) - timedelta(hours=8)).isoformat(),
        },
        {
            "id": "po-003",
            "po_number": "PO-2026-103",
            "facility_id": "fac-c",
            "medicine_id": "med-19",
            "supplier_id": "sup-01",
            "recommended_quantity": 95,
            "ordered_quantity": 95,
            "received_quantity": 0,
            "unit_cost": 2.80,
            "total_estimated_cost": 266.00,
            "status": "Pending Approval",
            "suggested_reorder_date": today.isoformat(),
            "expected_delivery_date": (today + timedelta(days=4)).isoformat(),
            "reason": "Ringer Lactate below reorder point at Facility C (22 units vs 55.5 reorder point).",
            "created_by": "usr-po",
            "approved_by": None,
            "approved_at": None,
            "received_at": None,
            "created_at": (datetime.now(timezone.utc) - timedelta(hours=4)).isoformat(),
            "updated_at": (datetime.now(timezone.utc) - timedelta(hours=4)).isoformat(),
        },
        {
            "id": "po-004",
            "po_number": "PO-2026-104",
            "facility_id": "fac-a",
            "medicine_id": "med-18",
            "supplier_id": "sup-01",
            "recommended_quantity": 120,
            "ordered_quantity": 120,
            "received_quantity": 120,
            "unit_cost": 2.50,
            "total_estimated_cost": 300.00,
            "status": "Received",
            "suggested_reorder_date": (today - timedelta(days=12)).isoformat(),
            "expected_delivery_date": (today - timedelta(days=7)).isoformat(),
            "reason": "Scheduled restock of Normal Saline 0.9% for surgical wards.",
            "created_by": "usr-po",
            "approved_by": "usr-admin",
            "approved_at": (datetime.now(timezone.utc) - timedelta(days=11)).isoformat(),
            "received_at": (datetime.now(timezone.utc) - timedelta(days=7)).isoformat(),
            "created_at": (datetime.now(timezone.utc) - timedelta(days=12)).isoformat(),
            "updated_at": (datetime.now(timezone.utc) - timedelta(days=7)).isoformat(),
        },
    ]

    notifications: List[Dict[str, Any]] = [
        {
            "id": "notif-001",
            "facility_id": "fac-a",
            "severity": "CRITICAL",
            "category": "STOCKOUT",
            "title": "Critical Stockout Risk: Medicine X at Facility A",
            "message": "Facility A holds only 5 Packs of Medicine X (~3.0 days remaining at 1.67/day). Facility B has 15 eligible transferable units.",
            "related_route": "/redistribution",
            "related_entity_id": "med-01",
            "is_read": False,
            "created_at": (datetime.now(timezone.utc) - timedelta(minutes=25)).isoformat(),
        },
        {
            "id": "notif-002",
            "facility_id": "fac-b",
            "severity": "CRITICAL",
            "category": "STOCKOUT",
            "title": "Out of Stock: Atorvastatin 20 at Facility B",
            "message": "Facility B has 0 available Packs of Atorvastatin 20. Purchase Order PO-2026-101 (75 Packs) is in transit.",
            "related_route": "/procurement",
            "related_entity_id": "po-001",
            "is_read": False,
            "created_at": (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat(),
        },
        {
            "id": "notif-003",
            "facility_id": "fac-c",
            "severity": "HIGH",
            "category": "EXPIRY",
            "title": "Expiring Within 7 Days: Ceftriaxone 1g (Batch B-004-C04-EXP)",
            "message": "12 Vials at Facility C expire in 6 days. Estimated local consumption before expiry is ~6 Vials; 6 Vials at expiry risk.",
            "related_route": "/expiry",
            "related_entity_id": "med-04",
            "is_read": False,
            "created_at": (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat(),
        },
        {
            "id": "notif-004",
            "facility_id": "fac-b",
            "severity": "HIGH",
            "category": "EXPIRY",
            "title": "Expired Stock Flagged for Quarantine: Epinephrine 1mg",
            "message": "Batch B-006-B06-DEAD (8 Ampoules) at Facility B is expired and quarantined. Disposal protocol required.",
            "related_route": "/expiry",
            "related_entity_id": "med-06",
            "is_read": False,
            "created_at": (datetime.now(timezone.utc) - timedelta(hours=5)).isoformat(),
        },
        {
            "id": "notif-005",
            "facility_id": "fac-a",
            "severity": "MEDIUM",
            "category": "REDISTRIBUTION",
            "title": "Transfer Request Pending Approval: TRF-2026-001",
            "message": "Facility B requested 10 Inhalers of Salbutamol Inhaler from Facility A. Awaiting Admin approval.",
            "related_route": "/redistribution",
            "related_entity_id": "trf-001",
            "is_read": False,
            "created_at": (datetime.now(timezone.utc) - timedelta(hours=5)).isoformat(),
        },
        {
            "id": "notif-006",
            "facility_id": "fac-a",
            "severity": "MEDIUM",
            "category": "PROCUREMENT",
            "title": "Purchase Approval Needed: PO-2026-102 (Ceftriaxone 1g)",
            "message": "80 Vials recommended for Facility A ($512.00) awaiting authorization.",
            "related_route": "/procurement",
            "related_entity_id": "po-002",
            "is_read": True,
            "created_at": (datetime.now(timezone.utc) - timedelta(hours=8)).isoformat(),
        },
    ]

    audit_logs: List[Dict[str, Any]] = [
        {
            "id": "aud-001",
            "actor_profile_id": "usr-admin",
            "actor_email": "admin@medistock.demo",
            "actor_role": "ADMIN",
            "action": "SEED_INITIALIZATION",
            "entity_type": "SYSTEM",
            "entity_id": "demo-dataset",
            "details": {"facilities": 3, "medicines": 24, "history_days": 90, "simulated": True},
            "created_at": now_iso,
        },
        {
            "id": "aud-002",
            "actor_profile_id": "usr-admin",
            "actor_email": "admin@medistock.demo",
            "actor_role": "ADMIN",
            "action": "TRANSFER_COMPLETED",
            "entity_type": "STOCK_TRANSFER",
            "entity_id": "trf-002",
            "details": {"transfer_code": "TRF-2026-002", "medicine": "Normal Saline 0.9%", "quantity": 25},
            "created_at": (datetime.now(timezone.utc) - timedelta(days=6)).isoformat(),
        },
    ]

    settings_data: Dict[str, Any] = {
        "organization_name": "MediStock AI Healthcare Network",
        "default_facility_id": "all",
        "risk_critical_days": 3,
        "risk_high_days": 7,
        "risk_medium_days": 14,
        "safety_stock_multiplier": 1.0,
        "email_notifications_enabled": False,
        "critical_alerts_enabled": True,
        "expiry_alert_days": 30,
        "data_mode": "mock",
    }

    return {
        "facilities": facilities,
        "profiles": profiles,
        "suppliers": suppliers,
        "medicines": medicines,
        "inventory": inventory,
        "batches": batches,
        "transactions": transactions,
        "consumption_records": consumption_records,
        "stock_transfers": stock_transfers,
        "purchase_orders": purchase_orders,
        "notifications": notifications,
        "audit_logs": audit_logs,
        "settings": settings_data,
        "meta": {
            "seed_date": today.isoformat(),
            "simulated": True,
            "version": "1.0.0",
        },
    }

