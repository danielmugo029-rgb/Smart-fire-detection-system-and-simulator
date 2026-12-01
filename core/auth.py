"""Role-based access control — capability gating for the dashboard.

Roles are ordered (viewer < operator < admin). Each capability declares the
minimum role allowed to use it, so checks stay in one place and are trivial
to re-tune as the client's requirements settle.

Current matrix (tuned so the demo account can run the full showcase —
monitoring, alert workflow and scenario triggers — while system-level
controls stay with staff roles):

    viewer  (Demo) : view, acknowledge/silence/reset, trigger demo scenarios
    operator       : + simulation controls (speed, pause, weather)
    admin          : + force all clear, live camera feed
"""
from __future__ import annotations

import streamlit as st

ROLE_LEVELS: dict[str, int] = {"viewer": 0, "operator": 1, "admin": 2}

# Minimum role required to use each capability.
CAPABILITY_MIN_ROLE: dict[str, str] = {
    "view": "viewer",
    "handle_alerts": "viewer",      # acknowledge / silence / reset
    "trigger_scenarios": "viewer",  # sidebar + settings demo scenarios
    "sim_controls": "operator",     # speed, pause, weather
    "live_feed": "admin",           # simulated CCTV camera wall
    "sms_alerts": "admin",          # SMS recipient config, test send, quota
    "force_clear": "admin",         # system-wide reset
}

ROLE_LABELS: dict[str, str] = {"viewer": "Viewer", "operator": "Operator", "admin": "Admin"}

# Human-readable description of what a role is missing, for tooltips.
_REQUIREMENT_HINT: dict[str, str] = {
    "sim_controls": "Requires Operator access",
    "live_feed": "Requires Admin access",
    "sms_alerts": "Requires Admin access",
    "force_clear": "Requires Admin access",
}


def current_role() -> str:
    """The signed-in role, defaulting to the least-privileged role."""
    role = st.session_state.get("role") or "viewer"
    return role if role in ROLE_LEVELS else "viewer"


def can(capability: str) -> bool:
    """True when the current role is allowed to use `capability`."""
    required = CAPABILITY_MIN_ROLE.get(capability, "admin")
    return ROLE_LEVELS[current_role()] >= ROLE_LEVELS[required]


def hint(capability: str) -> str | None:
    """Tooltip text explaining why a control is disabled, or None if allowed."""
    if can(capability):
        return None
    return _REQUIREMENT_HINT.get(capability, "Not permitted for your role")


def role_label(role: str | None = None) -> str:
    return ROLE_LABELS.get(role or current_role(), "Viewer")
