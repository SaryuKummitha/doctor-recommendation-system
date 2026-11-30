"""Admin pages: login and the analytics dashboard."""
import hmac
import os
from functools import wraps
from pathlib import Path

import pandas as pd
from flask import (Blueprint, abort, redirect, render_template, request,
                   send_from_directory, session, url_for)

from models import Appointment, Doctor, Slot, db
from src.analytics import build_analytics

BASE_DIR = Path(__file__).resolve().parent.parent
admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("is_admin"):
            return redirect(url_for("admin.login"))
        return view(*args, **kwargs)
    return wrapped


@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    admin_password = os.environ.get("ADMIN_PASSWORD")
    if not admin_password:
        abort(404)   # no admin password configured, so the admin area is switched off

    if request.method == "POST":
        entered = request.form.get("password", "")
        # compare_digest takes the same time whether the guess is close or not,
        # so attackers can't learn the password from response times
        if hmac.compare_digest(entered.encode(), admin_password.encode()):
            session["is_admin"] = True
            return redirect(url_for("admin.analytics"))
        return render_template("admin_login.html", error="Incorrect password.")

    return render_template("admin_login.html", error=None)


@admin_bp.route("/logout")
def logout():
    session.pop("is_admin", None)
    return redirect(url_for("home"))


def load_frames():
    """Read appointments and slots from the database into pandas DataFrames."""
    appt_query = (db.session.query(Appointment.id, Appointment.severity,
                                   Appointment.predicted_condition, Appointment.created_at,
                                   Slot.start_time, Doctor.specialty)
                  .join(Slot, Appointment.slot_id == Slot.id)
                  .join(Doctor, Slot.doctor_id == Doctor.id))
    slot_query = (db.session.query(Slot.id, Slot.is_booked, Slot.start_time,
                                   Doctor.name, Doctor.specialty, Doctor.rating)
                  .join(Doctor, Slot.doctor_id == Doctor.id))
    with db.engine.connect() as conn:
        appts = pd.read_sql(appt_query.statement, conn)
        slots = pd.read_sql(slot_query.statement, conn)
    return appts, slots


@admin_bp.route("/analytics")
@admin_required
def analytics():
    appts, slots = load_frames()
    return render_template("analytics.html", data=build_analytics(appts, slots))


@admin_bp.route("/figures/<path:filename>")
@admin_required
def figure(filename):
    """Serve the charts saved by the notebooks in docs/figures."""
    return send_from_directory(BASE_DIR / "docs" / "figures", filename)