"""
PDF incident report generator — exports a formatted incident report
with timeline, peak readings, zone summary, and acknowledgement log.
Uses fpdf2.
"""
from __future__ import annotations

import io
import textwrap
import unicodedata
from datetime import datetime

from fpdf import FPDF

from core.simulator import ZONES, ZONE_MAP, AlertRecord


BLACK = (20, 24, 30)
INK = (45, 52, 60)
HEADER_FILL = (235, 239, 244)
GREEN = (46, 160, 67)
AMBER = (210, 153, 34)
RED = (248, 81, 73)
_PDF_TRANSLATION = str.maketrans({
    "≥": ">=",
    "≤": "<=",
    "≠": "!=",
    "–": "-",
    "—": "-",
    "−": "-",
    "“": '"',
    "”": '"',
    "‘": "'",
    "’": "'",
    "·": "-",
})


def _pdf_text(value) -> str:
    """Normalize dynamic text for FPDF's built-in Latin-1 fonts."""
    text = str(value).translate(_PDF_TRANSLATION)
    text = unicodedata.normalize("NFKD", text)
    return text.encode("latin-1", errors="replace").decode("latin-1")


class ReportPDF(FPDF):
    def header(self):
        self.set_fill_color(*HEADER_FILL)
        self.rect(0, 0, 210, 30, "F")
        self.set_text_color(*BLACK)
        self.set_font("Helvetica", "B", 16)
        self.cell(0, 12, "FIRE SAFETY INCIDENT REPORT", ln=True, align="C")
        self.set_text_color(*INK)
        self.set_font("Helvetica", "", 9)
        self.cell(0, 6, "Greenwood Secondary School - Main Academic Block", ln=True, align="C")
        self.ln(8)

    def footer(self):
        self.set_y(-15)
        self.set_text_color(*INK)
        self.set_font("Helvetica", "", 8)
        self.cell(0, 10, f"Generated {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} - Page {self.page_no()}", align="C")


def _level_color(level: str):
    return {"critical": RED, "warning": AMBER, "fault": RED, "normal": GREEN}.get(level, BLACK)


