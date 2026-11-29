"""Detection engine — threshold evaluation with transparent reasoning trace."""
from __future__ import annotations

from dataclasses import dataclass
from .simulator import ZONE_MAP

# Thresholds — single source of truth
WARNING = {"temp": 40.0, "smoke": 25.0, "gas": 30.0, "duration_s": 30}
CRITICAL_TEMP = 55.0
CRITICAL_SMOKE = 60.0
CRITICAL_SMOKE_PAIRED = 40.0
CRITICAL_GAS_PAIRED = 45.0
FLAME_CONFIDENCE = 70.0
RATE_OF_RISE = 8.0  # °C in 60s
FAULT_STUCK_S = 300


@dataclass
class DetectionResult:
    zone_id: str
    level: str           # normal | warning | critical | fault
    reasons: list[str]   # each threshold that fired
    readings: dict


def evaluate_zone(st: dict, temp_history: list[tuple[float, float]] | None = None) -> DetectionResult:
    """Evaluate a zone snapshot dict (from simulator snapshot) against thresholds."""
    zid = st.get("zone_id", "—")
    reasons: list[str] = []
    temp = st.get("temperature", 0)
    smoke = st.get("smoke", 0)
    gas = st.get("gas", 0)
    flame = st.get("flame", False)
    flame_conf = st.get("flame_confidence", 0)
    fault = st.get("status") == "fault"

    if fault:
        return DetectionResult(zid, "fault", ["Sensor fault — values frozen or out of range"], st)

    critical = False
    warning = False

    if smoke >= CRITICAL_SMOKE:
        reasons.append(f"Smoke {smoke:.1f} ≥ {CRITICAL_SMOKE:.0f} (auto-critical)")
        critical = True
    if flame and flame_conf > FLAME_CONFIDENCE:
        reasons.append(f"Flame detector positive (confidence {flame_conf:.0f}% > {FLAME_CONFIDENCE:.0f}%)")
        critical = True
    if temp >= CRITICAL_TEMP and (smoke >= CRITICAL_SMOKE_PAIRED or gas >= CRITICAL_GAS_PAIRED):
        paired = []
        if smoke >= CRITICAL_SMOKE_PAIRED:
            paired.append(f"smoke {smoke:.1f} ≥ {CRITICAL_SMOKE_PAIRED:.0f}")
        if gas >= CRITICAL_GAS_PAIRED:
            paired.append(f"gas {gas:.1f} ≥ {CRITICAL_GAS_PAIRED:.0f}")
        reasons.append(f"Temperature {temp:.1f}°C ≥ {CRITICAL_TEMP:.0f}°C with {' and '.join(paired)}")
        critical = True

    if temp_history and len(temp_history) >= 2:
        d = temp_history[-1][1] - temp_history[0][1]
        span = temp_history[-1][0] - temp_history[0][0]
        if span <= 60 and d > RATE_OF_RISE:
            reasons.append(f"Rapid rate-of-rise: +{d:.1f}°C in {span:.0f}s")
            critical = True

    if temp >= WARNING["temp"]:
        reasons.append(f"Temperature {temp:.1f}°C ≥ {WARNING['temp']:.0f}°C warning")
        warning = True
    if smoke >= WARNING["smoke"] and not critical:
        reasons.append(f"Smoke {smoke:.1f} ≥ {WARNING['smoke']:.0f} warning")
        warning = True
    if gas >= WARNING["gas"] and not critical:
        reasons.append(f"Gas {gas:.1f} ≥ {WARNING['gas']:.0f} warning")
        warning = True

    level = "critical" if critical else "warning" if warning else "normal"
    return DetectionResult(zid, level, reasons, st)


def zone_meta(zone_id: str) -> dict:
    z = ZONE_MAP[zone_id]
    return {"name": z.name, "floor": z.floor, "type": z.zone_type, "risk": z.risk, "rect": z.rect}
