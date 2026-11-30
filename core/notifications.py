"""Lightweight in-app notifications for critical alerts.

Two surfaces, both driven from the entry point so they work on every page:
  * notify_new_critical()    — a transient toast the first time an alert fires.
  * render_critical_banner() — a persistent strip while a critical alert is live.
"""
from __future__ import annotations

import html

import streamlit as st

from .simulator import ZONE_MAP
from .theme import icon_svg


def notify_new_critical(sim) -> None:
    """Raise a toast for each critical alert we have not announced yet."""
    seen: set[str] = st.session_state.setdefault("notified_alert_ids", set())
    announced = 0
    for a in sim.alerts:
        if a.level != "critical" or a.cleared or a.alert_id in seen:
            continue
        seen.add(a.alert_id)
        if announced >= 5:
            continue
        announced += 1
        zone = ZONE_MAP.get(a.zone_id)
        name = zone.name if zone else a.zone_id
        st.toast(
            f"Critical alert — {name} ({a.zone_id})",
            icon=":material/local_fire_department:",
        )


def render_critical_banner(sim) -> None:
    """A persistent, app-wide banner while any critical alert is un-cleared."""
    active = [a for a in sim.alerts if a.level == "critical" and not a.cleared]
    if not active:
        return

    zones = []
    for a in active:
        zone = ZONE_MAP.get(a.zone_id)
        zones.append(f"{zone.name if zone else a.zone_id} ({a.zone_id})")
    unack = sum(1 for a in active if not a.acknowledged)

    sub = " · ".join(zones)
    ack_note = (
        f"{unack} awaiting acknowledgement" if unack else "all acknowledged — reset pending"
    )

    st.markdown(
        '<div class="critical-banner">'
        f'<span class="cb-ico">{icon_svg("flame", 22, "var(--red)")}</span>'
        '<div class="cb-body">'
        '<p class="cb-title">CRITICAL FIRE ALARM ACTIVE</p>'
        f'<p class="cb-sub">{html.escape(sub)} — {html.escape(ack_note)}</p>'
        "</div></div>",
        unsafe_allow_html=True,
    )
