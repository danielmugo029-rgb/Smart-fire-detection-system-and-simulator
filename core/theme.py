"""
Greenwood Fire Safety — dark operations-centre theme for Streamlit.

Provides:
  * THEME_CSS      — global stylesheet, injected once at app start.
  * icon_svg()     — small inline, colour-coded SVG icons (no external files).
  * page_header()  — consistent page title block.
  * section_header() — consistent section title block.
  * floor_plan_svg() — live SVG floor plan with per-zone status overlay.
"""
from __future__ import annotations

import html

# ── Icon library (Lucide-style, 24×24, stroke based) ─────────────────────────
_ICON_PATHS: dict[str, str] = {
    "flame": '<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 2.5Z"/>',
    "thermometer": '<path d="M14 4v10.54a4 4 0 1 1-4 0V4a2 2 0 0 1 4 0Z"/>',
    "wind": '<path d="M12.8 19.6A2 2 0 1 0 14 16H2"/><path d="M17.5 8a2.5 2.5 0 1 1 2 4H2"/><path d="M9.8 4.4A2 2 0 1 1 11 8H2"/>',
    "droplet": '<path d="M12 22a7 7 0 0 0 7-7c0-2-1-3.9-3-5.5s-3.5-4-4-6.5c-.5 2.5-2 4.9-4 6.5C6 11.1 5 13 5 15a7 7 0 0 0 7 7Z"/>',
    "alert-triangle": '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
    "bell": '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/>',
    "shield-check": '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1Z"/><path d="m9 12 2 2 4-4"/>',
    "zap": '<path d="M4 14a1 1 0 0 1-.78-1.63l9.9-10.2a.5.5 0 0 1 .86.46l-1.92 6.02A1 1 0 0 0 13 10h7a1 1 0 0 1 .78 1.63l-9.9 10.2a.5.5 0 0 1-.86-.46l1.92-6.02A1 1 0 0 0 11 14z"/>',
    "utensils": '<path d="M3 2v7c0 1.1.9 2 2 2h4a2 2 0 0 0 2-2V2"/><path d="M7 2v20"/><path d="M21 15V2a5 5 0 0 0-5 5v6c0 1.1.9 2 2 2h3Zm0 0v7"/>',
    "check-circle": '<path d="M21.8 10A10 10 0 1 1 17 3.3"/><path d="m9 11 3 3L22 4"/>',
    "log-out": '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="m16 17 5-5-5-5"/><path d="M21 12H9"/>',
    "log-in": '<path d="M15 3h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4"/><path d="m10 17 5-5-5-5"/><path d="M15 12H3"/>',
    "pause": '<rect x="6" y="4" width="4" height="16" rx="1"/><rect x="14" y="4" width="4" height="16" rx="1"/>',
    "play": '<path d="M6 3.5v17a1 1 0 0 0 1.5.87l14-8.5a1 1 0 0 0 0-1.74l-14-8.5A1 1 0 0 0 6 3.5Z"/>',
    "volume-x": '<path d="M11 5 6 9H2v6h4l5 4z"/><path d="m22 9-6 6"/><path d="m16 9 6 6"/>',
    "activity": '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
    "bar-chart": '<path d="M3 3v16a2 2 0 0 0 2 2h16"/><path d="M18 17V9"/><path d="M13 17V5"/><path d="M8 17v-3"/>',
    "settings": '<path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/>',
    "info": '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/>',
    "radio": '<path d="M4.9 19.1C1 15.2 1 8.8 4.9 4.9"/><path d="M7.8 16.2c-2.3-2.3-2.3-6.1 0-8.5"/><circle cx="12" cy="12" r="2"/><path d="M16.2 7.8c2.3 2.3 2.3 6.1 0 8.5"/><path d="M19.1 4.9C23 8.8 23 15.1 19.1 19"/>',
    "history": '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l4 2"/>',
    "gauge": '<path d="m12 14 4-4"/><path d="M3.34 19a10 10 0 1 1 17.32 0"/>',
    "layout-dashboard": '<rect width="7" height="9" x="3" y="3" rx="1"/><rect width="7" height="5" x="14" y="3" rx="1"/><rect width="7" height="9" x="14" y="12" rx="1"/><rect width="7" height="5" x="3" y="16" rx="1"/>',
    "refresh": '<path d="M3 12a9 9 0 1 1 3 6.7L3 16"/><path d="M3 21v-5h5"/>',
    "volume-off": '<path d="M11 5 6 9H2v6h4l5 4z"/><path d="m22 9-6 6"/><path d="m16 9 6 6"/>',
    "map": '<path d="M14.106 5.553a2 2 0 0 0 1.788 0l3.659-1.83A1 1 0 0 1 21 4.619v12.764a1 1 0 0 1-.553.894l-4.553 2.277a2 2 0 0 1-1.788 0l-4.212-2.106a2 2 0 0 0-1.788 0l-3.659 1.83A1 1 0 0 1 3 19.381V6.618a1 1 0 0 1 .553-.894l4.553-2.277a2 2 0 0 1 1.788 0z"/>',
    "square-stack": '<path d="M4 10c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h4c1.1 0 2 .9 2 2"/><path d="M10 16c-1.1 0-2-.9-2-2v-4c0-1.1.9-2 2-2h4c1.1 0 2 .9 2 2"/><rect width="8" height="8" x="14" y="14" rx="2"/>',
}