def generate_incident_report(alerts: list[AlertRecord], snapshot: dict = None,
                             audit_entries: list[dict] = None) -> bytes:
    """Generate a PDF incident report. Returns PDF as bytes."""
    pdf = ReportPDF()
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.add_page()
    pdf.set_text_color(*BLACK)

    # ── Summary ──────────────────────────────────────────────────────────────
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(*BLACK)
    pdf.cell(0, 8, "1. Incident Summary", ln=True)
    pdf.ln(2)

    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(*INK)
    total = len(alerts)
    critical = sum(1 for a in alerts if a.level == "critical")
    warning = sum(1 for a in alerts if a.level == "warning")
    fault = sum(1 for a in alerts if a.level == "fault")
    acked = sum(1 for a in alerts if a.acknowledged)
    sys_status = _pdf_text(snapshot.get("system_status", "-") if snapshot else "-")

    pdf.set_text_color(*BLACK)
    pdf.cell(60, 7, "Total alerts:", border=0)
    pdf.cell(0, 7, str(total), ln=True)
    pdf.cell(60, 7, "Critical:", border=0)
    pdf.set_text_color(*BLACK)
    pdf.cell(0, 7, str(critical), ln=True)
    pdf.set_text_color(*BLACK)
    pdf.cell(60, 7, "Warnings:", border=0)
    pdf.set_text_color(*BLACK)
    pdf.cell(0, 7, str(warning), ln=True)
    pdf.set_text_color(*BLACK)
    pdf.cell(60, 7, "Sensor faults:", border=0)
    pdf.cell(0, 7, str(fault), ln=True)
    pdf.cell(60, 7, "Acknowledged:", border=0)
    pdf.cell(0, 7, f"{acked} / {total}", ln=True)
    pdf.cell(60, 7, "System status:", border=0)
    pdf.cell(0, 7, sys_status, ln=True)

    pdf.ln(6)

    # ── Alert timeline ───────────────────────────────────────────────────────
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(*BLACK)
    pdf.cell(0, 8, "2. Alert Timeline", ln=True)
    pdf.ln(2)

    pdf.set_font("Helvetica", "B", 8)
    pdf.set_fill_color(*HEADER_FILL)
    pdf.set_text_color(*BLACK)
    pdf.cell(35, 7, "Triggered", 1, 0, "C", True)
    pdf.cell(20, 7, "Zone", 1, 0, "C", True)
    pdf.cell(22, 7, "Level", 1, 0, "C", True)
    pdf.cell(75, 7, "Reason", 1, 0, "C", True)
    pdf.cell(18, 7, "Acked", 1, 1, "C", True)

    pdf.set_font("Helvetica", "", 8)
    for a in sorted(alerts, key=lambda x: x.triggered_at):
        reason = _pdf_text(a.reason)
        wrapped_reason = textwrap.wrap(reason, width=43, break_long_words=True) or ["-"]
        row_height = max(7, 4 * len(wrapped_reason) + 2)
        pdf.set_text_color(*BLACK)
        pdf.cell(35, row_height, a.triggered_at.strftime("%Y-%m-%d %H:%M"), 1, 0, "C")
        pdf.cell(20, row_height, a.zone_id, 1, 0, "C")
        r, g, b = _level_color(a.level)
        pdf.set_fill_color(r, g, b)
        pdf.set_text_color(*BLACK)
        pdf.cell(22, row_height, a.level.upper(), 1, 0, "C", True)
        reason_x, row_y = pdf.get_x(), pdf.get_y()
        pdf.rect(reason_x, row_y, 75, row_height)
        pdf.set_xy(reason_x + 1.5, row_y + 1)
        pdf.set_text_color(*BLACK)
        pdf.multi_cell(72, 4, "\n".join(wrapped_reason), border=0)
        pdf.set_xy(reason_x + 75, row_y)
        pdf.cell(18, row_height, "Yes" if a.acknowledged else "No", 1, 1, "C")

    pdf.ln(6)

    # ── Zone status snapshot ─────────────────────────────────────────────────
    if snapshot and "zones" in snapshot:
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_text_color(*BLACK)
        pdf.cell(0, 8, "3. Zone Status at Report Time", ln=True)
        pdf.ln(2)

        pdf.set_font("Helvetica", "B", 8)
        pdf.set_fill_color(*HEADER_FILL)
        pdf.set_text_color(*BLACK)
        pdf.cell(20, 7, "Zone", 1, 0, "C", True)
        pdf.cell(60, 7, "Name", 1, 0, "C", True)
        pdf.cell(22, 7, "Temp (C)", 1, 0, "C", True)
        pdf.cell(22, 7, "Smoke", 1, 0, "C", True)
        pdf.cell(22, 7, "Gas", 1, 0, "C", True)
        pdf.cell(24, 7, "Status", 1, 1, "C", True)

        pdf.set_font("Helvetica", "", 8)
        for spec in ZONES:
            z = snapshot["zones"].get(spec.zone_id, {})
            pdf.set_text_color(*BLACK)
            pdf.cell(20, 6, spec.zone_id, 1)
            pdf.cell(60, 6, _pdf_text(spec.name[:35]), 1)
            pdf.cell(22, 6, f"{z.get('temperature', 0):.1f}", 1, 0, "C")
            pdf.cell(22, 6, f"{z.get('smoke', 0):.1f}", 1, 0, "C")
            pdf.cell(22, 6, f"{z.get('gas', 0):.1f}", 1, 0, "C")
            r, g, b = _level_color(z.get("status", "normal"))
            pdf.set_fill_color(r, g, b)
            pdf.set_text_color(*BLACK)
            pdf.cell(24, 6, _pdf_text(z.get("status", "-")).upper(), 1, 1, "C", True)

        pdf.ln(6)

    # ── Audit log ────────────────────────────────────────────────────────────
    if audit_entries:
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_text_color(*BLACK)
        pdf.cell(0, 8, "4. Operator Action Log", ln=True)
        pdf.ln(2)

        pdf.set_font("Helvetica", "B", 8)
        pdf.set_fill_color(*HEADER_FILL)
        pdf.set_text_color(*BLACK)
        pdf.cell(40, 7, "Timestamp", 1, 0, "C", True)
        pdf.cell(30, 7, "User", 1, 0, "C", True)
        pdf.cell(35, 7, "Action", 1, 0, "C", True)
        pdf.cell(25, 7, "Zone", 1, 0, "C", True)
        pdf.cell(40, 7, "Details", 1, 1, "C", True)

        pdf.set_font("Helvetica", "", 8)
        for entry in audit_entries:
            pdf.set_text_color(*BLACK)
            ts = entry.get("created_at", "-")
            if isinstance(ts, str):
                ts = ts[:19].replace("T", " ")
            pdf.cell(40, 6, _pdf_text(ts), 1)
            pdf.cell(30, 6, _pdf_text(entry.get("username", "-")), 1)
            pdf.cell(35, 6, _pdf_text(entry.get("action", "-")), 1)
            pdf.cell(25, 6, _pdf_text(entry.get("zone_id") or "-"), 1)
            details = textwrap.shorten(_pdf_text(entry.get("details") or "-"), width=35)
            pdf.cell(40, 6, details, 1, 1)

    # ── Output ───────────────────────────────────────────────────────────────
    out = io.BytesIO()
    pdf.output(out)
    return out.getvalue()
