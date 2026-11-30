"""About page — system overview and technical documentation."""
from __future__ import annotations

import streamlit as st

from core.simulator import ZONES
from core.theme import page_header, section_header


def render_about():
    st.markdown(
        page_header("About Greenwood Fire Safety",
                    "System overview, features and technical documentation",
                    icon="info"),
        unsafe_allow_html=True,
    )

    st.markdown(
        """<p style="font-size:0.95rem;line-height:1.6;">
        The <strong>Greenwood Fire Safety Monitoring System</strong> is a real-time fire detection
        and simulation platform designed for secondary school environments. It monitors 10 zones
        across the Main Academic Block, applying rule-based threshold detection with transparent
        reasoning traces for every alert raised.
        </p>""",
        unsafe_allow_html=True,
    )

    st.markdown(section_header("Key Features", "shield-check"), unsafe_allow_html=True)
    features = [
        ("Real-time Simulation", "Physically plausible sensor data with cross-correlation, weather influence, and time-of-day patterns."),
        ("Rule-based Detection", "Deterministic thresholds with full reasoning trace — auditable and defensible, no black-box AI."),
        ("Live Floor Plan", "Interactive SVG zone map with real-time color overlay showing zone status at a glance."),
        ("Audible Alarms", "Critical alerts trigger a browser Web Audio siren that unlocks on first interaction, with acknowledge/silence workflow."),
        ("Role-based Access", "Viewer, Operator and Admin tiers — the demo account can showcase alerts and scenarios, while system controls stay with staff."),
        ("Alert History & Audit Trail", "Every alert is logged with timestamps, reasoning, and acknowledgement records."),
        ("Analytics & Reporting", "Cross-zone comparisons, historical trends, and CSV/JSON export for incident reports."),
        ("Demo Scenario Engine", "Scripted fire, cooking, and fault scenarios for presentations and training."),
    ]
    rows = '<div class="row-list">'
    for title, desc in features:
        rows += (
            '<div class="row-item" style="align-items:flex-start;">'
            f'<div><span class="row-name" style="font-weight:700;">{title}</span><br/>'
            f'<span class="row-meta" style="text-align:left;">{desc}</span></div>'
            "</div>"
        )
    rows += "</div>"
    st.markdown(rows, unsafe_allow_html=True)

    st.markdown(section_header("Monitored Zones", "map"), unsafe_allow_html=True)
    rows = '<div class="row-list">'
    for z in ZONES:
        rows += (
            '<div class="row-item">'
            f'<div><span class="row-id">{z.zone_id}</span> &nbsp; <span class="row-name">{z.name}</span></div>'
            f'<div class="row-meta">{z.floor} · {z.zone_type} · Risk: {z.risk}</div>'
            "</div>"
        )
    rows += "</div>"
    st.markdown(rows, unsafe_allow_html=True)

    st.markdown(section_header("Technical Stack", "square-stack"), unsafe_allow_html=True)
    st.markdown(
        """<div class="reason-trace">
        <strong>Framework:</strong> Streamlit (Python)<br/>
        <strong>Charts:</strong> Plotly<br/>
        <strong>Live Data:</strong> In-process simulator (ephemeral)<br/>
        <strong>Persistent Data:</strong> Supabase (alerts, audit log, staff)<br/>
        <strong>Detection:</strong> Rule-based engine with transparent reasoning trace<br/>
        <strong>Audio:</strong> Web Audio API oscillator siren (unlocks on first interaction)<br/>
        <strong>Hosting:</strong> Streamlit Community Cloud + Supabase free tier<br/>
        <strong>School:</strong> Greenwood Secondary School — Main Academic Block
        </div>""",
        unsafe_allow_html=True,
    )

    st.markdown(
        '<p style="text-align:center;color:var(--text-mute);font-size:0.78rem;margin-top:var(--s6);">'
        "Greenwood Fire Safety Monitoring System v2.0 · University Project · 2026"
        "</p>",
        unsafe_allow_html=True,
    )
