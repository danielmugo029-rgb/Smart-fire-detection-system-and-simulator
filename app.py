"""
Greenwood Fire Safety Dashboard — entry point.
Auth gate + sidebar navigation.
"""
from __future__ import annotations

import streamlit as st
from streamlit_autorefresh import st_autorefresh

from core.session import init_session, get_simulator, sync_alerts_to_db, log_action
from core.theme import THEME_CSS, icon_svg
from core import auth
from core import audio
from core import notifications
from core import database as db

st.set_page_config(
    page_title="Greenwood Fire Safety",
    page_icon="🔥",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_session()
st.markdown(THEME_CSS, unsafe_allow_html=True)


# ── Auth gate ──────────────────────────────────────────────────────────────
def render_login():
    with st.container(key="login_card", border=True):
        st.markdown(
            '<div class="login-head">'
            f'<span class="login-brand">{icon_svg("flame", 34, "var(--amber)", 1.8)}</span>'
            "<h1>Greenwood Fire Safety</h1>"
            '<p class="login-sub">Secondary School Monitoring &amp; Simulation System</p>'
            "</div>",
            unsafe_allow_html=True,
        )

        col1, col2 = st.columns(2)
        with col1:
            if st.button("Enter Demo Mode", icon=":material/play_arrow:", width="stretch",
                         type="primary", key="btn_demo"):
                st.session_state.authenticated = True
                st.session_state.auth_mode = "demo"
                st.session_state.username = "demo_user"
                st.session_state.role = "viewer"
                st.rerun()
        with col2:
            if st.button("Staff Login", icon=":material/badge:", width="stretch", key="btn_staff"):
                st.session_state["_show_login"] = True
                st.rerun()

        if st.session_state.get("_show_login"):
            st.markdown('<p class="login-sep">Staff credentials</p>', unsafe_allow_html=True)
            user = st.text_input("Username", key="login_user")
            pwd = st.text_input("Password", type="password", key="login_pwd")
            if st.button("Sign In", icon=":material/login:", width="stretch",
                         type="primary", key="btn_signin"):
                result = db.verify_staff_login(user, pwd)
                if result:
                    st.session_state.authenticated = True
                    st.session_state.auth_mode = "staff"
                    st.session_state.username = result["username"]
                    st.session_state.role = result.get("role", "operator")
                    log_action("login", details={"mode": "staff"})
                    st.rerun()
                else:
                    st.error("Invalid credentials.")
            if not db.is_available():
                st.warning(
                    "Supabase is not configured, so staff sign-in is unavailable. "
                    "Add SUPABASE_URL and SUPABASE_ANON_KEY to .streamlit/secrets.toml "
                    "(or .env locally). Demo Mode works without a database."
                )

    st.markdown(
        '<p class="login-foot">Greenwood Secondary School · Fire Safety Monitoring v2.0</p>',
        unsafe_allow_html=True,
    )


# ── Page modules ────────────────────────────────────────────────────────────
from pages.dashboard import render_dashboard
from pages.live_sensors import render_live_sensors
from pages.alerts_history import render_alerts_history
from pages.analytics import render_analytics
from pages.settings import render_settings
from pages.about import render_about


def render_sidebar_brand():
    role = auth.current_role()
    st.markdown(
        '<div class="side-brand">'
        f'{icon_svg("flame", 18, "var(--amber)")}'
        "<span>Greenwood Fire Safety</span></div>"
        '<p class="side-user mono" style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">'
        f'{st.session_state.username} · {st.session_state.auth_mode}'
        f'<span class="role-badge {role}">{auth.role_label(role)}</span></p>',
        unsafe_allow_html=True,
    )


def _toggle_audible_alarm():
    st.session_state.alarm_muted = not st.session_state.alarm_audible


def render_sidebar_controls():
    """Simulation + quick-action controls. Must be called inside the sidebar."""
    sim = get_simulator()

    st.markdown('<p class="side-label">Alarm</p>', unsafe_allow_html=True)
    st.toggle(
        "Audible alarm",
        value=not st.session_state.alarm_muted,
        key="alarm_audible",
        on_change=_toggle_audible_alarm,
        help="Sound the siren for critical alerts. You can turn it off at any time.",
    )

    st.markdown('<p class="side-label">Quick Actions</p>', unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1:
        if st.button("Lab Fire", icon=":material/local_fire_department:", width="stretch",
                     key="act_lab_fire"):
            sim.trigger_science_lab_fire()
            log_action("trigger_scenario", zone_id="Z03", details={"scenario": "science_lab_fire"})
    with c2:
        if st.button("Kitchen", icon=":material/local_dining:", width="stretch", key="act_kitchen"):
            sim.trigger_kitchen_spike()
            log_action("trigger_scenario", zone_id="Z08", details={"scenario": "kitchen_spike"})

    c3, c4 = st.columns(2)
    with c3:
        if st.button("Flash Fire", icon=":material/bolt:", width="stretch", key="act_flash"):
            sim.trigger_flash_fire("Z04")
            log_action("trigger_scenario", zone_id="Z04", details={"scenario": "flash_fire"})
    with c4:
        if st.button("Fault", icon=":material/warning_amber:", width="stretch", key="act_fault"):
            sim.inject_sensor_fault("Z05")
            log_action("trigger_scenario", zone_id="Z05", details={"scenario": "sensor_fault"})

    if auth.can("force_clear"):
        if st.button("Force All Clear", icon=":material/check_circle:", width="stretch", key="act_clear"):
            sim.force_all_clear()
            st.session_state.alarm_silenced = False
            log_action("force_clear")
    else:
        st.button("Force All Clear", icon=":material/check_circle:", width="stretch",
                  key="act_clear", disabled=True, help=auth.hint("force_clear"))

    st.markdown('<p class="side-label">Simulation</p>', unsafe_allow_html=True)
    can_sim = auth.can("sim_controls")
    if can_sim:
        speed = st.select_slider("Speed", options=[1, 2, 5, 10], value=int(sim.speed))
        sim.set_speed(float(speed))
    else:
        st.select_slider("Speed", options=[1, 2, 5, 10], value=int(sim.speed),
                         disabled=True, help=auth.hint("sim_controls"))

    c5, c6 = st.columns(2)
    with c5:
        paused = sim.paused
        if st.button(
            "Resume" if paused else "Pause",
            icon=":material/play_arrow:" if paused else ":material/pause:",
            width="stretch",
            key="act_pause",
            disabled=not can_sim,
            help=auth.hint("sim_controls"),
        ):
            sim.resume() if paused else sim.pause()
            st.rerun()
    with c6:
        if st.button("Logout", icon=":material/logout:", width="stretch", key="act_logout"):
            log_action("logout")
            st.session_state.authenticated = False
            st.session_state.auth_mode = None
            st.session_state.username = None
            st.session_state.pop("_show_login", None)
            st.rerun()


# ── Main ───────────────────────────────────────────────────────────────────
if not st.session_state.authenticated:
    render_login()
else:
    st_autorefresh(interval=2000, key="app_autorefresh")
    pages = {
        "Dashboard": render_dashboard,
        "Live Sensors": render_live_sensors,
        "Alerts & History": render_alerts_history,
        "Analytics": render_analytics,
        "Settings": render_settings,
        "About": render_about,
    }
    with st.sidebar:
        render_sidebar_brand()
        selection = st.radio("Navigate", list(pages.keys()), label_visibility="collapsed")
        render_sidebar_controls()
        st.markdown(
            '<p class="side-foot">Greenwood Fire Safety · v2.0</p>',
            unsafe_allow_html=True,
        )

    sim = get_simulator()
    notifications.render_critical_banner(sim)
    sync_alerts_to_db()
    pages[selection]()

    # Lightweight notifications + audible siren run app-wide, on every page.
    notifications.notify_new_critical(sim)
    has_critical = any(a.level == "critical" and not a.cleared for a in sim.alerts)
    if has_critical:
        audio.render_siren(
            True, not st.session_state.alarm_muted and not st.session_state.alarm_silenced
        )
    else:
        # Re-arm the siren so the next critical alarm sounds again.
        st.session_state.alarm_silenced = False
        audio.render_siren(False, False)
