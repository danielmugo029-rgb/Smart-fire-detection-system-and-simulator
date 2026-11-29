"""Live Sensors page — per-zone detailed readings."""
from __future__ import annotations

import streamlit as st
import plotly.graph_objects as go
from datetime import datetime

from core.session import get_simulator
from core.simulator import ZONES
from core.theme import icon_svg, page_header, section_header


def _metric(label: str, icon: str, value: str, value_cls: str = "") -> str:
    return (
        f'<div class="metric-row">'
        f'<span class="metric-label">{icon_svg(icon, 13)}{label}</span>'
        f'<span class="metric-val {value_cls}">{value}</span></div>'
    )


def render_live_sensors():
    sim = get_simulator()
    snap = sim.update()

    st.markdown(
        page_header("Live Sensor Readings", f"Updated {snap['timestamp']}", icon="activity"),
        unsafe_allow_html=True,
    )

    zones = snap["zones"]

    # ── Filter ──────────────────────────────────────────────────────────────
    fc1, fc2 = st.columns(2)
    with fc1:
        floor_filter = st.selectbox("Filter by floor", ["All", "Ground", "1st Floor"])
    with fc2:
        status_filter = st.selectbox("Filter by status", ["All", "normal", "warning", "critical", "fault"])

    # ── Zone cards ──────────────────────────────────────────────────────────
    def cls(val, warn, crit):
        return "warn" if val >= warn and val < crit else "crit" if val >= crit else ""

    cards = ""
    for spec in ZONES:
        info = zones[spec.zone_id]
        if floor_filter != "All" and spec.floor != floor_filter:
            continue
        if status_filter != "All" and info["status"] != status_filter:
            continue

        temp_cls = cls(info["temperature"], 40, 55)
        smoke_cls = cls(info["smoke"], 25, 60)
        gas_cls = cls(info["gas"], 30, 45)

        flame_txt = "DETECTED" if info["flame"] else "Clear"
        flame_cls = "crit" if info["flame"] else ""

        trend_icon = {"rising": "↑", "falling": "↓", "stable": "→"}.get(info["trend"], "→")

        cards += f"""<div class="zone-card {info['status']}">
          <div class="zone-head">
            <div><span class="zone-title">{spec.name}</span><br/><span class="zone-id">{spec.zone_id} · {spec.floor} · {spec.zone_type}</span></div>
            <span class="badge {info['status']}"><span class="badge-dot"></span>{info['status'].title()}</span>
          </div>
          {_metric("Temperature", "thermometer", f"{info['temperature']:.1f} °C {trend_icon}", temp_cls)}
          {_metric("Smoke Density", "wind", f"{info['smoke']:.1f}", smoke_cls)}
          {_metric("Gas / CO", "alert-triangle", f"{info['gas']:.1f}", gas_cls)}
          {_metric("Humidity", "droplet", f"{info['humidity']:.1f} %")}
          {_metric("Flame Detector", "flame", flame_txt, flame_cls)}
        </div>"""

    if cards:
        st.markdown(f'<div class="zone-grid">{cards}</div>', unsafe_allow_html=True)
    else:
        st.info("No zones match the current filters.")

    # ── Detailed chart for selected zone ────────────────────────────────────
    st.markdown(section_header("Detailed Sensor History", "bar-chart"), unsafe_allow_html=True)
    selected = st.selectbox(
        "Select zone",
        [f"{z.zone_id} — {z.name}" for z in ZONES],
    )
    zid = selected.split(" — ")[0]
    hist = sim.get_history_df(zid, minutes=60)

    if hist:
        ts = [datetime.fromisoformat(r["timestamp"]) for r in hist]
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=ts, y=[r["temperature"] for r in hist], name="Temperature (°C)", line=dict(color="#f85149", width=2)))
        fig.add_trace(go.Scatter(x=ts, y=[r["smoke"] for r in hist], name="Smoke", line=dict(color="#d29922", width=2)))
        fig.add_trace(go.Scatter(x=ts, y=[r["gas"] for r in hist], name="Gas", line=dict(color="#388bfd", width=2)))
        fig.add_trace(go.Scatter(x=ts, y=[r["humidity"] for r in hist], name="Humidity (%)", line=dict(color="#2ea043", width=2)))
        fig.update_layout(
            template="plotly_dark", height=380,
            margin=dict(l=40, r=20, t=10, b=30),
            paper_bgcolor="#0b0f14", plot_bgcolor="#0b0f14",
            legend=dict(font=dict(size=10), orientation="h", y=-0.12),
            xaxis=dict(tickfont=dict(size=9)),
            yaxis=dict(tickfont=dict(size=9)),
        )
        st.plotly_chart(fig)
    else:
        st.info("Collecting data — check back in a moment.")