# Semantic colour presets so a given icon always reads the same way.
ICON_COLORS: dict[str, str] = {
    "flame": "var(--amber)",
    "zap": "var(--red)",
    "alert-triangle": "var(--amber)",
    "bell": "var(--amber)",
    "shield-check": "var(--green)",
    "check-circle": "var(--green)",
    "thermometer": "var(--amber)",
    "wind": "var(--blue)",
    "droplet": "var(--blue)",
    "activity": "var(--blue)",
    "bar-chart": "var(--blue)",
    "radio": "var(--green)",
    "utensils": "var(--amber)",
}


def icon_svg(name: str, size: int = 18, color: str | None = None,
             stroke_width: float = 2.0, extra_style: str = "") -> str:
    """Return an inline SVG icon. `color` defaults to the icon's semantic preset."""
    path = _ICON_PATHS.get(name, _ICON_PATHS["info"])
    stroke = color or ICON_COLORS.get(name, "currentColor")
    return (
        f'<svg class="ico" xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 24 24" fill="none" stroke="{stroke}" stroke-width="{stroke_width}" '
        f'stroke-linecap="round" stroke-linejoin="round" '
        f'style="flex:0 0 auto;{extra_style}">{path}</svg>'
    )


def page_header(title: str, subtitle: str = "", icon: str = "flame",
                color: str | None = None) -> str:
    """Consistent page title block: coloured icon + title + optional subtitle."""
    sub = f'<p class="page-sub mono">{html.escape(subtitle)}</p>' if subtitle else ""
    return (
        '<div class="page-head">'
        f'<span class="page-ico">{icon_svg(icon, 24, color)}</span>'
        f'<div class="page-head-text"><h1 class="page-title">{html.escape(title)}</h1>{sub}</div>'
        "</div>"
    )


def section_header(title: str, icon: str = "info", color: str | None = None) -> str:
    """Consistent section title block: small coloured icon + title."""
    return (
        '<div class="section-head">'
        f'<span class="section-ico">{icon_svg(icon, 16, color)}</span>'
        f'<h3 class="section-title">{html.escape(title)}</h3>'
        "</div>"
    )


