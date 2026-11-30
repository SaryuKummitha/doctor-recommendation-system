import random
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
from faker import Faker

from models import Appointment, Doctor, Slot, db
from src.specialties import DISEASE_SPECIALTY
from src.triage import DISEASE_URGENCY

DEMO_PASSWORD = "doctor123"
BASE_DIR = Path(__file__).resolve().parent.parent


def load_disease_cases():
    """Map each disease to the symptom lists of its cases in the cleaned dataset."""
    df = pd.read_csv(BASE_DIR / "data" / "processed" / "cleaned_dataset.csv")
    symptom_cols = [c for c in df.columns if c.startswith("Symptom")]
    cases = {}
    for _, row in df.iterrows():
        symptoms = [s.replace("_", " ").capitalize() for s in row[symptom_cols].dropna()]
        cases.setdefault(row["Disease"], []).append(symptoms)
    return cases


def add_fake_appointment(fake, slot, disease, cases, working_day, now):
    """Give a pre-booked slot a realistic synthetic patient."""
    case = random.choice(cases[disease])
    symptoms = random.sample(case, k=min(len(case), random.randint(3, 5)))
    # Urgent conditions only count as urgent when booked within the first 2 working days
    severity = DISEASE_URGENCY[disease] if working_day < 2 else "Routine"
    db.session.add(Appointment(
        slot=slot,
        patient_name=fake.name(),
        patient_email=f"patient{random.randint(1000, 9999)}@example.com",
        symptoms=", ".join(symptoms),
        severity=severity,
        predicted_condition=disease,
        created_at=now - timedelta(hours=random.randint(1, 72)),
    ))


def seed_database(specialties, days=14, seed=42):
    """Reset the database and fill it with synthetic doctors, slots, and appointments."""
    fake = Faker("en_US")
    Faker.seed(seed)
    random.seed(seed)   # same seed = same data every time, so results are reproducible

    db.drop_all()
    db.create_all()

    cases = load_disease_cases()
    # Diseases each specialty treats, excluding emergencies (those patients don't book)
    bookable = {}
    for disease, specialty in DISEASE_SPECIALTY.items():
        if DISEASE_URGENCY[disease] != "Emergency":
            bookable.setdefault(specialty, []).append(disease)

    now = datetime.now()
    tomorrow = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    email_id = 0

    for specialty in specialties:
        num_doctors = 4 if specialty == "General Physician" else 3
        for _ in range(num_doctors):
            first, last = fake.first_name(), fake.last_name()
            email_id += 1
            doctor = Doctor(
                name=f"Dr. {first} {last}",
                specialty=specialty,
                email=f"{first}.{last}{email_id}@example.com".lower(),
                experience_years=random.randint(2, 30),
                rating=round(random.uniform(3.2, 5.0), 1),
                review_count=random.randint(5, 400),
            )
            doctor.set_password(DEMO_PASSWORD)
            db.session.add(doctor)
            db.session.flush()   # gives the doctor an id so slots can link to it

            working_day = 0
            for d in range(days):
                day = tomorrow + timedelta(days=d)
                if day.weekday() >= 5:      # skip Saturday and Sunday
                    continue
                for hour in range(9, 17):   # hourly slots, 9 AM to 4 PM
                    slot = Slot(doctor_id=doctor.id, start_time=day.replace(hour=hour),
                                is_booked=random.random() < 0.3)   # ~30% already taken
                    db.session.add(slot)
                    if slot.is_booked:
                        disease = random.choice(bookable[specialty])
                        add_fake_appointment(fake, slot, disease, cases, working_day, now)
                working_day += 1

    db.session.commit()