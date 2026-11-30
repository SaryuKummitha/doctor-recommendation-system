"""Email notifications.

EMAIL_MODE=console (default) prints emails in the terminal instead of sending them.
EMAIL_MODE=smtp sends real emails using the SMTP settings in .env.
"""
import os
import smtplib
from email.message import EmailMessage


def send_email(to, subject, body):
    # While testing, send everything to one safe inbox instead of the real recipient
    redirect_to = os.environ.get("DEV_EMAIL_REDIRECT")
    if redirect_to:
        body = f"[Test redirect: originally addressed to {to}]\n\n{body}"
        to = redirect_to

    if os.environ.get("EMAIL_MODE", "console") == "console":
        print("\n" + "=" * 60)
        print(f"EMAIL TO: {to}")
        print(f"SUBJECT:  {subject}\n")
        print(body)
        print("=" * 60 + "\n")
        return

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = os.environ["EMAIL_FROM"]
    msg["To"] = to
    msg.set_content(body)

    host = os.environ.get("SMTP_HOST", "smtp.gmail.com")
    port = int(os.environ.get("SMTP_PORT", "587"))
    with smtplib.SMTP(host, port) as server:
        server.starttls()   # encrypt the connection before logging in
        server.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
        server.send_message(msg)


def notify_booking(appointment, dashboard_url):
    """Email the doctor and the patient about a new booking (no health details in either)."""
    doctor = appointment.slot.doctor
    when = appointment.slot.start_time.strftime("%A, %B %d at %I:%M %p")

    doctor_body = (
        f"Hello {doctor.name},\n\n"
        f"A new {appointment.severity.lower()} appointment has been booked with you.\n\n"
        f"Time: {when}\n"
        f"Reference: #{appointment.id}\n\n"
        f"Log in to see the patient's details:\n{dashboard_url}\n\n"
        f"CareRoute"
    )
    send_email(doctor.email, f"[{appointment.severity}] New appointment: {when}", doctor_body)

    patient_body = (
        f"Hello {appointment.patient_name},\n\n"
        f"Your appointment is confirmed.\n\n"
        f"Doctor: {doctor.name} ({doctor.specialty})\n"
        f"Time: {when}\n"
        f"Reference: #{appointment.id}\n\n"
        f"If your symptoms get worse before your appointment, seek emergency care or call 911.\n\n"
        f"CareRoute (a student project, not a real clinic)"
    )
    send_email(appointment.patient_email, "Your CareRoute appointment is confirmed", patient_body)