import os
import sys
from datetime import datetime, timedelta
from functools import wraps
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from dotenv import load_dotenv
from flask import Flask, abort, redirect, render_template, request, session, url_for
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from werkzeug.middleware.proxy_fix import ProxyFix

# Project folder (one level above /app), so files load no matter where you run from
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")   # read settings from .env, if it exists
sys.path.append(str(BASE_DIR))
from src.triage import triage  # noqa: E402
from src.specialties import ALL_SPECIALTIES, SPECIALTY_ICONS, get_specialty  # noqa: E402
from src.recommender import rank_doctors  # noqa: E402
from models import db, Doctor, Slot, Appointment  # noqa: E402
from seed import seed_database, DEMO_PASSWORD  # noqa: E402
from notifications import notify_booking  # noqa: E402
from admin import admin_bp  # noqa: E402

app = Flask(__name__)

# Production: Render handles HTTPS in front of the app, so trust its forwarded headers
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

# Signs the session cookie. Use a real secret (environment variable) before deploying anywhere.
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-only-change-me")

# Production: only send the session cookie over HTTPS (Render sets the RENDER variable)
if os.environ.get("RENDER"):
    app.config["SESSION_COOKIE_SECURE"] = True

# Demo mode shows doctor logins for presentations. Never turn this on for a real site.
DEMO_MODE = os.environ.get("DEMO_MODE", "0") == "1"

# Database: a single SQLite file in the /instance folder
(BASE_DIR / "instance").mkdir(exist_ok=True)
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{(BASE_DIR / 'instance' / 'careroute.db').as_posix()}"
db.init_app(app)
app.register_blueprint(admin_bp)


@app.context_processor
def inject_demo_mode():
    """Make demo_mode available in every template."""
    return {"demo_mode": DEMO_MODE}


@app.cli.command("seed-db")
def seed_db_command():
    """Reset the database with synthetic doctors, slots, and appointments."""
    seed_database(ALL_SPECIALTIES)
    print(f"Created {Doctor.query.count()} doctors, {Slot.query.count()} slots, "
          f"and {Appointment.query.count()} appointments.")
    for specialty in ALL_SPECIALTIES:
        print(f"  {specialty}: {Doctor.query.filter_by(specialty=specialty).count()} doctors")
    demo = Doctor.query.filter_by(specialty="General Physician").first()
    print(f"\nDemo login: {demo.email} / {DEMO_PASSWORD}  ({demo.name})")


@app.cli.command("list-doctors")
def list_doctors_command():
    """Print every doctor's login email, grouped by specialty."""
    for specialty in ALL_SPECIALTIES:
        print(f"\n{specialty}")
        for doc in Doctor.query.filter_by(specialty=specialty).order_by(Doctor.name):
            print(f"  {doc.name:<28} {doc.email}")
    print(f"\nPassword for every demo doctor: {DEMO_PASSWORD}")


# Load the model and reference data once, when the app starts
model = joblib.load(BASE_DIR / "models" / "disease_model.pkl")
symptom_list = joblib.load(BASE_DIR / "models" / "symptom_list.pkl")
descriptions = (pd.read_csv(BASE_DIR / "data" / "processed" / "disease_description.csv")
                  .set_index("Disease")["Description"].to_dict())
precautions_df = (pd.read_csv(BASE_DIR / "data" / "processed" / "disease_precaution.csv")
                    .set_index("Disease"))

MIN_SYMPTOMS = 3
LOW_CONFIDENCE = 40.0
WINDOW_WORKING_DAYS = {"Urgent": 2, "Routine": 10}   # 10 working days = 2 weeks


def pretty(name):
    """Turn 'skin_rash' into 'Skin rash' for display."""
    return name.replace("_", " ").capitalize()


SYMPTOM_OPTIONS = sorted([(s, pretty(s)) for s in symptom_list], key=lambda x: x[1])


def predict_top3(symptoms):
    row = pd.DataFrame([np.zeros(len(symptom_list))], columns=symptom_list)
    for s in symptoms:
        if s in row.columns:
            row[s] = 1
    probs = model.predict_proba(row)[0]
    top = np.argsort(probs)[::-1][:3]
    return [(model.classes_[i], float(round(probs[i] * 100, 1))) for i in top]


def get_precautions(disease):
    if disease not in precautions_df.index:
        return []
    row = precautions_df.loc[disease]
    return [str(p).strip().capitalize() for p in row.values if pd.notna(p) and str(p).strip()]


