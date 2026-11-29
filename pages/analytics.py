"""Analytics page — cross-zone comparisons and statistics."""
from __future__ import annotations

import streamlit as st
import plotly.graph_objects as go
import pandas as pd
from datetime import datetime

from core.session import get_simulator
from core.simulator import ZONES, ZONE_MAP
from core.theme import page_header, section_header


def render_analytics():
    sim = get_simulator()
    sim.update()

    st.markdown(
        page_header("Analytics & Reports",
                    "Cross-zone comparisons, historical trends and exportable statistics",
                    icon="bar-chart"),
        unsafe_allow_html=True,
    )

    # ── Zone comparison bar chart ───────────────────────────────────────────
    snap = sim._snapshot()
    zones = snap["zones"]

    st.markdown(section_header("Current Readings by Zone", "bar-chart"), unsafe_allow_html=True)
    metric = st.selectbox("Metric", ["temperature", "smoke", "gas", "humidity"],
                          format_func=lambda x: {"temperature": "Temperature (°C)", "smoke": "Smoke Density",
                                                 "gas": "Gas / CO", "humidity": "Humidity (%)"}.get(x, x))

    fig = go.Figure()
    ids = [z.zone_id for z in ZONES]
    vals = [zones[z.zone_id][metric] for z in ZONES]
    colors = []
    for z in ZONES:
        s = zones[z.zone_id]["status"]
        colors.append({"normal": "#2ea043", "warning": "#d29922", "critical": "#f85149", "fault": "#f85149"}.get(s, "#388bfd"))

    fig.add_trace(go.Bar(x=ids, y=vals, marker_color=colors, text=[f"{v:.1f}" for v in vals], textposition="outside"))
    fig.update_layout(
        template="plotly_dark", height=360,
        margin=dict(l=40, r=20, t=10, b=30),
        paper_bgcolor="#0b0f14", plot_bgcolor="#0b0f14",
        xaxis=dict(tickfont=dict(size=10)),
        yaxis=dict(tickfont=dict(size=9)),
    )
    st.plotly_chart(fig, width="stretch")

    # ── Multi-zone history ──────────────────────────────────────────────────
    st.markdown(section_header("Historical Comparison", "history"), unsafe_allow_html=True)
    selected_zones = st.multiselect(
        "Select zones to compare",
        [z.zone_id for z in ZONES],
        default=["Z03", "Z08", "Z10"],
    )
    minutes = st.slider("Time window (minutes)", 10, 120, 30)
    metric2 = st.selectbox("Metric", ["temperature", "smoke", "gas"], key="hist_metric",
                           format_func=lambda x: {"temperature": "Temperature (°C)", "smoke": "Smoke", "gas": "Gas / CO"}.get(x, x))

    fig2 = go.Figure()
    for zid in selected_zones:
        hist = sim.get_history_df(zid, minutes=minutes)
        if hist:
            ts = [datetime.fromisoformat(r["timestamp"]) for r in hist]
            vals = [r[metric2] for r in hist]
            fig2.add_trace(go.Scatter(x=ts, y=vals, mode="lines", name=zid, line=dict(width=2)))
    fig2.update_layout(
        template="plotly_dark", height=380,
        margin=dict(l=40, r=20, t=10, b=30),
        paper_bgcolor="#0b0f14", plot_bgcolor="#0b0f14",
        legend=dict(font=dict(size=10), orientation="h", y=-0.12),
        xaxis=dict(tickfont=dict(size=9)),
        yaxis=dict(tickfont=dict(size=9)),
    )
    st.plotly_chart(fig2, width="stretch")

    # ── Summary statistics ──────────────────────────────────────────────────
    st.markdown(section_header("Summary Statistics (last 30 min)", "activity"), unsafe_allow_html=True)
    stats_rows = []
    for z in ZONES:
        hist = sim.get_history_df(z.zone_id, minutes=30)
        if hist:
            temps = [r["temperature"] for r in hist]
            stats_rows.append({
                "Zone": f"{z.zone_id} — {z.name}",
                "Avg Temp": f"{sum(temps)/len(temps):.1f}°C",
                "Max Temp": f"{max(temps):.1f}°C",
                "Min Temp": f"{min(temps):.1f}°C",
                "Max Smoke": f"{max(r['smoke'] for r in hist):.1f}",
                "Max Gas": f"{max(r['gas'] for r in hist):.1f}",
                "Samples": len(hist),
            })
    if stats_rows:
        st.dataframe(pd.DataFrame(stats_rows), width="stretch", hide_index=True)
    else:
        st.info("Collecting data — check back shortly.")
