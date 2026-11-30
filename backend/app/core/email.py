"""Sends e-mail through the Resend API."""
import logging
import time
from dataclasses import dataclass
from html import escape

import httpx

from .config import settings

RESEND_URL = "https://api.resend.com/emails"
log = logging.getLogger("uvicorn.error")


@dataclass
class EmailResult:
    status: str  # "sent", "failed" or "skipped"
    detail: str = ""


def send_email(to: str, subject: str, html: str) -> EmailResult:
    if not settings.resend_api_key:
        log.info("E-mail skipped (no RESEND_API_KEY): %s", subject)
        return EmailResult("skipped", "E-mail is not configured (RESEND_API_KEY is empty)")

    recipient = to
    if settings.email_test_recipient:
        recipient = settings.email_test_recipient
        subject = f"[for {to}] {subject}"

    payload = {"from": settings.email_from, "to": [recipient], "subject": subject, "html": html}
    headers = {"Authorization": f"Bearer {settings.resend_api_key}"}
    try:
        response = httpx.post(RESEND_URL, json=payload, headers=headers, timeout=15)
        if response.status_code == 429:  # too fast: wait and try once more
            time.sleep(1)
            response = httpx.post(RESEND_URL, json=payload, headers=headers, timeout=15)
    except httpx.HTTPError as error:
        log.warning("E-mail failed: %s", error)
        return EmailResult("failed", "Could not reach the e-mail service")

    if response.is_success:
        return EmailResult("sent")
    try:
        message = response.json().get("message", response.text)
    except ValueError:
        message = response.text
    log.warning("E-mail rejected (%s): %s", response.status_code, message)
    return EmailResult("failed", str(message)[:250])


def email_layout(title: str, intro: str, rows: list[tuple[str, str]], link: tuple[str, str] | None = None) -> str:
    """Builds a simple HTML e-mail. All text is escaped, so user input cannot inject HTML."""
    table = "".join(
        f'<tr><td style="padding:4px 12px 4px 0;color:#6b7280;vertical-align:top">{escape(label)}</td>'
        f'<td style="padding:4px 0"><b>{escape(value)}</b></td></tr>'
        for label, value in rows
        if value
    )
    button = ""
    if link:
        text, url = link
        button = (
            f'<p><a href="{escape(url)}" style="background:#b91c1c;color:#fff;padding:10px 16px;'
            f'border-radius:6px;text-decoration:none">{escape(text)}</a></p>'
        )
    return (
        '<div style="font-family:Arial,sans-serif;max-width:520px">'
        f"<h2>{escape(title)}</h2><p>{escape(intro)}</p><table>{table}</table>{button}"
        '<p style="color:#9ca3af;font-size:12px">Social Organization Management Platform</p></div>'
    )