def booking_window_end(level):
    """End of the booking window, counted in working days starting tomorrow."""
    day = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    remaining = WINDOW_WORKING_DAYS[level]
    while remaining > 0:
        day += timedelta(days=1)
        if day.weekday() < 5:
            remaining -= 1
    return day + timedelta(days=1)   # include the whole last day


def free_slots(doctor_id, window_end):
    """A doctor's open future slots before window_end, earliest first."""
    return (Slot.query
            .filter(Slot.doctor_id == doctor_id,
                    Slot.is_booked.is_(False),
                    Slot.start_time > datetime.now(),
                    Slot.start_time < window_end)
            .order_by(Slot.start_time)
            .all())


def recommend_doctors(specialty, level, top_n=3, slots_per_doctor=6):
    window_end = booking_window_end(level)
    overall_mean = db.session.query(func.avg(Doctor.rating)).scalar() or 4.0

    candidates = []
    for doc in Doctor.query.filter_by(specialty=specialty).all():
        free = free_slots(doc.id, window_end)
        candidates.append({
            "doctor": doc,
            "rating": doc.rating,
            "review_count": doc.review_count,
            "experience_years": doc.experience_years,
            "free_slots": len(free),
            "slots": free[:slots_per_doctor],
        })

    ranked = [c for c in rank_doctors(candidates, overall_mean) if c["free_slots"] > 0]
    return ranked[:top_n]


def initials(name):
    """'Dr. Lindsay Blair' -> 'LB'."""
    parts = [p for p in name.replace("Dr.", "").split() if p]
    return "".join(p[0] for p in parts[:2]).upper()


@app.template_filter("when")
def when_filter(dt):
    """Friendly slot time: 'Today, 9:00 AM', 'Tomorrow, 2:00 PM', 'Thu Dec 03, 10:00 AM'."""
    today = datetime.now().date()
    time_part = dt.strftime("%I:%M %p").lstrip("0")
    if dt.date() == today:
        return f"Today, {time_part}"
    if dt.date() == today + timedelta(days=1):
        return f"Tomorrow, {time_part}"
    return dt.strftime("%a %b %d, ") + time_part


def doctor_required(view):
    """Send visitors to the login page unless a doctor is logged in."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "doctor_id" not in session:
            return redirect(url_for("doctor_login"))
        return view(*args, **kwargs)
    return wrapped


# ---------------- Patient pages ----------------

@app.route("/")
def home():
    # Number of doctors in each specialty, for the "Browse by specialty" section
    counts = dict(db.session.query(Doctor.specialty, func.count(Doctor.id))
                  .group_by(Doctor.specialty).all())
    specialties = [{"name": s, "count": counts.get(s, 0), "icon": SPECIALTY_ICONS.get(s, "")}
                   for s in ALL_SPECIALTIES]
    return render_template("index.html", specialties=specialties)


# ---------------- Find a doctor ----------------

SORT_OPTIONS = {
    "match": "Best match",
    "rating": "Highest rated",
    "experience": "Most experienced",
    "soonest": "Soonest available",
}


@app.route("/doctors")
def doctors():
    q = request.args.get("q", "").strip()
    specialty = request.args.get("specialty", "")
    sort = request.args.get("sort", "match")
    if specialty not in ALL_SPECIALTIES:
        specialty = ""
    if sort not in SORT_OPTIONS:
        sort = "match"

    query = Doctor.query
    if specialty:
        query = query.filter_by(specialty=specialty)
    if q:
        like = f"%{q}%"
        query = query.filter(Doctor.name.ilike(like) | Doctor.specialty.ilike(like))

    window_end = booking_window_end("Routine")
    overall_mean = db.session.query(func.avg(Doctor.rating)).scalar() or 4.0

    cards = []
    for doc in query.all():
        slots = free_slots(doc.id, window_end)
        cards.append({
            "doctor": doc,
            "initials": initials(doc.name),
            "rating": doc.rating,
            "review_count": doc.review_count,
            "experience_years": doc.experience_years,
            "free_slots": len(slots),
            "next_slot": slots[0] if slots else None,
        })

    cards = rank_doctors(cards, overall_mean)   # adds a match score, best first
    if sort == "rating":
        cards.sort(key=lambda c: (c["rating"], c["review_count"]), reverse=True)
    elif sort == "experience":
        cards.sort(key=lambda c: c["experience_years"], reverse=True)
    elif sort == "soonest":
        cards.sort(key=lambda c: c["next_slot"].start_time if c["next_slot"] else datetime.max)

    return render_template("doctors.html", cards=cards, q=q, specialty=specialty, sort=sort,
                           sort_options=SORT_OPTIONS, specialties=ALL_SPECIALTIES)


@app.route("/doctors/<int:doctor_id>")
def doctor_profile(doctor_id):
    doc = db.get_or_404(Doctor, doctor_id)
    slots = free_slots(doc.id, booking_window_end("Routine"))

    # Group the free slots by day: [(date, [slot, slot, ...]), ...]
    days = {}
    for s in slots:
        days.setdefault(s.start_time.date(), []).append(s)

    return render_template("doctor_profile.html", doctor=doc, initials=initials(doc.name),
                           days=list(days.items()), free_count=len(slots))


@app.route("/doctors/<int:doctor_id>/book/<int:slot_id>")
def book_direct(doctor_id, slot_id):
    """Book from a doctor's profile without the symptom checker (treated as Routine)."""
    slot = db.get_or_404(Slot, slot_id)
    if slot.doctor_id != doctor_id:
        abort(404)
    session["assessment"] = {
        "symptoms": [],
        "level": "Routine",
        "condition": None,
        "specialty": slot.doctor.specialty,
    }
    return redirect(url_for("book", slot_id=slot_id))


