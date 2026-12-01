"""
Supabase client — alert persistence, audit log, and staff auth.

Credentials are read from Streamlit secrets (deployed apps) or environment
variables (.env for local dev). Falls back gracefully to in-memory-only mode
if Supabase is not configured, so the app still runs for demos without a
live database.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Optional

import streamlit as st

from core.simulator import ZONE_MAP

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:  # python-dotenv is optional
    pass

try:
    from supabase import create_client, Client
except ImportError:
    Client = None  # type: ignore


def _get_env(name: str) -> str:
    """Read a setting from Streamlit secrets first, then the process environment.

    Community Cloud injects secrets into st.secrets, not into os.environ, so
    both sources are checked. Read on demand (not at import time) so newly
    added secrets take effect without restarting the process.
    """
    try:
        value = st.secrets.get(name, "")
    except Exception:
        value = ""
    return str(value or os.environ.get(name, ""))


_client: Optional[Client] = None
_client_url: str = ""


def _credentials() -> tuple[str, str]:
    return _get_env("SUPABASE_URL"), _get_env("SUPABASE_ANON_KEY")


def get_client() -> Optional[Client]:
    global _client, _client_url
    url, anon = _credentials()
    if not (url and anon and Client is not None):
        return None
    if _client is None or _client_url != url:
        _client = create_client(url, anon)
        _client_url = url
    return _client


def is_available() -> bool:
    url, anon = _credentials()
    return bool(url and anon and Client is not None)


# ── Staff auth ────────────────────────────────────────────────────────────────

def verify_staff_login(username: str, password: str) -> Optional[dict]:
    """Check credentials via the verify_staff_login() SQL function.

    Hashing and comparison happen inside Postgres (bcrypt via pgcrypto), so
    password hashes never reach the client and the staff table denies direct
    reads. Returns the staff record, or None when credentials do not match.

    A backend failure (unreachable project, wrong URL/key, rate limit, outage)
    also yields None, so it is recorded in ``_auth_backend_error`` to keep it
    distinguishable from a genuine credential mismatch in the UI/logs.
    """
    st.session_state["_auth_backend_error"] = None
    client = get_client()
    if not client:
        st.session_state["_auth_backend_error"] = (
            "Supabase is not configured (missing SUPABASE_URL / SUPABASE_ANON_KEY)."
        )
        return None
    try:
        resp = client.rpc(
            "verify_staff_login",
            {"p_username": username, "p_password": password},
        ).execute()
    except Exception as exc:
        message = f"{type(exc).__name__}: {exc}"
        st.session_state["_auth_backend_error"] = message
        print(f"[auth] verify_staff_login backend error: {message}", flush=True)
        return None
    rows = resp.data or []
    if not rows:
        return None
    return {
        "username": rows[0]["username"],
        "display_name": rows[0].get("display_name") or rows[0]["username"],
        "role": rows[0].get("role", "operator"),
    }


def fetch_alert_recipients() -> list[str]:
    """Phone numbers of active **admin** staff for critical-alert SMS.

    Goes through the SECURITY DEFINER ``get_alert_recipients()`` function,
    since the staff table denies direct reads to the API roles.
    """
    client = get_client()
    if not client:
        return []
    try:
        resp = client.rpc("get_alert_recipients", {}).execute()
    except Exception as exc:
        print(f"[db] get_alert_recipients failed: {type(exc).__name__}: {exc}", flush=True)
        return []
    # Normalize to E.164: keep the leading +, strip spaces and other separators.
    out = []
    for r in (resp.data or []):
        raw = r.get("phone")
        if not raw:
            continue
        digits = "".join(ch for ch in str(raw) if ch.isdigit())
        if digits:
            out.append("+" + digits)
    return out


# ── SMS anti-spam log ─────────────────────────────────────────────────────────

def _parse_ts(value: str) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def sms_log_insert(alert_id: Optional[str], recipient: str, kind: str,
                   status: str, detail: Optional[str] = None) -> bool:
    """Record one SMS attempt. Returns True on success."""
    client = get_client()
    if not client:
        return False
    try:
        client.table("sms_log").insert({
            "alert_id": alert_id,
            "recipient": recipient,
            "kind": kind,
            "status": status,
            "detail": detail,
        }).execute()
        return True
    except Exception:
        return False


def sms_alert_handled(alert_id: str, recipient: str) -> bool:
    """True if this alert already produced a row for this recipient."""
    client = get_client()
    if not client or not alert_id:
        return False
    try:
        resp = (client.table("sms_log").select("id")
                .eq("alert_id", alert_id).eq("recipient", recipient)
                .limit(1).execute())
        return bool(resp.data)
    except Exception:
        return False


def sms_quota_state(recipient: str) -> dict:
    """Sent count in the current window plus the last send time.

    The window starts at the later of: the start of the UTC day, or the most
    recent manual reset for this recipient.
    """
    empty = {"sent": 0, "last_sent": None}
    client = get_client()
    if not client:
        return empty
    try:
        resets = (client.table("sms_log").select("created_at")
                  .eq("recipient", recipient).eq("status", "reset")
                  .order("created_at", desc=True).limit(1).execute())
        last_reset = _parse_ts(resets.data[0]["created_at"]) if resets.data else None

        day_start = datetime.now(timezone.utc).replace(
            hour=0, minute=0, second=0, microsecond=0)
        window_start = max(day_start, last_reset) if last_reset else day_start

        sent = (client.table("sms_log").select("created_at")
                .eq("recipient", recipient).eq("status", "sent")
                .gte("created_at", window_start.isoformat()).execute())

        last = (client.table("sms_log").select("created_at")
                .eq("recipient", recipient).eq("status", "sent")
                .order("created_at", desc=True).limit(1).execute())

        return {
            "sent": len(sent.data or []),
            "last_sent": _parse_ts(last.data[0]["created_at"]) if last.data else None,
        }
    except Exception:
        return empty


def sms_reset_quota(recipient: str) -> bool:
    """Start a fresh quota window for this recipient (admin action)."""
    return sms_log_insert(None, recipient, "reset", "reset", "manual quota reset")


# ── Alert persistence ─────────────────────────────────────────────────────────

def save_alert(alert) -> bool:
    """Upsert an alert record to the database. Returns True on success."""
    client = get_client()
    if not client:
        return False
    try:
        spec = ZONE_MAP.get(alert.zone_id)
        row = {
            "alert_id": alert.alert_id,
            "zone_id": alert.zone_id,
            "zone_name": spec.name if spec else None,
            "level": alert.level,
            "reason": alert.reason,
            "readings": alert.readings,
            "triggered_at": alert.triggered_at.isoformat(),
            "acknowledged": alert.acknowledged,
            "acknowledged_by": alert.acknowledged_by,
            "acknowledged_at": alert.acknowledged_at.isoformat() if alert.acknowledged_at else None,
            "cleared": alert.cleared,
            "cleared_at": alert.cleared_at.isoformat() if alert.cleared_at else None,
        }
        client.table("alerts").upsert(row, on_conflict="alert_id").execute()
        return True
    except Exception:
        return False


def fetch_alert_history(limit: int = 100) -> list[dict]:
    """Fetch recent alerts from the database (newest first)."""
    client = get_client()
    if not client:
        return []
    try:
        resp = client.table("alerts") \
            .select("*") \
            .order("triggered_at", desc=True) \
            .limit(limit).execute()
        return resp.data or []
    except Exception:
        return []


# ── Audit log ─────────────────────────────────────────────────────────────────

def log_action(action: str, username: str = "system", zone_id: str = None,
               alert_id: str = None, details: dict = None) -> bool:
    """Write an entry to the audit log."""
    client = get_client()
    if not client:
        return False
    try:
        client.table("audit_log").insert({
            "action": action,
            "username": username,
            "zone_id": zone_id,
            "alert_id": alert_id,
            "details": details,
        }).execute()
        return True
    except Exception:
        return False


def fetch_audit_log(limit: int = 50) -> list[dict]:
    """Fetch recent audit log entries."""
    client = get_client()
    if not client:
        return []
    try:
        resp = client.table("audit_log") \
            .select("*") \
            .order("created_at", desc=True) \
            .limit(limit).execute()
        return resp.data or []
    except Exception:
        return []
