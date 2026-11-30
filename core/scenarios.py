"""Shared scenario triggers and per-session cooldowns."""
from __future__ import annotations

import math
import time

import streamlit as st

from core.session import log_action

COOLDOWN_SECONDS = 180

SCENARIOS = {
    "lab_fire": {
        "label": "Lab Fire",
        "zone_id": "Z03",
        "icon": ":material/local_fire_department:",
        "trigger": lambda sim: sim.trigger_science_lab_fire(),
    },
    "kitchen": {
        "label": "Kitchen Cooking Spike",
        "zone_id": "Z08",
        "icon": ":material/local_dining:",
        "trigger": lambda sim: sim.trigger_kitchen_spike(),
    },
    "computer_flash": {
        "label": "Computer Lab Flash Fire",
        "zone_id": "Z04",
        "icon": ":material/bolt:",
        "trigger": lambda sim: sim.trigger_flash_fire("Z04"),
    },
    "library_fault": {
        "label": "Library Sensor Fault",
        "zone_id": "Z05",
        "icon": ":material/warning_amber:",
        "trigger": lambda sim: sim.inject_sensor_fault("Z05"),
    },
    "electrical_smolder": {
        "label": "Electrical Room Smolder",
        "zone_id": "Z10",
        "icon": ":material/local_fire_department:",
        "trigger": lambda sim: sim.trigger_electrical_smolder(),
    },
    "hall_flash": {
        "label": "Hall Flash Fire",
        "zone_id": "Z09",
        "icon": ":material/bolt:",
        "trigger": lambda sim: sim.trigger_hall_flash_fire(),
    },
}


def cooldown_remaining(scenario_id: str) -> float:
    deadlines = st.session_state.setdefault("scenario_cooldowns", {})
    return max(0.0, deadlines.get(scenario_id, 0.0) - time.time())


def trigger_scenario(sim, scenario_id: str) -> bool:
    """Trigger once per cooldown window; returns False while cooling down."""
    scenario = SCENARIOS[scenario_id]
    remaining = cooldown_remaining(scenario_id)
    if remaining > 0:
        return False

    scenario["trigger"](sim)
    deadlines = st.session_state.setdefault("scenario_cooldowns", {})
    deadlines[scenario_id] = time.time() + COOLDOWN_SECONDS
    log_action(
        "trigger_scenario",
        zone_id=scenario["zone_id"],
        details={"scenario": scenario_id},
    )
    return True


def render_scenario_button(sim, scenario_id: str, key: str, label: str | None = None) -> None:
    scenario = SCENARIOS[scenario_id]
    remaining = cooldown_remaining(scenario_id)
    button_label = label or scenario["label"]
    help_text = "Starts a 3-minute cooldown after activation."
    if remaining:
        seconds = math.ceil(remaining)
        button_label = f"{button_label} · {seconds // 60}:{seconds % 60:02d}"
        help_text = f"Available again in {seconds // 60}:{seconds % 60:02d}."

    if st.button(
        button_label,
        icon=scenario["icon"],
        width="stretch",
        key=key,
        disabled=remaining > 0,
        help=help_text,
    ):
        trigger_scenario(sim, scenario_id)
        st.rerun()
