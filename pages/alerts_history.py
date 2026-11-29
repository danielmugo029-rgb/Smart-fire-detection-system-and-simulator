"""Alerts & History page — full alert log with acknowledgement, audit trail, and export."""
from __future__ import annotations

import streamlit as st
import pandas as pd
from datetime import datetime

from core.session import get_simulator, log_action
from core.simulator import ZONE_MAP
from core import database as db
from core.reports import generate_incident_report
from core.theme import page_header, section_header


def render_alerts_history():
    sim = get_simulator()
    sim.update()

    st.markdown(page_header("Alerts & History", icon="history"), unsafe_allow_html=True)

    # ── Database status indicator ────────────────────────────────────────────
    if db.is_available():
        st.markdown(
            '<p class="dim" style="font-size:0.78rem;">Connected to Supabase — alerts and audit trail persist across sessions.</p>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            '<p class="dim" style="font-size:0.78rem;">Offline mode — data is in-memory only. '
            'Add Supabase credentials to .streamlit/secrets.toml (or .env locally) for persistent storage.</p>',
            unsafe_allow_html=True,
        )

    alerts = sim.alerts
    if not alerts:
        st.info("No alerts recorded yet. Use the Quick Actions in the sidebar to trigger scenarios.")
        return

    # ── Active alerts (top) ─────────────────────────────────────────────────
    active = [a for a in alerts if not a.cleared]
    if active:
        st.markdown(section_header("Active Alerts", "bell"), unsafe_allow_html=True)
        for a in active:
            zone = ZONE_MAP[a.zone_id]
            ack_badge = "✓ Acknowledged" if a.acknowledged else "⚠ Unacknowledged"
            st.markdown(
                f"""<div class="alert-banner {a.level}">
                <p class="alert-title">{a.level.upper()} — {zone.name} ({a.zone_id})</p>
                <p class="alert-reason">{a.reason}</p>
                <p class="alert-meta">Triggered {a.triggered_at.strftime('%Y-%m-%d %H:%M:%S')} · {ack_badge}
                {" · Acked by " + a.acknowledged_by + " at " + a.acknowledged_at.strftime('%H:%M:%S') if a.acknowledged else ""}</p>
                </div>""",
                unsafe_allow_html=True,
            )
            if not a.acknowledged:
                if st.button(f"Acknowledge {a.alert_id}", icon=":material/task_alt:",
                             key=f"ack_{a.alert_id}"):
                    sim.acknowledge_alert(a.alert_id, user=st.session_state.username or "operator")
                    db.save_alert(a)
                    log_action("acknowledge", zone_id=a.zone_id, alert_id=a.alert_id)
                    st.rerun()

    # ── Full history table ──────────────────────────────────────────────────
    st.markdown(section_header("Alert History Log", "bar-chart"), unsafe_allow_html=True)
    rows = []
    for a in reversed(alerts):
        zone = ZONE_MAP[a.zone_id]
        rows.append({
            "Alert ID": a.alert_id,
            "Zone": f"{a.zone_id} — {zone.name}",
            "Level": a.level,
            "Reason": a.reason,
            "Triggered": a.triggered_at.strftime("%Y-%m-%d %H:%M:%S"),
            "Acknowledged": "Yes" if a.acknowledged else "No",
            "Acked By": a.acknowledged_by or "—",
            "Cleared": "Yes" if a.cleared else "No",
            "Cleared At": a.cleared_at.strftime("%H:%M:%S") if a.cleared_at else "—",
        })
    df = pd.DataFrame(rows)
    st.dataframe(df, hide_index=True, height=400)

    # ── Export ──────────────────────────────────────────────────────────────
    st.markdown(section_header("Export", "refresh"), unsafe_allow_html=True)
    col1, col2, col3 = st.columns(3)
    with col1:
        csv = df.to_csv(index=False).encode()
        st.download_button("Download CSV", csv, "alert_history.csv", "text/csv",
                           icon=":material/download:", width="stretch")
    with col2:
        import json
        data = []
        for a in alerts:
            data.append({
                "alert_id": a.alert_id,
                "zone_id": a.zone_id,
                "level": a.level,
                "reason": a.reason,
                "triggered_at": a.triggered_at.isoformat(),
                "acknowledged": a.acknowledged,
                "acknowledged_by": a.acknowledged_by,
                "cleared": a.cleared,
            })
        json_str = json.dumps(data, indent=2, default=str)
        st.download_button("Download JSON", json_str, "alert_history.json", "application/json",
                           icon=":material/download:", width="stretch")
    with col3:
        audit = db.fetch_audit_log(limit=50) if db.is_available() else []
        pdf_bytes = generate_incident_report(alerts, snapshot=st.session_state.get("last_snapshot"), audit_entries=audit)
        st.download_button(
            "Download PDF Report",
            pdf_bytes,
            f"incident_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
            "application/pdf",
            icon=":material/download:",
            width="stretch",
        )

    # ── Audit trail ─────────────────────────────────────────────────────────
    if db.is_available():
        st.markdown(section_header("Operator Audit Trail", "history"), unsafe_allow_html=True)
        audit = db.fetch_audit_log(limit=50)
        if audit:
            audit_rows = []
            for entry in audit:
                ts = entry.get("created_at", "—")
                if isinstance(ts, str):
                    ts = ts[:19].replace("T", " ")
                audit_rows.append({
                    "Timestamp": ts,
                    "User": entry.get("username", "—"),
                    "Action": entry.get("action", "—"),
                    "Zone": entry.get("zone_id") or "—",
                    "Alert ID": entry.get("alert_id") or "—",
                })
            st.dataframe(pd.DataFrame(audit_rows), hide_index=True, height=300)
        else:
            st.info("No audit entries yet. Operator actions (acknowledge, trigger scenarios, etc.) will appear here.")
