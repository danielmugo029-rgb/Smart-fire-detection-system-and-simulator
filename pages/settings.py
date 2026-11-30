"""Settings page — simulation controls, thresholds, weather, system info."""
from __future__ import annotations

import streamlit as st

from core.session import get_simulator
from core.simulator import ZONES
from core.theme import page_header, section_header
from core import auth
from core.detection import WARNING, CRITICAL_TEMP, CRITICAL_SMOKE, CRITICAL_SMOKE_PAIRED, CRITICAL_GAS_PAIRED, FLAME_CONFIDENCE, RATE_OF_RISE


def render_settings():
    sim = get_simulator()
    sim.update()

    st.markdown(
        page_header("Settings & System Configuration",
                    "Simulation controls, alarm thresholds and zone configuration",
                    icon="settings"),
        unsafe_allow_html=True,
    )

    # ── Simulation controls ─────────────────────────────────────────────────
    st.markdown(section_header("Simulation Control", "gauge"), unsafe_allow_html=True)
    col1, col2, col3 = st.columns(3)
    with col1:
        if auth.can("sim_controls"):
            speed = st.select_slider("Speed multiplier", [1, 2, 5, 10], value=int(sim.speed))
            sim.set_speed(float(speed))
        else:
            st.select_slider("Speed multiplier", [1, 2, 5, 10], value=int(sim.speed),
                             disabled=True, help=auth.hint("sim_controls"))
    with col2:
        if st.button(
            "Resume" if sim.paused else "Pause",
            icon=":material/play_arrow:" if sim.paused else ":material/pause:",
            width="stretch",
            key="set_pause",
            disabled=not auth.can("sim_controls"),
            help=auth.hint("sim_controls"),
        ):
            sim.resume() if sim.paused else sim.pause()
            st.rerun()
    with col3:
        if st.button("Reset All", icon=":material/refresh:", width="stretch", key="set_reset",
                     disabled=not auth.can("force_clear"), help=auth.hint("force_clear")):
            sim.force_all_clear()
            st.rerun()

    # ── Weather influence ───────────────────────────────────────────────────
    st.markdown(section_header("Outdoor Weather Influence", "thermometer"), unsafe_allow_html=True)
    if auth.can("sim_controls"):
        outdoor = st.slider("Outdoor temperature (°C)", -10, 45, int(sim.outdoor_temp))
        sim.set_weather(float(outdoor))
    else:
        st.slider("Outdoor temperature (°C)", -10, 45, int(sim.outdoor_temp),
                  disabled=True, help=auth.hint("sim_controls"))
    st.markdown(
        '<p class="dim" style="font-size:0.82rem;margin-top:-6px;">Indoor zones slowly drift 10–20% toward outdoor temperature, '
        "simulating real-world thermal influence.</p>",
        unsafe_allow_html=True,
    )

    # ── Thresholds (read-only display) ──────────────────────────────────────
    st.markdown(section_header("Alarm Thresholds", "bell"), unsafe_allow_html=True)
    st.markdown(
        f"""<div class="reason-trace">
        <strong>Warning level</strong> (any sustained >30s):<br/>
        &nbsp;&nbsp;• Temperature ≥ {WARNING['temp']:.0f}°C<br/>
        &nbsp;&nbsp;• Smoke ≥ {WARNING['smoke']:.0f}<br/>
        &nbsp;&nbsp;• Gas ≥ {WARNING['gas']:.0f}<br/><br/>
        <strong>Critical / Fire alarm</strong> (any of):<br/>
        &nbsp;&nbsp;• Temperature ≥ {CRITICAL_TEMP:.0f}°C AND (Smoke ≥ {CRITICAL_SMOKE_PAIRED:.0f} OR Gas ≥ {CRITICAL_GAS_PAIRED:.0f})<br/>
        &nbsp;&nbsp;• Flame detector positive with confidence > {FLAME_CONFIDENCE:.0f}%<br/>
        &nbsp;&nbsp;• Smoke ≥ {CRITICAL_SMOKE:.0f} (regardless of temperature)<br/>
        &nbsp;&nbsp;• Rapid rate-of-rise: > {RATE_OF_RISE:.0f}°C in 60s<br/><br/>
        <strong>Sensor fault</strong>:<br/>
        &nbsp;&nbsp;• Values frozen > 5 minutes<br/>
        &nbsp;&nbsp;• Reading outside physical range (temp < -10 or > 120)
        </div>""",
        unsafe_allow_html=True,
    )

    # ── Zone configuration ──────────────────────────────────────────────────
    st.markdown(section_header("Zone Configuration", "map"), unsafe_allow_html=True)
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

    # ── Scenario scripts ────────────────────────────────────────────────────
    st.markdown(section_header("Demo Scenario Scripts", "zap"), unsafe_allow_html=True)
    st.markdown(
        '<p class="dim" style="font-size:0.82rem;margin-top:-6px;">Trigger scripted events for live presentations.</p>',
        unsafe_allow_html=True,
    )
    col_a, col_b = st.columns(2)
    with col_a:
        if st.button("Science Lab Fire (slow smolder)", icon=":material/local_fire_department:",
                     width="stretch", key="set_lab_fire"):
            sim.trigger_science_lab_fire()
        if st.button("Computer Lab Flash Fire", icon=":material/bolt:",
                     width="stretch", key="set_flash"):
            sim.trigger_flash_fire("Z04")
        if st.button("Kitchen Cooking Spike", icon=":material/local_dining:",
                     width="stretch", key="set_kitchen"):
            sim.trigger_kitchen_spike()
    with col_b:
        if st.button("Library Sensor Fault", icon=":material/warning_amber:",
                     width="stretch", key="set_fault"):
            sim.inject_sensor_fault("Z05")
        if st.button("Electrical Room Smolder", icon=":material/local_fire_department:",
                     width="stretch", key="set_elec"):
            sim.inject_event("Z10", "slow_smolder", intensity=0.8, duration=360)
        if st.button("Hall Flash Fire", icon=":material/bolt:",
                     width="stretch", key="set_flash_hall"):
            sim.trigger_flash_fire("Z09")
