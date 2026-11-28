"""Email, optional.

There is no paid mail service in this build and no domain to send from, so the
default is honest: the link is returned to the admin, who sends it. Configure
SMTP_* in .env and the same call emails the person instead — no code changes.
"""
from __future__ import annotations

import os
import smtplib
import ssl
from email.message import EmailMessage

SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587") or 587)
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")
MAIL_FROM = os.getenv("MAIL_FROM", SMTP_USER or "conflux@localhost")

PUBLIC_URL = os.getenv("PUBLIC_URL", "http://127.0.0.1:8000").rstrip("/")


def configured() -> bool:
    return bool(SMTP_HOST and SMTP_USER and SMTP_PASS)


def send(to: str, subject: str, text: str) -> bool:
    """True when it was actually sent. False means 'give the caller the link'."""
    if not configured():
        return False
    msg = EmailMessage()
    msg["From"] = MAIL_FROM
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(text)
    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            smtp.login(SMTP_USER, SMTP_PASS)
            smtp.send_message(msg)
        return True
    except Exception:                                  # noqa: BLE001
        return False


def invite_link(token: str) -> str:
    return f"{PUBLIC_URL}/ui/join?token={token}"


def reset_link(token: str) -> str:
    return f"{PUBLIC_URL}/ui/reset?token={token}"


def invite_body(company: str, role: str, link: str) -> str:
    return (f"You have been invited to {company} on conFluX as {role}.\n\n"
            f"Accept the invitation here (valid for 7 days):\n{link}\n\n"
            f"conFluX remembers what your company decided, and can show you why.\n")


def reset_body(link: str) -> str:
    return ("Someone asked to reset the password for your conFluX account.\n\n"
            f"If it was you, set a new one here (valid for 1 hour):\n{link}\n\n"
            "If it was not you, ignore this message — nothing has changed.\n")
