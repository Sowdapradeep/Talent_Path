"""Outgoing email through Resend (https://resend.com). Without RESEND_API_KEY and TALENTPATH_MAIL_FROM
nothing is sent: callers then show the link to the person who asked for it instead."""
from __future__ import annotations

import logging

import httpx

from app.config import settings

log = logging.getLogger("talentpath.mail")


def send(to: str, subject: str, text: str, client: httpx.Client | None = None) -> bool:
    """Send one plain-text email. Returns False (never raises) when email is off or the send fails."""
    if not settings.email_enabled:
        return False
    try:
        c = client or httpx.Client(timeout=10)
        r = c.post("https://api.resend.com/emails", headers={"Authorization": f"Bearer {settings.resend_api_key}"},
                   json={"from": settings.mail_from, "to": [to], "subject": subject, "text": text})
        r.raise_for_status()
        return True
    except Exception as exc:  # email trouble must not block an invite or a reset
        log.warning("email to %s not sent: %s", to.split("@")[-1], exc)
        return False
