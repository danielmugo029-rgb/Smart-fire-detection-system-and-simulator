"""Session state helpers — shared across pages."""
from __future__ import annotations

import streamlit as st
from core.simulator import DataSimulator, ZONE_MAP
from core import database as db
from core import sms
from core import telegram


def get_simulator() -> DataSimulator:
    if "sim" not in st.session_state:
        st.session_state.sim = DataSimulator(speed=1.0)
    return st.session_state.sim


def init_session():
    defaults = {
        "authenticated": False,
        "auth_mode": None,        # "demo" | "staff" | None
        "username": None,
        "role": "viewer",
        "alarm_silenced": False,
        "alarm_muted": False,     # operator preference from the sidebar toggle
        "last_snapshot": None,
        "db_synced_alerts": set(),  # alert_ids already saved to Supabase
        "sms_sent_alerts": set(),   # alert_ids already texted to staff
        "telegram_sent_alerts": set(),  # alert_ids already pushed to Telegram
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def sync_alerts_to_db():
    """Push any unsynced alerts to Supabase and notify staff about critical ones.

    Called on each page render. New alerts are deduplicated with session sets
    so a message is sent once per alert, not on every 2s auto-refresh.
    """
    sim = get_simulator()
    if not db.is_available():
        return
    synced = st.session_state.get("db_synced_alerts", set())
    for a in sim.alerts:
        if a.alert_id not in synced:
            if db.save_alert(a):
                synced.add(a.alert_id)
    st.session_state.db_synced_alerts = synced
    _notify_critical(sim)


def _notify_critical(sim):
    """Push new critical alerts to every configured outbound channel.

    A channel is only registered when it is configured, so an unconfigured app
    does nothing here. Each send passes through sms.dispatch(), which enforces
    per-alert dedup, a cooldown and a daily cap, so staff are never spammed and
    paid SMS credit is protected. Suppressed sends are still recorded and logged.
    """
    channels = []
    if sms.is_enabled():
        channels.append(("sms", "sms_sent_alerts",
                         db.fetch_alert_recipients, sms.send_sms))
    if telegram.is_enabled():
        channels.append(("telegram", "telegram_sent_alerts",
                         telegram.recipients, telegram.send_message))
    if not channels:
        return

    for kind, state_key, get_recipients, deliver in channels:
        handled = st.session_state.get(state_key, set())
        pending = [
            a for a in sim.alerts
            if a.level == "critical" and not a.cleared and a.alert_id not in handled
        ]
        if not pending:
            continue

        recipients = get_recipients()
        if not recipients:
            continue

        for a in pending:
            zone = ZONE_MAP.get(a.zone_id)
            body = sms.build_critical_message(a, zone.name if zone else a.zone_id)
            results = {
                r: sms.dispatch(a.alert_id, r, body, kind=kind, deliver=deliver)
                for r in recipients
            }
            handled.add(a.alert_id)
            delivered = sum(1 for s in results.values() if s == "sent")
            log_action(f"{kind}_sent" if delivered else f"{kind}_suppressed",
                       zone_id=a.zone_id, alert_id=a.alert_id, details={"results": results})
        st.session_state[state_key] = handled


def log_action(action: str, zone_id: str = None, alert_id: str = None, details: dict = None):
    """Log an operator action to the audit trail (Supabase)."""
    username = st.session_state.get("username") or "system"
    db.log_action(action, username=username, zone_id=zone_id, alert_id=alert_id, details=details)
