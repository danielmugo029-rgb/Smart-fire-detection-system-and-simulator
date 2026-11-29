"""Dashboard page — KPIs, floor plan, active alerts, audible alarm."""
from __future__ import annotations

import html
import streamlit as st
import plotly.graph_objects as go
from datetime import datetime

from core.session import get_simulator, log_action
from core.simulator import ZONE_MAP
from core import database as db
from core.theme import floor_plan_svg, icon_svg, page_header, section_header


def kpi_card(label: str, value: str, sub: str, variant: str = "",
             icon: str | None = None, icon_color: str | None = None) -> str:
    ico = ""
    if icon:
        color = icon_color or (f"var(--{variant})" if variant else "var(--text-dim)")
        ico = f'<span class="kpi-ico">{icon_svg(icon, 15, color)}</span>'
    return f"""<div class="kpi-card {variant}">
      <p class="kpi-label">{ico}{label}</p>
      <p class="kpi-value">{value}</p>
      <p class="kpi-sub">{sub}</p>
    </div>"""


def status_badge(status: str) -> str:
    label = {"normal": "Normal", "warning": "Warning", "critical": "Critical", "fault": "Fault"}.get(status, status)
    return f'<span class="badge {status}"><span class="badge-dot"></span>{label}</span>'


def alert_banner_html(alert) -> str:
    level = alert.level
    title = {"critical": "CRITICAL ALERT", "warning": "WARNING", "fault": "SENSOR FAULT"}.get(level, level.upper())
    zone = ZONE_MAP[alert.zone_id]
    t = alert.triggered_at.strftime("%H:%M:%S")
    ack = ""
    if alert.acknowledged:
        ack_time = alert.acknowledged_at.strftime("%H:%M:%S") if alert.acknowledged_at else "—"
        ack = (
            f'<p class="alert-meta">Acknowledged by '
            f'{html.escape(alert.acknowledged_by or "operator")} at {ack_time}</p>'
        )
    return (
        f'<div class="alert-banner {html.escape(level)}">'
        f'<p class="alert-title">{title} — {html.escape(zone.name)} ({html.escape(alert.zone_id)})</p>'
        f'<p class="alert-reason">{html.escape(alert.reason)}</p>'
        f'<p class="alert-meta">Triggered at {t}</p>'
        f'{ack}</div>'
    )


