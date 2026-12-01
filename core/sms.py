"""Outbound SMS alerts — optional Africa's Talking extension for critical alerts.

Texting is entirely optional. When the Africa's Talking credentials are absent
``is_enabled()`` returns False and every send is a no-op, so the app runs
unchanged with or without texting configured.

Africa's Talking is used because it delivers to Kenyan numbers over local
carrier routes and bills in KES. Its *sandbox* environment always routes to a
simulator rather than a real handset, so live alerts need live credentials
(``is_sandbox()`` exposes which mode is active).

Credentials are read from Streamlit secrets (deployed apps) then environment
variables (.env locally), matching ``core.database``.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone

import requests
import streamlit as st

from core import database as db

LIVE_HOST = "https://api.africastalking.com"
SANDBOX_HOST = "https://api.sandbox.africastalking.com"
SANDBOX_USERNAME = "sandbox"
REQUEST_TIMEOUT = 15

# Anti-spam policy (see pages/settings.py, admin-only panel).
COOLDOWN_SECONDS = 120   # min gap between texts to the same recipient
DAILY_CAP = 25           # max texts per recipient per day (resettable by admin)


def _setting(name: str) -> str:
    try:
        value = st.secrets.get(name, "")
    except Exception:
        value = ""
    return str(value or os.environ.get(name, ""))


def _credentials() -> tuple[str, str, str]:
    """(username, api_key, sender_id) — sender ID is optional."""
    return (
        _setting("AT_USERNAME"),
        _setting("AT_API_KEY"),
        _setting("AT_SENDER_ID"),
    )


def is_enabled() -> bool:
    """True when Africa's Talking credentials are configured."""
    username, api_key, _ = _credentials()
    return bool(username and api_key)


def is_sandbox() -> bool:
    """True when sending through the sandbox, which never reaches a real phone."""
    username, _, _ = _credentials()
    return username.strip().lower() == SANDBOX_USERNAME


def send_sms(to_number: str, body: str) -> bool:
    """Send one text message. Returns True on success, False otherwise.

    POSTs form-encoded to the messaging endpoint. ``from`` is omitted when no
    sender ID is configured, in which case Africa's Talking uses its default
    sender — which is what lets individual (non-company) accounts send.
    """
    if not is_enabled():
        return False
    username, api_key, sender_id = _credentials()
    payload = {"username": username, "to": to_number, "message": body}
    if sender_id:
        payload["from"] = sender_id
    host = SANDBOX_HOST if username.strip().lower() == SANDBOX_USERNAME else LIVE_HOST
    try:
        resp = requests.post(
            f"{host}/version1/messaging",
            data=payload,
            headers={"apiKey": api_key, "Accept": "application/json"},
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
    except Exception as exc:  # network/quota/invalid-number — never crash the app
        print(f"[sms] send to {to_number} failed: {type(exc).__name__}: {exc}", flush=True)
        return False

    recipients = (data.get("SMSMessageData") or {}).get("Recipients") or []
    if not recipients:
        print(f"[sms] no recipients returned: {data}", flush=True)
        return False
    status = str(recipients[0].get("status", ""))
    if status.strip().lower() != "success":
        print(f"[sms] {to_number} not delivered ({status})", flush=True)
        return False
    return True


def _ascii(text: str) -> str:
    """Fold symbols to ASCII so the text stays in the compact GSM alphabet.

    A single non-GSM character (e.g. the degree sign in "58.0°C") forces the
    whole message into UCS-2, which drops the per-segment limit from 160 to 70
    characters — roughly doubling the number of billed segments.
    """
    for src, dst in (("°", ""), ("≥", ">="), ("≤", "<="), ("—", "-"),
                     ("–", "-"), ("×", "x"), ("·", "-"), ("’", "'"),
                     ("“", '"'), ("”", '"')):
        text = text.replace(src, dst)
    return text.encode("ascii", "ignore").decode("ascii")


def build_critical_message(alert, zone_label: str) -> str:
    """Plain-text (ASCII) alert body, kept short for SMS encoding."""
    return _ascii(
        "GREENWOOD FIRE ALARM - CRITICAL\n"
        f"Zone: {zone_label}\n"
        f"Time: {alert.triggered_at.strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"{alert.reason}\n"
        "Open the dashboard to acknowledge."
    )


def build_test_message() -> str:
    """Body for an admin-triggered test text."""
    return (
        "GREENWOOD FIRE SAFETY - TEST MESSAGE\n"
        "The critical-alert SMS channel is working.\n"
        "No action is required."
    )


def build_sample_message() -> str:
    """A static example of a critical alert, for the preview in Settings."""
    return (
        "GREENWOOD FIRE ALARM - CRITICAL\n"
        "Zone: Science Laboratory (Z03)\n"
        "Time: 2026-11-30 12:00:00\n"
        "Temperature 61.0C exceeds 55C\n"
        "Open the dashboard to acknowledge."
    )


def dispatch(alert_id: str, recipient: str, body: str, kind: str = "alert",
             deliver=None) -> str:
    """Apply the anti-spam policy, then send. Returns the outcome status.

    ``deliver`` is the channel's send callable (e.g. :func:`send_sms`);
    ``None`` means the channel is not configured and reports ``"disabled"``.
    The guards are channel-agnostic so SMS and Telegram share one policy and
    one audit trail.

    Layers, in order:
      1. dedup   — one message per (alert_id, recipient), ever
      2. cap     — stop once DAILY_CAP sends are reached in the window
      3. cooldown— stop if the last send was < COOLDOWN_SECONDS ago
    Every attempt (sent or suppressed) is written to sms_log for the audit trail.
    """
    if deliver is None:
        return "disabled"

    if db.sms_alert_handled(alert_id, recipient):
        return "duplicate"

    state = db.sms_quota_state(recipient)
    if state["sent"] >= DAILY_CAP:
        db.sms_log_insert(alert_id, recipient, kind, "capped",
                          f"daily cap {DAILY_CAP} reached")
        return "capped"

    last = state["last_sent"]
    if last is not None:
        elapsed = (datetime.now(timezone.utc) - last).total_seconds()
        if elapsed < COOLDOWN_SECONDS:
            db.sms_log_insert(alert_id, recipient, kind, "throttled",
                              f"cooldown {COOLDOWN_SECONDS}s")
            return "throttled"

    ok = deliver(recipient, body)
    db.sms_log_insert(alert_id, recipient, kind, "sent" if ok else "failed",
                      None if ok else "provider send failed")
    return "sent" if ok else "failed"


def send_test(recipients: list[str]) -> dict[str, str]:
    """Send one test text per recipient; honours the same cooldown/cap."""
    alert_id = f"test-{int(datetime.now(timezone.utc).timestamp())}"
    body = build_test_message()
    return {
        r: dispatch(alert_id, r, body, kind="test", deliver=send_sms)
        for r in recipients
    }
