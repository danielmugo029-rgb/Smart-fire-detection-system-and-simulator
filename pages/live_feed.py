"""Live Feed page — simulated CCTV wall showing the current situation per zone."""
from __future__ import annotations

import streamlit as st

from core.session import get_simulator
from core.simulator import ZONES
from core.theme import icon_svg, page_header, section_header
from core import auth

# Centre-of-frame status caption per zone state.
_STATUS_TEXT = {
    "normal": "MONITORING",
    "warning": "ELEVATED",
    "critical": "FIRE DETECTED",
    "fault": "SIGNAL LOST",
}

_LIVEFEED_CSS = """
<style>
.lvfeed-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(310px,1fr)); gap:var(--s3); }

.cctv {
  background:var(--bg-elev); border:1px solid var(--border);
  border-left:3px solid var(--text-mute); border-radius:var(--r-md);
  overflow:hidden; transition:border-color .25s, box-shadow .25s;
}
.cctv.normal   { border-left-color:var(--green); }
.cctv.warning  { border-left-color:var(--amber); }
.cctv.critical { border-left-color:var(--red); box-shadow:0 0 14px rgba(248,81,73,.2); }
.cctv.fault    { border-left-color:var(--red); }

.cctv-screen {
  position:relative; aspect-ratio:16/9; overflow:hidden;
  background:radial-gradient(130% 100% at 50% 0%, #22303f 0%, #0d131a 68%, #06090d 100%);
}
.cctv.warning  .cctv-screen { background:radial-gradient(130% 100% at 50% 0%, #33290d 0%, #161006 70%, #07090c 100%); }
.cctv.critical .cctv-screen { background:radial-gradient(130% 100% at 50% 0%, #3a1518 0%, #1a0c0e 70%, #07090c 100%); }
.cctv.fault    .cctv-screen { background:radial-gradient(130% 100% at 50% 0%, #2a2f36 0%, #14181d 70%, #07090c 100%); }

/* scanlines */
.cctv-screen::before {
  content:""; position:absolute; inset:0; pointer-events:none; z-index:2;
  background:repeating-linear-gradient(0deg, rgba(0,0,0,.28) 0 1px, transparent 1px 3px);
  opacity:.5;
}
/* vignette */
.cctv-screen::after {
  content:""; position:absolute; inset:0; pointer-events:none; z-index:3;
  box-shadow:inset 0 0 60px 8px rgba(0,0,0,.7);
}
.cctv-sweep {
  position:absolute; left:0; right:0; height:26%; z-index:1;
  background:linear-gradient(180deg, rgba(120,190,255,0), rgba(120,190,255,.07), rgba(120,190,255,0));
  animation:cctvSweep 5s linear infinite;
}
@keyframes cctvSweep { from{ top:-28%; } to{ top:104%; } }
.cctv.fault .cctv-sweep { display:none; }
/* fault static */
.cctv.fault .cctv-screen::before {
  background:repeating-linear-gradient(0deg, rgba(255,255,255,.06) 0 2px, transparent 2px 4px);
  animation:cctvStatic .18s steps(2) infinite; opacity:.35;
}
@keyframes cctvStatic { from{ transform:translateY(0); } to{ transform:translateY(4px); } }

.cctv-hud {
  position:absolute; inset:0; z-index:4; display:flex; flex-direction:column;
  justify-content:space-between; padding:8px 10px;
}
.cctv-top, .cctv-bottom { display:flex; justify-content:space-between; align-items:center; gap:8px; }
.cctv-cam, .cctv-ts {
  font-family:var(--mono); font-size:.66rem; letter-spacing:.08em; color:#cfe0ef;
  background:rgba(0,0,0,.42); border:1px solid rgba(255,255,255,.08);
  padding:2px 6px; border-radius:4px;
}
.cctv-name { font-size:.72rem; color:#dfe9f2; text-shadow:0 1px 3px rgba(0,0,0,.9); }
.cctv-rec { display:inline-flex; align-items:center; gap:5px; font-family:var(--mono);
  font-size:.64rem; letter-spacing:.12em; color:#ffd7d4; }
.rec-dot { width:7px; height:7px; border-radius:50%; background:var(--red);
  box-shadow:0 0 8px var(--red); animation:recBlink 1.2s infinite; }
@keyframes recBlink { 0%,100%{opacity:1;} 50%{opacity:.15;} }

.cctv-mid { align-self:center; }
.cctv-chip {
  display:inline-block; font-family:var(--mono); font-size:.72rem; font-weight:700;
  letter-spacing:.16em; text-transform:uppercase; padding:5px 12px; border-radius:6px;
  background:rgba(0,0,0,.5); border:1px solid rgba(255,255,255,.18); color:#c9d4de;
}
.cctv-chip.warning  { color:var(--amber); border-color:var(--amber); }
.cctv-chip.critical { color:var(--red); border-color:var(--red); animation:pulse 1s infinite; }
.cctv-chip.fault    { color:var(--red); border-color:var(--red); }

.cctv-readout { display:grid; grid-template-columns:repeat(4,1fr); gap:1px; background:var(--border-soft); }
.cctv-m { background:var(--bg-elev); padding:6px 4px; text-align:center; }
.cctv-m span { display:block; font-size:.58rem; letter-spacing:.09em; color:var(--text-mute); text-transform:uppercase; }
.cctv-m b { font-family:var(--mono); font-size:.82rem; }
.cctv-m b.warn { color:var(--amber); }
.cctv-m b.crit { color:var(--red); }
</style>
"""