THEME_CSS = """
<style>
/* ── design tokens ───────────────────────────────────────────────────────── */
:root {
  /* palette */
  --bg: #0b0f14;
  --bg-elev: #141b24;
  --bg-elev2: #1c2531;
  --border: #243041;
  --border-soft: #1b2533;
  --text: #e6edf3;
  --text-dim: #8b949e;
  --text-mute: #6e7681;
  --green: #2ea043;  --green-bg: rgba(46,160,67,0.12);
  --amber: #d29922;  --amber-bg: rgba(210,153,34,0.12);
  --red:   #f85149;  --red-bg:   rgba(248,81,73,0.12);
  --blue:  #388bfd;  --blue-bg:  rgba(56,139,253,0.12);

  /* 4px spacing scale */
  --s1: 4px;  --s2: 8px;  --s3: 12px; --s4: 16px;
  --s5: 24px; --s6: 32px; --s7: 48px;

  /* radii */
  --r-sm: 6px; --r-md: 10px; --r-lg: 14px; --r-pill: 999px;

  /* type */
  --mono: 'JetBrains Mono', 'SFMono-Regular', 'SF Mono', Menlo, Consolas, monospace;
}

/* ── Streamlit chrome reset ──────────────────────────────────────────────── */
/* Hide only the toolbar/menu — NOT the whole header, so the sidebar
   expand/collapse control stays reachable after collapsing the sidebar. */
#MainMenu,
footer,
[data-testid="stDecoration"],
[data-testid="stStatusWidget"],
[data-testid="stAppDeployButton"] { display: none !important; }

header[data-testid="stHeader"] {
  background: transparent;
  box-shadow: none;
}
/* The expand/collapse control lives inside stToolbar; keep it in layout. */
[data-testid="stSidebarCollapsedControl"],
[data-testid="stExpandSidebarButton"] { visibility: visible !important; }

.stApp { background: var(--bg); }

/* tighter, centred content column — removes the dead space at the top */
.block-container,
[data-testid="stAppViewBlockContainer"] {
  padding-top: 2rem;
  padding-bottom: 2.5rem;
  max-width: 1180px;
}

/* ── typography ──────────────────────────────────────────────────────────── */
.stApp, .stApp p, .stApp span, .stApp li { color: var(--text); }
.stApp h1, .stApp h2, .stApp h3, .stApp h4 { color: var(--text); font-weight: 700; letter-spacing: -0.01em; }
.stMarkdown p { line-height: 1.55; }
.mono, code, kbd { font-family: var(--mono); }
.dim { color: var(--text-dim); }
.section-gap { margin-top: var(--s5); }

/* inline icon alignment */
.ico { display: inline-block; vertical-align: -0.18em; }

/* ── page / section headings ─────────────────────────────────────────────── */
.page-head {
  display: flex; align-items: center; gap: var(--s3);
  padding-bottom: var(--s3); margin-bottom: var(--s6);
  border-bottom: 1px solid var(--border-soft);
}
.page-ico {
  display: inline-flex; align-items: center; justify-content: center;
  width: 40px; height: 40px; border-radius: var(--r-md);
  background: var(--bg-elev); border: 1px solid var(--border);
}
.page-title { margin: 0; font-size: 1.35rem; line-height: 1.2; }
.page-sub { margin: 2px 0 0; font-size: 0.78rem; color: var(--text-mute); }

.section-head { display: flex; align-items: center; gap: var(--s2); margin: var(--s5) 0 var(--s3); }
.section-head .section-ico { display: inline-flex; }
.section-title { margin: 0; font-size: 1.02rem; font-weight: 700; }

/* ── sidebar ─────────────────────────────────────────────────────────────── */
section[data-testid="stSidebar"] {
  background: var(--bg-elev);
  border-right: 1px solid var(--border);
}
section[data-testid="stSidebar"] .block-container { padding-top: 1.25rem; }

.side-brand {
  display: flex; align-items: center; gap: var(--s2);
  font-size: 0.98rem; font-weight: 700; margin-bottom: 2px;
}
.side-user { margin: 0 0 var(--s2); font-size: 0.72rem; color: var(--text-mute); }
.side-label {
  margin: var(--s5) 0 var(--s2); font-size: 0.68rem; font-weight: 700;
  text-transform: uppercase; letter-spacing: 0.09em; color: var(--text-mute);
}
.side-foot { margin-top: var(--s5); font-size: 0.68rem; color: var(--text-mute); text-align: center; }

/* sidebar nav (radio) reads as a proper nav list */
section[data-testid="stSidebar"] [role="radiogroup"] { gap: 2px; }
section[data-testid="stSidebar"] [role="radiogroup"] label {
  padding: 6px 8px; border-radius: var(--r-sm); transition: background 0.15s;
}
section[data-testid="stSidebar"] [role="radiogroup"] label:hover { background: var(--bg-elev2); }

/* ── KPI cards ───────────────────────────────────────────────────────────── */
.kpi-grid { display: flex; gap: var(--s3); flex-wrap: wrap; margin: var(--s2) 0 var(--s5); }
.kpi-card {
  flex: 1 1 160px;
  background: var(--bg-elev); border: 1px solid var(--border);
  border-radius: var(--r-md); padding: var(--s4) var(--s4);
  transition: border-color 0.25s, transform 0.15s;
}
.kpi-card:hover { border-color: var(--text-mute); transform: translateY(-2px); }
.kpi-label {
  display: flex; align-items: center; gap: 6px;
  font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.08em;
  color: var(--text-dim); margin: 0 0 var(--s2);
}
.kpi-ico { display: inline-flex; }
.kpi-value {
  font-size: 1.8rem; font-weight: 700; line-height: 1.1;
  font-variant-numeric: tabular-nums;
}
.kpi-sub { font-size: 0.76rem; color: var(--text-mute); margin: var(--s1) 0 0; }
.kpi-card.green .kpi-value { color: var(--green); }
.kpi-card.amber .kpi-value { color: var(--amber); }
.kpi-card.red .kpi-value { color: var(--red); }
.kpi-card.blue .kpi-value { color: var(--blue); }

/* ── status badges ───────────────────────────────────────────────────────── */
.badge {
  display: inline-flex; align-items: center; gap: 6px;
  padding: 3px 10px; border-radius: var(--r-pill);
  font-size: 0.7rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.06em;
  white-space: nowrap;
}
.badge.normal   { background: var(--green-bg); color: var(--green); }
.badge.warning  { background: var(--amber-bg); color: var(--amber); }
.badge.critical { background: var(--red-bg);   color: var(--red); }
.badge.fault    { background: var(--red-bg);   color: var(--red); border: 1px solid var(--red); }
.badge-dot { width: 6px; height: 6px; border-radius: 50%; background: currentColor; }
.badge.critical .badge-dot { animation: pulse 1s infinite; }
@keyframes pulse { 0%,100% { opacity: 1; } 50% { opacity: 0.3; } }

/* ── floor plan ──────────────────────────────────────────────────────────── */
.floorplan-wrap {
  background: var(--bg-elev); border: 1px solid var(--border);
  border-radius: var(--r-md); padding: var(--s4); overflow-x: auto;
}
.floorplan-svg { display: block; margin: 0 auto; }
.floorplan-svg .zone-rect { transition: fill 0.6s ease, stroke 0.3s ease; stroke-width: 1.5; }
.floorplan-svg .zone-label { font-size: 10px; fill: var(--text-dim); font-family: var(--mono); letter-spacing: 0.04em; }
.floorplan-svg .zone-name  { font-size: 9px;  fill: var(--text); font-family: sans-serif; }
.floorplan-svg .zone-temp  { font-size: 13px; fill: var(--text); font-weight: 700; font-family: var(--mono); }
.floorplan-svg .floor-title {
  font-size: 9.5px; font-weight: 700; fill: var(--text-mute);
  font-family: sans-serif; letter-spacing: 0.16em;
}
.floorplan-svg .floor-rule { stroke: var(--border); stroke-width: 1; }

/* ── alert banner ────────────────────────────────────────────────────────── */
.alert-banner {
  border-radius: var(--r-md); padding: var(--s3) var(--s4);
  margin: var(--s2) 0 var(--s3); border: 1px solid;
  animation: slideIn 0.3s ease;
}
.alert-banner.critical { background: var(--red-bg);   border-color: var(--red); }
.alert-banner.warning  { background: var(--amber-bg); border-color: var(--amber); }
.alert-banner.fault    { background: var(--red-bg);   border-color: var(--red); border-style: dashed; }
.alert-banner .alert-title { font-weight: 700; font-size: 0.98rem; margin: 0 0 var(--s1); }
.alert-banner.critical .alert-title { color: var(--red); }
.alert-banner.warning .alert-title  { color: var(--amber); }
.alert-banner.fault .alert-title    { color: var(--red); }
.alert-banner .alert-reason { font-size: 0.82rem; color: var(--text-dim); margin: 0; font-family: var(--mono); }
.alert-banner .alert-meta { font-size: 0.72rem; color: var(--text-mute); margin: var(--s2) 0 0; }
@keyframes slideIn { from { opacity: 0; transform: translateY(-8px); } to { opacity: 1; transform: translateY(0); } }

/* ── global critical banner (shown on every page while a fire alarm is live) ── */
.critical-banner {
  display: flex; align-items: center; gap: var(--s3);
  background: linear-gradient(90deg, rgba(248,81,73,0.20), rgba(248,81,73,0.05));
  border: 1px solid var(--red); border-radius: var(--r-md);
  padding: var(--s3) var(--s4); margin-bottom: var(--s4);
  animation: slideIn 0.3s ease;
}
.critical-banner .cb-ico { display: inline-flex; flex: 0 0 auto; }
.critical-banner .cb-body { min-width: 0; }
.critical-banner .cb-title {
  margin: 0; font-weight: 800; font-size: 0.9rem; letter-spacing: 0.05em;
  text-transform: uppercase; color: var(--red);
}
.critical-banner .cb-sub { margin: 2px 0 0; font-size: 0.78rem; color: var(--text-dim); }

/* ── role badge ──────────────────────────────────────────────────────────── */
.role-badge {
  display: inline-flex; align-items: center; gap: 5px;
  padding: 2px 9px; border-radius: var(--r-pill);
  font-size: 0.64rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.08em;
  border: 1px solid var(--border);
}
.role-badge.viewer   { color: var(--text-dim); background: var(--bg-elev2); }
.role-badge.operator { color: var(--blue); background: var(--blue-bg); border-color: var(--blue); }
.role-badge.admin    { color: var(--amber); background: var(--amber-bg); border-color: var(--amber); }

/* ── zone cards ──────────────────────────────────────────────────────────── */
.zone-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: var(--s3); }
.zone-card {
  background: var(--bg-elev); border: 1px solid var(--border);
  border-left: 3px solid var(--text-mute);
  border-radius: var(--r-md); padding: var(--s3) var(--s4);
  transition: border-color 0.25s, box-shadow 0.25s;
}
.zone-card.normal   { border-left-color: var(--green); }
.zone-card.warning  { border-left-color: var(--amber); }
.zone-card.critical { border-left-color: var(--red); box-shadow: 0 0 12px rgba(248,81,73,0.15); }
.zone-card.fault    { border-left-color: var(--red); }
.zone-card .zone-head { display: flex; justify-content: space-between; align-items: flex-start; gap: var(--s2); margin-bottom: var(--s2); }
.zone-card .zone-title { font-weight: 700; font-size: 0.9rem; }
.zone-card .zone-id { font-size: 0.68rem; color: var(--text-mute); font-family: var(--mono); }
.zone-card .metric-row {
  display: flex; justify-content: space-between; font-size: 0.8rem;
  padding: var(--s1) 0; border-bottom: 1px solid var(--border-soft);
}
.zone-card .metric-row:last-child { border-bottom: none; }
.zone-card .metric-label { color: var(--text-dim); display: inline-flex; align-items: center; gap: 6px; }
.zone-card .metric-val { font-family: var(--mono); font-weight: 600; }
.zone-card .metric-val.warn { color: var(--amber); }
.zone-card .metric-val.crit { color: var(--red); }

/* ── buttons ─────────────────────────────────────────────────────────────── */
.stButton > button, .stDownloadButton > button {
  background: var(--bg-elev2); border: 1px solid var(--border); color: var(--text);
  border-radius: 8px; font-weight: 600; transition: background 0.15s, border-color 0.15s;
}
.stButton > button:hover, .stDownloadButton > button:hover {
  border-color: var(--blue); background: var(--blue-bg);
}
.stButton > button[kind="primary"] {
  background: var(--amber); border-color: var(--amber); color: #1a1400;
}
.stButton > button[kind="primary"]:hover { filter: brightness(1.08); background: var(--amber); }
.stButton > button:focus-visible, .stDownloadButton > button:focus-visible,
a:focus-visible, [role="radio"]:focus-visible {
  outline: 2px solid var(--blue); outline-offset: 2px;
}

/* semantic icon colours on action buttons */
.stButton > button [data-testid="stIconMaterial"] { color: var(--text-dim); }
.st-key-act_lab_fire [data-testid="stIconMaterial"],
.st-key-act_kitchen  [data-testid="stIconMaterial"],
.st-key-act_fault [data-testid="stIconMaterial"],
.st-key-set_lab_fire [data-testid="stIconMaterial"],
.st-key-set_kitchen  [data-testid="stIconMaterial"],
.st-key-set_elec     [data-testid="stIconMaterial"],
.st-key-set_fault    [data-testid="stIconMaterial"] { color: var(--amber); }
.st-key-act_flash [data-testid="stIconMaterial"],
.st-key-set_flash [data-testid="stIconMaterial"],
.st-key-set_flash_hall [data-testid="stIconMaterial"] { color: var(--red); }
.st-key-act_clear [data-testid="stIconMaterial"],
.st-key-set_reset [data-testid="stIconMaterial"] { color: var(--green); }
.st-key-act_silence [data-testid="stIconMaterial"] { color: var(--blue); }

/* ── divider ─────────────────────────────────────────────────────────────── */
hr { border: none; border-top: 1px solid var(--border-soft); margin: var(--s5) 0; }

/* ── login / landing ─────────────────────────────────────────────────────── */
.st-key-login_card {
  max-width: 430px;
  margin: 3vh auto 0;
  background: var(--bg-elev);
  border-radius: var(--r-lg);
  padding: var(--s6) var(--s6) var(--s5);
}
.login-head { text-align: center; margin-bottom: var(--s5); }
.login-brand { display: inline-flex; margin-bottom: var(--s2); }
.login-head h1 { font-size: 1.35rem; margin: 0 0 var(--s1); }
.login-sub { color: var(--text-dim); font-size: 0.85rem; margin: 0; }
.login-sep { margin: var(--s5) 0 var(--s2); font-size: 0.72rem; text-transform: uppercase;
  letter-spacing: 0.09em; color: var(--text-mute); }
.login-foot { text-align: center; color: var(--text-mute); font-size: 0.74rem; margin-top: var(--s5); }

/* ── reasoning trace ─────────────────────────────────────────────────────── */
.reason-trace {
  background: var(--bg-elev2); border-radius: 8px; padding: var(--s3) var(--s4);
  font-family: var(--mono); font-size: 0.8rem; color: var(--text-dim);
  border-left: 3px solid var(--blue);
}

/* ── list rows (zones / features / config) ───────────────────────────────── */
.row-list { display: flex; flex-direction: column; }
.row-item {
  display: flex; justify-content: space-between; align-items: center; gap: var(--s3);
  padding: var(--s2) 0; border-bottom: 1px solid var(--border-soft);
}
.row-item .row-id { font-family: var(--mono); font-size: 0.72rem; color: var(--text-mute); }
.row-item .row-name { font-size: 0.86rem; }
.row-item .row-meta { font-size: 0.76rem; color: var(--text-dim); text-align: right; }

/* ── motion accessibility ────────────────────────────────────────────────── */
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation-duration: 0.001ms !important; transition-duration: 0.001ms !important; }
}
</style>
"""


