"""
SMTP Email Notification Helper for Sanitary Pad Dispenser System.
Sends low-stock / empty-dispenser alerts to the assigned person's email.
"""
import os
import smtplib
from email.message import EmailMessage
from typing import Tuple


def send_pads_empty_alert(recipient_email: str = None, machine_id: str = "DISPENSER-01") -> Tuple[bool, str]:
    """
    Send an SMTP email notifying that sanitary pads are over (IR sensor empty for 10 min).

    Reads SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS, and ALERT_EMAIL from environment.
    Returns (success: bool, message: str).
    """
    smtp_host = os.environ.get("SMTP_HOST", "smtp.gmail.com").strip()
    smtp_port = int(os.environ.get("SMTP_PORT", "587"))
    smtp_user = os.environ.get("SMTP_USER", "").strip()
    smtp_pass = os.environ.get("SMTP_PASS", "").strip()
    target_email = (recipient_email or os.environ.get("ALERT_EMAIL", "")).strip()

    if not target_email:
        return False, "ALERT_EMAIL is not configured."
    if not smtp_user or not smtp_pass:
        return False, "SMTP_USER or SMTP_PASS is not configured."

    msg = EmailMessage()
    msg["Subject"] = f"[ALERT] Sanitary Pads Over — {machine_id} Needs Refill"
    msg["From"] = smtp_user
    msg["To"] = target_email
    msg.set_content(
        f"Hello,\n\n"
        f"The Sanitary Pad Dispenser ({machine_id}) IR sensor has not detected any pads "
        f"for the last 10 minutes.\n\n"
        f"Status: PADS OVER / EMPTY\n"
        f"Action Required: Please refill the dispenser immediately.\n\n"
        f"— Sanitary Pad Dispenser System"
    )

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
            server.starttls()
            server.login(smtp_user, smtp_pass)
            server.send_message(msg)
        return True, f"Alert email sent to {target_email}"
    except Exception as exc:
        return False, f"SMTP error: {exc}"
