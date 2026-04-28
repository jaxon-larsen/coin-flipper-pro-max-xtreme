import smtplib
import time
from email.message import EmailMessage

import secrets
from dotenv import load_dotenv
import os

load_dotenv()
gmail_password = os.environ.get("GMAIL_APP_PASSWORD")

"""Emails a one-time authentication code and returns it with an expiry."""
def authentication_email(useremail: str):
    password = f"{secrets.randbelow(1000000):06d}"
    GMAIL_USER = "donotreply@coinflipperpromax.net"
    msg = EmailMessage()
    msg.set_content(f"Authentication Code: {password}")
    msg["From"] = GMAIL_USER
    msg["To"] = useremail
    msg["Subject"] = "Two-Factor Authentication"

    with smtplib.SMTP("smtp.gmail.com", 587) as s:
        s.ehlo()
        s.starttls()
        s.login(GMAIL_USER, gmail_password)
        s.send_message(msg)
    return password, time.time() + 120