# ── Live floor plan ──────────────────────────────────────────────────────────
_STATUS_FILL = {
    "normal":   ("#10251a", "#2ea043"),
    "warning":  ("#2a2109", "#d29922"),
    "critical": ("#2a0e0e", "#f85149"),
    "fault":    ("#2a0e0e", "#f85149"),
}


def floor_plan_svg(zone_data: dict) -> str:
    """
    Render an SVG floor plan with live per-zone status colouring.

    zone_data: { zone_id: {status, temperature, name} }
    """
    from core.simulator import ZONE_MAP

    zones = []
    for zid, info in zone_data.items():
        spec = ZONE_MAP.get(zid)
        if spec is None:
            continue
        x, y, w, h = spec.rect
        fill, stroke = _STATUS_FILL.get(info.get("status", "normal"), _STATUS_FILL["normal"])
        temp = info.get("temperature", 0.0)
        dash = ' stroke-dasharray="5 3"' if info.get("status") == "fault" else ""
        zones.append(
            f'<g class="zone" data-zone="{zid}">'
            f'<rect class="zone-rect" x="{x}" y="{y}" width="{w}" height="{h}" rx="6" '
            f'fill="{fill}" stroke="{stroke}"{dash}/>'
            f'<text class="zone-label" x="{x + 10}" y="{y + 19}">{html.escape(zid)}</text>'
            f'<text class="zone-name" x="{x + 10}" y="{y + 34}">{html.escape(spec.name)}</text>'
            f'<text class="zone-temp" x="{x + w - 10}" y="{y + h - 10}" text-anchor="end">{temp:.1f}&#176;</text>'
            f'</g>'
        )

    zones_str = "".join(zones)
    return (
        '<svg class="floorplan-svg" viewBox="0 0 620 292" width="100%" '
        'role="img" aria-label="Live fire-safety floor plan" style="max-width:620px;">'
        # Ground floor header
        '<text class="floor-title" x="18" y="22">GROUND FLOOR</text>'
        '<line class="floor-rule" x1="18" y1="30" x2="602" y2="30"/>'
        # 1st floor header
        '<text class="floor-title" x="18" y="204">1ST FLOOR</text>'
        '<line class="floor-rule" x1="18" y1="212" x2="602" y2="212"/>'
        f"{zones_str}"
        "</svg>"
    )
