"""Audible siren — a real Web Audio API engine, rendered through a hidden iframe.

Why an iframe and not `<audio autoplay>`: browsers refuse to play audio until
the user has interacted with the page, and Streamlit's constant re-runs kept
recreating the element. Instead we run a tiny same-origin iframe (Streamlit
embeds it with `allow-same-origin` + `allow-scripts`, so this works) that keeps
a single `AudioContext` on `window.parent`, which survives every re-run.

Behaviour:
  * Audio unlocks automatically on the first click/keypress anywhere in the app.
  * If a critical alert is live and audio is still locked, a floating
    "Enable alert sound" button appears until the operator unlocks it.
  * The wailing two-tone is generated with an oscillator + LFO — no asset files.
"""
from __future__ import annotations

import streamlit as st

_TEMPLATE = """
<script>
(function () {
  var P = window.parent || window;
  var S = P.__gmSiren;
  if (!S) {
    S = P.__gmSiren = { ctx: null, osc: null, gain: null, lfo: null, lfoGain: null,
                        on: false, hooked: false, btn: null };
  }

  var ACTIVE  = __ACTIVE__;   // a critical alert is live
  var ENABLED = __ENABLED__;  // operator has not muted or silenced it

  function getCtx() {
    if (S.ctx) return S.ctx;
    try { S.ctx = new (P.AudioContext || P.webkitAudioContext)(); } catch (e) { S.ctx = null; }
    return S.ctx;
  }
  function isRunning() { return !!(S.ctx && S.ctx.state === "running"); }

  function start() {
    var c = getCtx();
    if (!c || S.on) return;
    if (c.state !== "running") { c.resume().catch(function () {}); return; }
    S.osc = c.createOscillator(); S.osc.type = "sawtooth"; S.osc.frequency.value = 700;
    S.gain = c.createGain(); S.gain.gain.value = 0.0001;
    S.lfo = c.createOscillator(); S.lfo.type = "square"; S.lfo.frequency.value = 1.1;
    S.lfoGain = c.createGain(); S.lfoGain.gain.value = 190;
    S.lfo.connect(S.lfoGain); S.lfoGain.connect(S.osc.frequency);
    S.osc.connect(S.gain); S.gain.connect(c.destination);
    S.osc.start(); S.lfo.start();
    S.gain.gain.setTargetAtTime(0.13, c.currentTime, 0.2);
    S.on = true; paint();
  }

  function stop() {
    if (!S.on) return;
    try {
      S.gain.gain.setTargetAtTime(0.0001, S.ctx.currentTime, 0.04);
      var o = S.osc, l = S.lfo;
      setTimeout(function () { try { o.stop(); l.stop(); } catch (e) {} }, 300);
    } catch (e) {}
    S.osc = S.gain = S.lfo = S.lfoGain = null; S.on = false; paint();
  }

  function unlock() {
    var c = getCtx(); if (!c) return;
    var p = (c.state === "running") ? Promise.resolve() : c.resume();
    p.then(function () { if (ACTIVE && ENABLED) start(); paint(); })
     .catch(function () { paint(); });
  }

  // Unlock on the first interaction anywhere in the Streamlit app.
  if (!S.hooked) {
    S.hooked = true;
    try {
      P.document.addEventListener("pointerdown", unlock, true);
      P.document.addEventListener("keydown", unlock, true);
    } catch (e) {}
  }

  function removeBtn() {
    if (S.btn && S.btn.parentNode) S.btn.parentNode.removeChild(S.btn);
    S.btn = null;
  }
  function showBtn() {
    if (S.btn || !P.document || !P.document.body) return;
    var b = P.document.createElement("button");
    b.type = "button";
    b.textContent = "Enable alert sound";
    b.setAttribute("style",
      "position:fixed;right:18px;bottom:18px;z-index:2147483000;background:#d29922;" +
      "color:#0b0f14;border:0;border-radius:999px;padding:10px 16px;" +
      "font:600 13px/1 system-ui,-apple-system,sans-serif;cursor:pointer;" +
      "box-shadow:0 6px 18px rgba(0,0,0,0.5);");
    b.addEventListener("click", unlock);
    P.document.body.appendChild(b);
    S.btn = b;
  }
  function paint() {
    if (ACTIVE && ENABLED && !isRunning()) { showBtn(); } else { removeBtn(); }
  }

  if (ACTIVE && ENABLED) { start(); if (!isRunning()) unlock(); }
  else { stop(); }
  paint();
})();
</script>
"""


def render_siren(active: bool, enabled: bool) -> None:
    """Mount (or update) the siren engine. `active` = a critical alert is live;
    `enabled` = the operator has not muted/silenced it."""
    html = (
        _TEMPLATE
        .replace("__ACTIVE__", "true" if active else "false")
        .replace("__ENABLED__", "true" if enabled else "false")
    )
    # height=1 keeps it visually hidden (st.iframe rejects 0).
    st.iframe(html, height=1)
