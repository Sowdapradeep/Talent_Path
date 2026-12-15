"""Outgoing email: an SMTP server (for example Gmail with an app password) or Resend (https://resend.com).

With neither configured nothing is sent: callers then show the link to the person who asked for it."""
from __future__ import annotations

import logging
import smtplib
import ssl
from email.message import EmailMessage

import httpx

from app.config import settings

log = logging.getLogger("talentpath.mail")


def _sender() -> str:
    return settings.mail_from or (f"TalentPath <{settings.smtp_user}>" if settings.smtp_user else "")


def send(to: str, subject: str, text: str, client: httpx.Client | None = None) -> bool:
    """Send one plain-text email. Returns False (never raises) when email is off or the send fails."""
    if not settings.email_enabled:
        return False
    try:
        if settings.smtp_enabled:
            msg = EmailMessage()
            msg["From"], msg["To"], msg["Subject"] = _sender(), to, subject
            msg.set_content(text)
            ctx = ssl.create_default_context()
            if settings.smtp_port == 465:
                with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=15, context=ctx) as s:
                    s.login(settings.smtp_user, settings.smtp_password)
                    s.send_message(msg)
            else:
                with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as s:
                    s.starttls(context=ctx)
                    s.login(settings.smtp_user, settings.smtp_password)
                    s.send_message(msg)
            return True
        c = client or httpx.Client(timeout=10)
        r = c.post("https://api.resend.com/emails", headers={"Authorization": f"Bearer {settings.resend_api_key}"},
                   json={"from": _sender(), "to": [to], "subject": subject, "text": text})
        r.raise_for_status()
        return True
    except Exception as exc:  # email trouble must not block an invite, a reset or a reply
        log.warning("email to %s not sent: %s", to.split("@")[-1], exc)
        return False
