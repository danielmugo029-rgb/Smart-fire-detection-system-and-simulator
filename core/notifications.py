"""Persistent, actionable notifications for active alerts."""
from __future__ import annotations

import streamlit as st

from .simulator import ZONE_MAP


def _open_dashboard(alert_id: str) -> None:
    """Route from the notification card before the app reruns."""
    st.session_state["page_navigation"] = "Dashboard"
    st.session_state["dashboard_alert_id"] = alert_id


def render_alert_notifications(sim) -> None:
    """Show high-contrast notification cards with a working Dashboard action."""
    active = [a for a in sim.alerts if not a.cleared]
    if not active:
        return

    for a in active:
        zone = ZONE_MAP.get(a.zone_id)
        zone_name = zone.name if zone else a.zone_id
        level = a.level.upper()
        title = f"{level} — {zone_name} ({a.zone_id})"
        icon = (
            ":material/local_fire_department:"
            if a.level == "critical"
            else ":material/warning_amber:"
        )
        with st.container(border=True):
            if a.level in ("critical", "fault"):
                st.error(title, icon=icon)
            else:
                st.warning(title, icon=icon)
            st.caption(a.reason)
            if a.acknowledged:
                st.caption(f"Acknowledged by {a.acknowledged_by or 'operator'}.")
            st.button(
                "Review and respond on Dashboard",
                key=f"open_alert_{a.alert_id}",
                on_click=_open_dashboard,
                args=(a.alert_id,),
                icon=":material/open_in_new:",
            )