def render_dashboard():
    sim = get_simulator()
    snap = sim.update()
    st.session_state.last_snapshot = snap

    zones = snap["zones"]
    active = snap["active_alerts"]
    sys_status = snap["system_status"]

    # ── Header ──────────────────────────────────────────────────────────────
    col_h, col_s = st.columns([3, 1], vertical_alignment="center")
    with col_h:
        st.markdown(
            page_header("Operations Dashboard", f"Last update: {snap['timestamp']}",
                        icon="layout-dashboard"),
            unsafe_allow_html=True,
        )
    with col_s:
        status_color = {"ALL CLEAR": "green", "WARNING": "amber", "CRITICAL": "red"}.get(sys_status, "amber")
        st.markdown(
            f'<div style="text-align:right;">'
            f'<p class="kpi-label" style="justify-content:flex-end;">System Status</p>'
            f'<p style="font-size:1.3rem;font-weight:700;color:var(--{status_color});margin:0;">{sys_status}</p>'
            f"</div>",
            unsafe_allow_html=True,
        )

    # ── Active alert banners ────────────────────────────────────────────────
    if active:
        for a in active[:3]:
            st.markdown(alert_banner_html(a), unsafe_allow_html=True)

        # ── Operator sequence: Silence → Acknowledge → Reset ──
        unacked = [a for a in active if not a.acknowledged]
        acked = [a for a in active if a.acknowledged]

        col_ack1, col_ack2 = st.columns([2, 1], vertical_alignment="bottom")
        with col_ack1:
            if unacked:
                opts = {f"{a.zone_id} — {a.level.upper()}": a for a in unacked}
                sel = st.selectbox("Acknowledge alert", list(opts.keys()))
                if st.button("Acknowledge & Silence Alarm", icon=":material/task_alt:",
                             key="ack_alarm"):
                    target = opts[sel]
                    sim.acknowledge_alert(target.alert_id, user=st.session_state.username or "operator")
                    db.save_alert(target)
                    st.session_state.alarm_silenced = True
                    log_action("acknowledge", alert_id=target.alert_id)
                    st.rerun()
            else:
                st.caption("All active alerts acknowledged.")
        with col_ack2:
            if st.button("Silence Alarm", icon=":material/volume_off:", width="stretch",
                         key="act_silence"):
                st.session_state.alarm_silenced = True
                log_action("silence_alarm")
                st.rerun()

        # Reset is offered only once an alert has been acknowledged, so an
        # unattended alarm can never be cleared without a human confirming it.
        if acked:
            col_rst1, col_rst2 = st.columns([2, 1], vertical_alignment="bottom")
            with col_rst1:
                rst_opts = {f"{a.zone_id} — {a.level.upper()}": a for a in acked}
                rst_sel = st.selectbox("Reset acknowledged alert", list(rst_opts.keys()),
                                       key="reset_alert_sel")
            with col_rst2:
                if st.button("Reset Alert", icon=":material/restart_alt:", width="stretch",
                             key="act_reset"):
                    target = rst_opts[rst_sel]
                    sim.reset_alert(target.alert_id)
                    db.save_alert(target)
                    log_action("reset_alert", alert_id=target.alert_id)
                    st.rerun()

    # ── Audible alarm ───────────────────────────────────────────────────────
    # Sounds for critical alerts unless the operator muted it from the sidebar
    # or silenced it from the alarm controls above.
    has_critical = any(a.level == "critical" for a in active)
    if has_critical and not st.session_state.alarm_muted and not st.session_state.alarm_silenced:
        # Generate a beep via Web Audio API (no external file needed)
        st.markdown(
            """<audio autoplay loop>
            <source src="data:audio/wav;base64,UklGRnoBAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQoBAACAgIB/f4B/f4CAgICAgIB/f3+AgICAgICAf3+AgICAgIB/f4CAgICAgICAf3+AgICAgIB/f4CAgICAgICAf3+AgICAgIB/f4CAgICAgICAf3+AgICAgIB/f4CAgICAgICAf3+AgICAgIB/f4CAgICAgICAf3+AgICAgIB/f4CAgICAgICAf3+AgICAgIB/f4CAgICAgICAf3+AgICAgICA=" type="audio/wav"/>
            </audio>""",
            unsafe_allow_html=True,
        )
    elif not has_critical:
        # Re-arm the siren so the next critical alarm sounds again.
        st.session_state.alarm_silenced = False

    # ── KPI cards ───────────────────────────────────────────────────────────
    total = len(zones)
    n_normal = sum(1 for z in zones.values() if z["status"] == "normal")
    n_warning = sum(1 for z in zones.values() if z["status"] == "warning")
    n_critical = sum(1 for z in zones.values() if z["status"] == "critical")
    n_fault = sum(1 for z in zones.values() if z["status"] == "fault")
    max_temp = max(z["temperature"] for z in zones.values())
    max_smoke = max(z["smoke"] for z in zones.values())

    st.markdown(
        '<div class="kpi-grid">'
        + kpi_card("Zones Normal", str(n_normal), f"of {total} zones", "green", "shield-check")
        + kpi_card("Warnings", str(n_warning), "elevated readings",
                   "amber" if n_warning else "", "alert-triangle")
        + kpi_card("Critical", str(n_critical), "fire alarm level",
                   "red" if n_critical else "", "flame")
        + kpi_card("Sensor Faults", str(n_fault), "requires attention",
                   "red" if n_fault else "", "zap")
        + kpi_card("Peak Temp", f"{max_temp:.1f}°C", "across all zones", "", "thermometer", "var(--amber)")
        + kpi_card("Peak Smoke", f"{max_smoke:.0f}", "smoke density index", "", "wind", "var(--blue)")
        + "</div>",
        unsafe_allow_html=True,
    )

    # ── Floor plan + zone summary ───────────────────────────────────────────
    col_plan, col_summary = st.columns([3, 2])
    with col_plan:
        st.markdown(section_header("Live Floor Plan", "map"), unsafe_allow_html=True)
        st.markdown('<div class="floorplan-wrap">', unsafe_allow_html=True)
        st.markdown(floor_plan_svg(zones), unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)

    with col_summary:
        st.markdown(section_header("Zone Status", "radio"), unsafe_allow_html=True)
        rows = '<div class="row-list">'
        for zid, info in zones.items():
            spec = ZONE_MAP[zid]
            rows += (
                f'<div class="row-item">'
                f'<div><span class="row-id">{zid}</span> <span class="row-name">{spec.name}</span></div>'
                f'{status_badge(info["status"])}'
                f"</div>"
            )
        rows += "</div>"
        st.markdown(rows, unsafe_allow_html=True)

    # ── Trend mini-chart ────────────────────────────────────────────────────
    st.markdown(section_header("Temperature Trend (last 30 min)", "thermometer"), unsafe_allow_html=True)
    fig = go.Figure()
    for zid in zones:
        hist = sim.get_history_df(zid, minutes=30)
        if hist:
            ts = [datetime.fromisoformat(r["timestamp"]) for r in hist]
            temps = [r["temperature"] for r in hist]
            fig.add_trace(go.Scatter(
                x=ts, y=temps, mode="lines", name=zid,
                line=dict(width=1.5),
                hovertemplate=f"{zid} %{{y:.1f}}°C<extra></extra>",
            ))
    fig.add_hline(y=40, line_dash="dash", line_color="#d29922", annotation_text="Warning 40°C")
    fig.add_hline(y=55, line_dash="dash", line_color="#f85149", annotation_text="Critical 55°C")
    fig.update_layout(
        template="plotly_dark",
        height=320,
        margin=dict(l=40, r=20, t=10, b=30),
        paper_bgcolor="#0b0f14",
        plot_bgcolor="#0b0f14",
        legend=dict(font=dict(size=9), orientation="h", y=-0.15),
        xaxis=dict(tickfont=dict(size=9)),
        yaxis=dict(tickfont=dict(size=9)),
    )
    st.plotly_chart(fig)