# ---------------- Symptom checker and booking ----------------

@app.route("/check", methods=["GET", "POST"])
def check():
    # GET: someone just opened the page, so show the empty form
    if request.method == "GET":
        return render_template("check.html", options=SYMPTOM_OPTIONS, selected=[], error=None)

    # POST: the form was submitted
    selected = [s for s in request.form.getlist("symptoms") if s in symptom_list]

    if len(selected) < MIN_SYMPTOMS:
        error = f"Please choose at least {MIN_SYMPTOMS} symptoms so we can give a reliable result."
        return render_template("check.html", options=SYMPTOM_OPTIONS, selected=selected, error=error)

    predictions = predict_top3(selected)
    result = triage(selected, predictions)
    top_disease, top_prob = predictions[0]
    low_confidence = top_prob < LOW_CONFIDENCE

    # When the model is unsure, don't show alarming disease names in the reasons
    if low_confidence:
        result["reasons"] = [
            "Your symptoms could match a condition that should be checked soon"
            if r.startswith("Possible") else r
            for r in result["reasons"]
        ]

    specialty = get_specialty(top_disease, low_confidence)
    doctors = [] if result["level"] == "Emergency" else recommend_doctors(specialty, result["level"])

    # Remember the assessment so the booking page knows what it's for
    session["assessment"] = {
        "symptoms": [pretty(s) for s in selected],
        "level": result["level"],
        "condition": None if low_confidence else top_disease,
        "specialty": specialty,
    }

    return render_template(
        "results.html",
        symptoms=[pretty(s) for s in selected],
        predictions=predictions,
        result=result,
        low_confidence=low_confidence,
        top_disease=top_disease,
        description=descriptions.get(top_disease, ""),
        precautions=get_precautions(top_disease),
        specialty=specialty,
        doctors=doctors,
    )


@app.route("/book/<int:slot_id>", methods=["GET", "POST"])
def book(slot_id):
    assessment = session.get("assessment")
    if not assessment or assessment["level"] == "Emergency":
        return redirect(url_for("check"))

    slot = db.get_or_404(Slot, slot_id)

    # Only allow slots that match this patient's specialty and urgency window
    if (slot.doctor.specialty != assessment["specialty"]
            or slot.start_time >= booking_window_end(assessment["level"])):
        return redirect(url_for("check"))

    if slot.is_booked or slot.start_time <= datetime.now():
        return render_template("book.html", slot=slot, assessment=assessment, unavailable=True,
                               error="Sorry, this slot is no longer available. Please go back and choose another.")

    if request.method == "GET":
        return render_template("book.html", slot=slot, assessment=assessment)

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip()
    if not name or "@" not in email:
        return render_template("book.html", slot=slot, assessment=assessment, name=name, email=email,
                               error="Please enter your name and a valid email address.")

    slot.is_booked = True
    appointment = Appointment(
        slot_id=slot.id,
        patient_name=name,
        patient_email=email,
        symptoms=", ".join(assessment["symptoms"]),
        severity=assessment["level"],
        predicted_condition=assessment["condition"],
    )
    db.session.add(appointment)

    try:
        db.session.commit()
    except IntegrityError:   # someone else booked this slot a moment earlier
        db.session.rollback()
        return render_template("book.html", slot=slot, assessment=assessment, unavailable=True,
                               error="Sorry, this slot was just booked by someone else. Please choose another.")

    # A failed email shouldn't cancel a booking that's already saved
    try:
        notify_booking(appointment, url_for("doctor_dashboard", _external=True))
    except Exception as exc:
        app.logger.error(f"Could not send booking emails: {exc}")

    session["last_appointment_id"] = appointment.id
    return redirect(url_for("confirmation"))


