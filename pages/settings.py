"""Settings page — simulation controls, thresholds, weather, system info."""
from __future__ import annotations

import streamlit as st

from core.session import get_simulator, log_action
from core.simulator import ZONES
from core.theme import page_header, section_header
from core import auth
from core import sms
from core import telegram
from core import database as db
from core.scenarios import render_scenario_button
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

    # ── Alert notification channels (admin only) ────────────────────────────
    if auth.can("sms_alerts"):
        _render_notification_panel()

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
        render_scenario_button(sim, "lab_fire", "set_lab_fire", "Science Lab Fire (slow smolder)")
        render_scenario_button(sim, "computer_flash", "set_flash")
        render_scenario_button(sim, "kitchen", "set_kitchen")
    with col_b:
        render_scenario_button(sim, "library_fault", "set_fault")
        render_scenario_button(sim, "electrical_smolder", "set_elec")
        render_scenario_button(sim, "hall_flash", "set_flash_hall")


def _render_notification_panel():
    """Admin-only panel: outbound alert channels, quota, preview, test, reset."""
    st.markdown(section_header("Alert Notifications", "bell"), unsafe_allow_html=True)
    st.markdown(
        '<p class="dim" style="font-size:0.82rem;margin-top:-6px;">'
        "Critical alerts are pushed to admin staff over the channels below. The in-app "
        "siren, banner and toast work regardless of whether these are configured."
        "</p>",
        unsafe_allow_html=True,
    )

    # ── SMS — Africa's Talking ──────────────────────────────────────────────
    sms_recipients = db.fetch_alert_recipients() if sms.is_enabled() else []
    st.markdown("**SMS — Africa's Talking**")
    if not sms.is_enabled():
        st.info(
            "Not configured. Add `AT_USERNAME` and `AT_API_KEY` (and optionally "
            "`AT_SENDER_ID`) to send critical alerts by text. Africa's Talking accepts "
            "individual accounts, so no registered company is needed."
        )
    elif not sms_recipients:
        st.warning(
            "Configured, but no admin phone numbers exist. Add one in Supabase:\n\n"
            "`UPDATE public.staff SET phone = '+254700000000' "
            "WHERE username = 'admin' AND role = 'admin';`"
        )
    else:
        if sms.is_sandbox():
            st.warning(
                "Sandbox credentials detected. The Africa's Talking sandbox routes to a "
                "simulator rather than a handset, so test texts will not reach the admin's "
                "phone. Use your live username and API key for an actual presentation."
            )
        st.markdown(_quota_rows(sms_recipients), unsafe_allow_html=True)

    # ── Telegram — free channel ─────────────────────────────────────────────
    tg_recipients = telegram.recipients() if telegram.is_enabled() else []
    st.markdown("**Telegram — free channel**")
    if not telegram.is_enabled():
        st.info(
            "Not configured. Add `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_IDS` for a "
            "zero-cost alert channel that needs no carrier registration or approval."
        )
    else:
        st.markdown(_quota_rows(tg_recipients), unsafe_allow_html=True)

    if sms_recipients or tg_recipients:
        st.caption(
            f"Anti-spam policy: at most one message per {sms.COOLDOWN_SECONDS // 60} minute(s) "
            f"per recipient, max {sms.DAILY_CAP} per day. Reaching a limit only suppresses the "
            "message — the in-app alarm always works."
        )

    with st.expander("Preview the alert text"):
        st.code(sms.build_sample_message(), language=None)

    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("Send test SMS", icon=":material/sms:", width="stretch",
                     key="set_sms_test", disabled=not sms_recipients):
            results = sms.send_test(sms_recipients)
            _report_test_results("SMS", results)
            log_action("sms_test", details={"results": results})
    with c2:
        if st.button("Send test Telegram", icon=":material/send:", width="stretch",
                     key="set_tg_test", disabled=not tg_recipients):
            results = telegram.send_test()
            _report_test_results("Telegram", results)
            log_action("telegram_test", details={"results": results})
    with c3:
        if st.button("Reset today's counter", icon=":material/restart_alt:", width="stretch",
                     key="set_quota_reset", disabled=not (sms_recipients or tg_recipients)):
            everyone = list(dict.fromkeys(sms_recipients + tg_recipients))
            for r in everyone:
                db.sms_reset_quota(r)
            log_action("sms_reset", details={"recipients": len(everyone)})
            st.success("Daily counter reset — you have a full quota again.")
            st.rerun()


def _quota_rows(recipients: list[str]) -> str:
    """Per-recipient send count for today, as a themed row list."""
    rows = '<div class="row-list">'
    for r in recipients:
        state = db.sms_quota_state(r)
        remaining = max(0, sms.DAILY_CAP - state["sent"])
        rows += (
            '<div class="row-item">'
            f'<div><span class="row-name mono">{r}</span></div>'
            f'<div class="row-meta">{state["sent"]} / {sms.DAILY_CAP} sent today · {remaining} left</div>'
            "</div>"
        )
    return rows + "</div>"


def _report_test_results(label: str, results: dict[str, str]) -> None:
    """Show the outcome of an admin-triggered test send."""
    sent = sum(1 for s in results.values() if s == "sent")
    if sent:
        st.success(f"{label} test sent to {sent} recipient(s).")
    for r, s in results.items():
        if s != "sent":
            st.warning(f"{r}: not sent ({s}).")
