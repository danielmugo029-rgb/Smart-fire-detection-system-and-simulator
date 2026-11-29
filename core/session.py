"""Session state helpers — shared across pages."""
from __future__ import annotations

import streamlit as st
from core.simulator import DataSimulator
from core import database as db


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
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def sync_alerts_to_db():
    """Push any unsynced alerts to Supabase. Called on each page render."""
    sim = get_simulator()
    if not db.is_available():
        return
    synced = st.session_state.get("db_synced_alerts", set())
    for a in sim.alerts:
        if a.alert_id not in synced:
            if db.save_alert(a):
                synced.add(a.alert_id)
    st.session_state.db_synced_alerts = synced


def log_action(action: str, zone_id: str = None, alert_id: str = None, details: dict = None):
    """Log an operator action to the audit trail (Supabase)."""
    username = st.session_state.get("username") or "system"
    db.log_action(action, username=username, zone_id=zone_id, alert_id=alert_id, details=details)