def _readout(label: str, value: str, cls: str = "") -> str:
    return f'<div class="cctv-m"><span>{label}</span><b class="{cls}">{value}</b></div>'


def _tile(spec, info: dict, clock: str) -> str:
    status = info["status"]
    status_text = _STATUS_TEXT.get(status, "MONITORING")
    if info["flame"]:
        status_text = "FLAME DETECTED"

    def cls(val, warn, crit):
        return "warn" if warn <= val < crit else "crit" if val >= crit else ""

    temp_cls = cls(info["temperature"], 40, 55)
    smoke_cls = cls(info["smoke"], 25, 60)
    gas_cls = cls(info["gas"], 30, 45)
    flame_txt = "DETECTED" if info["flame"] else "CLEAR"
    flame_cls = "crit" if info["flame"] else ""

    return f"""<div class="cctv {status}">
  <div class="cctv-screen">
    <div class="cctv-sweep"></div>
    <div class="cctv-hud">
      <div class="cctv-top">
        <span class="cctv-cam">CAM-{spec.zone_id}</span>
        <span class="cctv-rec"><span class="rec-dot"></span>REC</span>
      </div>
      <div class="cctv-mid"><span class="cctv-chip {status}">{status_text}</span></div>
      <div class="cctv-bottom">
        <span class="cctv-name">{spec.name}</span>
        <span class="cctv-ts">{clock}</span>
      </div>
    </div>
  </div>
  <div class="cctv-readout">
    {_readout("Temp", f"{info['temperature']:.1f}&#176;C", temp_cls)}
    {_readout("Smoke", f"{info['smoke']:.1f}", smoke_cls)}
    {_readout("Gas", f"{info['gas']:.1f}", gas_cls)}
    {_readout("Flame", flame_txt, flame_cls)}
  </div>
</div>"""


def render_live_feed():
    if not auth.can("live_feed"):
        st.error("Live camera feeds are restricted to Admin accounts.")
        return

    sim = get_simulator()
    snap = sim.update()
    zones = snap["zones"]
    clock = snap["timestamp"].split(" ")[-1]

    st.markdown(
        page_header("Live Camera Feed",
                    f"Simulated CCTV wall · updated {snap['timestamp']}",
                    icon="radio"),
        unsafe_allow_html=True,
    )
    st.markdown(_LIVEFEED_CSS, unsafe_allow_html=True)

    # ── Status summary ───────────────────────────────────────────────────────
    counts = {"normal": 0, "warning": 0, "critical": 0, "fault": 0}
    for spec in ZONES:
        s = zones[spec.zone_id]["status"]
        counts[s] = counts.get(s, 0) + 1

    st.markdown(
        '<div class="kpi-grid">'
        '<div class="kpi-card blue">'
        f'<p class="kpi-label">{icon_svg("radio", 13)}Cameras Online</p>'
        f'<p class="kpi-value">{len(ZONES)}</p>'
        '<p class="kpi-sub">Streaming · simulated</p></div>'
        '<div class="kpi-card green">'
        f'<p class="kpi-label">{icon_svg("shield-check", 13)}Clear Zones</p>'
        f'<p class="kpi-value">{counts["normal"]}</p>'
        '<p class="kpi-sub">No anomalies</p></div>'
        '<div class="kpi-card amber">'
        f'<p class="kpi-label">{icon_svg("alert-triangle", 13)}Warnings</p>'
        f'<p class="kpi-value">{counts["warning"]}</p>'
        '<p class="kpi-sub">Elevated readings</p></div>'
        '<div class="kpi-card red">'
        f'<p class="kpi-label">{icon_svg("flame", 13)}Critical / Fault</p>'
        f'<p class="kpi-value">{counts["critical"] + counts["fault"]}</p>'
        '<p class="kpi-sub">Immediate attention</p></div>'
        '</div>',
        unsafe_allow_html=True,
    )

    # ── Filters ──────────────────────────────────────────────────────────────
    fc1, fc2 = st.columns(2)
    with fc1:
        floor_filter = st.selectbox("Filter by floor", ["All", "Ground", "1st Floor"], key="lf_floor")
    with fc2:
        status_filter = st.selectbox(
            "Filter by status", ["All", "normal", "warning", "critical", "fault"], key="lf_status"
        )

    # ── Camera wall ──────────────────────────────────────────────────────────
    st.markdown(section_header("Camera Wall", "layout-dashboard"), unsafe_allow_html=True)

    tiles = ""
    shown = 0
    for spec in ZONES:
        info = zones[spec.zone_id]
        if floor_filter != "All" and spec.floor != floor_filter:
            continue
        if status_filter != "All" and info["status"] != status_filter:
            continue
        tiles += _tile(spec, info, clock)
        shown += 1

    if shown:
        st.markdown(f'<div class="lvfeed-grid">{tiles}</div>', unsafe_allow_html=True)
    else:
        st.info("No cameras match the current filters.")

    st.caption(
        "Simulated CCTV feeds rendered from live sensor data — there is no camera hardware "
        "connected. Tiles reflect the same zone status used across the dashboard."
    )
