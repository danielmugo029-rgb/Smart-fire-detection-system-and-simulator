"""Free Telegram alerts — a no-cost fallback notification channel.

Lets the alert pipeline be demonstrated end-to-end with no carrier
registration, no KYC and no per-message cost. Disabled unless a bot token and
at least one chat id are configured, so it is a no-op by default.

Setup (a couple of minutes, free):
  1. Message @BotFather on Telegram, send /newbot, and copy the bot token.
  2. Send any message to your new bot.
  3. Visit https://api.telegram.org/bot<TOKEN>/getUpdates and copy the
     "chat": {"id": ...} value.

Sends share the anti-spam policy in :mod:`core.sms`, so an admin never gets
the same alert twice and cannot be flooded.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone

import requests
import streamlit as st

from core import sms

API_ROOT = "https://api.telegram.org"
REQUEST_TIMEOUT = 15


def _setting(name: str) -> str:
    try:
        value = st.secrets.get(name, "")
    except Exception:
        value = ""
    return str(value or os.environ.get(name, ""))


def _bot_token() -> str:
    return _setting("TELEGRAM_BOT_TOKEN")


def recipients() -> list[str]:
    """Configured chat ids (comma-separated in the secret)."""
    return [c.strip() for c in _setting("TELEGRAM_CHAT_IDS").split(",") if c.strip()]


def is_enabled() -> bool:
    """True when a bot token and at least one chat id are configured."""
    return bool(_bot_token() and recipients())


def send_message(chat_id: str, body: str) -> bool:
    """Send one Telegram message. Returns True on success."""
    token = _bot_token()
    if not token or not chat_id:
        return False
    try:
        resp = requests.post(
            f"{API_ROOT}/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": body},
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        return bool(resp.json().get("ok"))
    except Exception as exc:  # network/blocked bot — never crash the app
        print(f"[telegram] send to {chat_id} failed: {type(exc).__name__}: {exc}", flush=True)
        return False


def build_test_message() -> str:
    """Body for an admin-triggered test message."""
    return (
        "GREENWOOD FIRE SAFETY - TEST MESSAGE\n"
        "The Telegram alert channel is working.\n"
        "No action is required."
    )


def send_test() -> dict[str, str]:
    """Send one test message per chat id; honours the shared cooldown/cap."""
    alert_id = f"tgtest-{int(datetime.now(timezone.utc).timestamp())}"
    body = build_test_message()
    return {
        c: sms.dispatch(alert_id, c, body, kind="telegram", deliver=send_message)
        for c in recipients()
    }
