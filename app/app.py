import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from flask import Flask, render_template, request

# Project folder (one level above /app), so files load no matter where you run from
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BASE_DIR))
from src.triage import triage  # noqa: E402
from src.specialties import ALL_SPECIALTIES  # noqa: E402
from models import db, Doctor, Slot  # noqa: E402
from seed import seed_database  # noqa: E402
app = Flask(__name__)
# Database: a single SQLite file in the /instance folder
(BASE_DIR / "instance").mkdir(exist_ok=True)
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{(BASE_DIR / 'instance' / 'careroute.db').as_posix()}"
db.init_app(app)


@app.cli.command("seed-db")
def seed_db_command():
    """Reset the database with synthetic doctors and slots."""
    seed_database(ALL_SPECIALTIES)
    print(f"Created {Doctor.query.count()} doctors and {Slot.query.count()} slots.")
    for specialty in ALL_SPECIALTIES:
        print(f"  {specialty}: {Doctor.query.filter_by(specialty=specialty).count()} doctors")
# Load the model and reference data once, when the app starts
model = joblib.load(BASE_DIR / "models" / "disease_model.pkl")
symptom_list = joblib.load(BASE_DIR / "models" / "symptom_list.pkl")
descriptions = (pd.read_csv(BASE_DIR / "data" / "processed" / "disease_description.csv")
                  .set_index("Disease")["Description"].to_dict())
precautions_df = (pd.read_csv(BASE_DIR / "data" / "processed" / "disease_precaution.csv")
                    .set_index("Disease"))

MIN_SYMPTOMS = 3
LOW_CONFIDENCE = 40.0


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


@app.route("/")
def home():
    return render_template("index.html")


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

    return render_template(
        "results.html",
        symptoms=[pretty(s) for s in selected],
        predictions=predictions,
        result=result,
        low_confidence=low_confidence,
        top_disease=top_disease,
        description=descriptions.get(top_disease, ""),
        precautions=get_precautions(top_disease),
    )


if __name__ == "__main__":
    app.run(debug=True, use_reloader=False)