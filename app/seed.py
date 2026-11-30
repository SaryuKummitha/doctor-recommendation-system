import random
from datetime import datetime, timedelta

from faker import Faker

from models import Doctor, Slot, db


def seed_database(specialties, days=14, seed=42):
    """Reset the database and fill it with synthetic doctors and weekday slots."""
    fake = Faker("en_US")
    Faker.seed(seed)
    random.seed(seed)   # same seed = same data every time, so results are reproducible

    db.drop_all()
    db.create_all()

    tomorrow = (datetime.now() + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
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
            db.session.add(doctor)
            db.session.flush()   # gives the doctor an id so slots can link to it

            for d in range(days):
                day = tomorrow + timedelta(days=d)
                if day.weekday() >= 5:      # skip Saturday and Sunday
                    continue
                for hour in range(9, 17):   # hourly slots, 9 AM to 4 PM
                    db.session.add(Slot(
                        doctor_id=doctor.id,
                        start_time=day.replace(hour=hour),
                        is_booked=random.random() < 0.3,   # ~30% already taken, like a real clinic
                    ))

    db.session.commit()