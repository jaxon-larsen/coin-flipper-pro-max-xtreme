import smtplib
import time
from email.message import EmailMessage

import secrets
from dotenv import load_dotenv
import os

load_dotenv()

SMTP_HOST = os.environ.get("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER = os.environ.get("SMTP_USER")
SMTP_PASS = os.environ.get("SMTP_PASS")
SMTP_FROM = os.environ.get("SMTP_FROM", SMTP_USER)


def authentication_email(useremail: str):
    password = f"{secrets.randbelow(1000000):06d}"
    if not SMTP_USER or not SMTP_PASS:
        raise RuntimeError("SMTP credentials are not configured")

    sender = SMTP_FROM or SMTP_USER
    msg = EmailMessage()
    msg.set_content(f"Authentication Code: {password}")
    msg["From"] = sender
    msg["To"] = useremail
    msg["Subject"] = "Two-Factor Authentication"

    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as s:
        s.ehlo()
        s.starttls()
        s.login(SMTP_USER, SMTP_PASS)
        s.send_message(msg)
    return password, time.time() + 120
