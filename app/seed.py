import random
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
from faker import Faker
from werkzeug.security import generate_password_hash

from models import Appointment, Doctor, Slot, db
from src.specialties import DISEASE_SPECIALTY
from src.triage import DISEASE_URGENCY

DEMO_PASSWORD = "doctor123"
BASE_DIR = Path(__file__).resolve().parent.parent

# Simulated demand patterns, so the analytics dashboard has realistic structure to find
SPECIALTY_DEMAND = {
    "General Physician": 1.4, "Dermatologist": 1.2, "Gastroenterologist": 1.1,
    "Orthopedist": 1.0, "Endocrinologist": 1.0, "Pulmonologist": 0.9,
    "Cardiologist": 0.9, "Neurologist": 0.9, "Infectious Disease Specialist": 0.8,
    "General Surgeon": 0.8, "Urologist": 0.7,
}


def booking_probability(specialty, day, hour, rating, days_ahead):
    """Chance that a slot is already booked, based on simple, realistic assumptions."""
    p = 0.28 * SPECIALTY_DEMAND.get(specialty, 1.0)
    if hour <= 11:
        p *= 1.3                      # mornings fill up first
    elif hour >= 15:
        p *= 0.75                     # late afternoons are quieter
    if day.weekday() == 0:
        p *= 1.25                     # Mondays are busiest
    elif day.weekday() == 4:
        p *= 0.85                     # Fridays are quieter
    p *= 0.75 + 0.5 * (rating - 3.2) / 1.8   # higher-rated doctors get booked more
    if days_ahead < 3:
        p *= 1.3                      # the next few days are fuller than later weeks
    return min(p, 0.9)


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
    demo_hash = generate_password_hash(DEMO_PASSWORD)   # hash once, reuse for every demo doctor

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
            doctor.password_hash = demo_hash
            db.session.add(doctor)
            db.session.flush()   # gives the doctor an id so slots can link to it

            working_day = 0
            for d in range(days):
                day = tomorrow + timedelta(days=d)
                if day.weekday() >= 5:      # skip Saturday and Sunday
                    continue
                for hour in range(9, 17):   # hourly slots, 9 AM to 4 PM
                    booked = random.random() < booking_probability(specialty, day, hour, doctor.rating, d)
                    slot = Slot(doctor_id=doctor.id, start_time=day.replace(hour=hour), is_booked=booked)
                    db.session.add(slot)
                    if booked:
                        add_fake_appointment(fake, slot, disease=random.choice(bookable[specialty]),
                                             cases=cases, working_day=working_day, now=now)
                working_day += 1

    db.session.commit()