@app.route("/confirmation")
def confirmation():
    # Read the id from the session, not the URL, so people can't view others' bookings
    appointment_id = session.get("last_appointment_id")
    if appointment_id is None:
        return redirect(url_for("home"))
    appointment = db.get_or_404(Appointment, appointment_id)
    return render_template("confirmation.html", appointment=appointment)


# ---------------- Doctor pages ----------------

@app.route("/doctor/login", methods=["GET", "POST"])
def doctor_login():
    if request.method == "GET":
        # The demo pages can pre-fill the email with ?email=...
        return render_template("doctor_login.html", email=request.args.get("email", ""), error=None)

    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    doctor = Doctor.query.filter_by(email=email).first()

    # Same message whether the email or the password is wrong, so attackers can't tell which
    if not doctor or not doctor.check_password(password):
        return render_template("doctor_login.html", email=email, error="Invalid email or password.")

    session.clear()   # start a fresh session on login
    session["doctor_id"] = doctor.id
    session["previous_login"] = doctor.last_login.isoformat() if doctor.last_login else None
    doctor.last_login = datetime.now()
    db.session.commit()
    return redirect(url_for("doctor_dashboard"))


@app.route("/doctor/logout")
def doctor_logout():
    session.pop("doctor_id", None)
    session.pop("previous_login", None)
    return redirect(url_for("home"))


@app.route("/doctor/dashboard")
@doctor_required
def doctor_dashboard():
    doctor = db.get_or_404(Doctor, session["doctor_id"])
    now = datetime.now()

    # Only this doctor's appointments, and only upcoming ones
    appointments = (Appointment.query
                    .join(Slot)
                    .filter(Slot.doctor_id == doctor.id, Slot.start_time >= now)
                    .order_by(Slot.start_time)
                    .all())

    urgent = [a for a in appointments if a.severity == "Urgent"]
    routine = [a for a in appointments if a.severity != "Urgent"]

    previous = session.get("previous_login")
    previous_login = datetime.fromisoformat(previous) if previous else None
    new_ids = {a.id for a in appointments if previous_login and a.created_at > previous_login}

    stats = {"total": len(appointments), "urgent": len(urgent), "new": len(new_ids)}
    return render_template("dashboard.html", doctor=doctor, urgent=urgent, routine=routine,
                           new_ids=new_ids, stats=stats)


# ---------------- Demo helpers (only when DEMO_MODE=1) ----------------

@app.route("/demo/doctors")
def demo_doctors():
    if not DEMO_MODE:
        abort(404)   # behave as if the page doesn't exist
    doctors = Doctor.query.order_by(Doctor.specialty, Doctor.name).all()
    return render_template("demo_doctors.html", doctors=doctors, password=DEMO_PASSWORD)


# ---------------- Error pages ----------------

@app.errorhandler(404)
def page_not_found(error):
    return render_template("error.html", code=404, title="Page not found",
                           message="The page you're looking for doesn't exist or has moved."), 404


@app.errorhandler(500)
def server_error(error):
    return render_template("error.html", code=500, title="Something went wrong",
                           message="We hit an unexpected problem. Please try again in a moment."), 500


# ---------------- Startup: fresh demo data on the server ----------------

def ensure_fresh_data():
    """Build demo data if the database is empty or fewer than 7 days of slots remain."""
    with app.app_context():
        db.create_all()
        latest = db.session.query(func.max(Slot.start_time)).scalar()
        if latest is None or latest < datetime.now() + timedelta(days=7):
            seed_database(ALL_SPECIALTIES)
            app.logger.warning("Demo data seeded on startup.")


if os.environ.get("AUTO_SEED") == "1":
    ensure_fresh_data()


if __name__ == "__main__":
    app.run(debug=True, use_reloader=False)