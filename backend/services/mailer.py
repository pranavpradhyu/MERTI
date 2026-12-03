"""Email delivery (BACKEND).

Sends OTP / notification emails over SMTP when SMTP_* is configured. If no
SMTP server is set, returns False so the caller can fall back to on-screen
"demo mode" — the platform never hard-depends on an email provider.
"""
import smtplib
import ssl
from email.message import EmailMessage

from flask import current_app


def smtp_configured():
    c = current_app.config
    return bool(c.get("SMTP_HOST") and c.get("SMTP_USER") and c.get("SMTP_PASSWORD"))


def send_email(to, subject, body):
    """Send a plain-text email. Returns True on success, False if SMTP is not
    configured or the send fails (the caller then uses demo mode)."""
    if not smtp_configured():
        return False
    c = current_app.config
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = c.get("MAIL_FROM") or c.get("SMTP_USER")
    msg["To"] = to
    msg.set_content(body)
    try:
        if c.get("SMTP_USE_TLS"):
            ctx = ssl.create_default_context()
            with smtplib.SMTP(c["SMTP_HOST"], c["SMTP_PORT"], timeout=15) as s:
                s.starttls(context=ctx)
                s.login(c["SMTP_USER"], c["SMTP_PASSWORD"])
                s.send_message(msg)
        else:
            with smtplib.SMTP_SSL(c["SMTP_HOST"], c["SMTP_PORT"], timeout=15) as s:
                s.login(c["SMTP_USER"], c["SMTP_PASSWORD"])
                s.send_message(msg)
        return True
    except Exception as e:  # pragma: no cover - depends on live SMTP
        current_app.logger.warning("Email send failed: %s", e)
        return False


def send_otp(to, code, purpose="verification"):
    """Email a 4-digit OTP. Returns True if an email was actually sent."""
    subject = "Your MERTI verification code"
    body = (f"Your MERTI {purpose} code is: {code}\n\n"
            "It is valid for 5 minutes. If you did not request this, ignore this email.\n\n"
            "— MERTI")
    return send_email(to, subject, body)
