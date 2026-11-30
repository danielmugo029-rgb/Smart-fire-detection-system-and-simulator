"""
Greenwood Secondary School — Fire Safety Data Simulator

Generates continuous, physically plausible, correlated sensor data.
In-process only (ephemeral). History kept in memory.
"""
from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional

# ── Zone definitions ──────────────────────────────────────────────────────────

@dataclass(frozen=True)
class ZoneSpec:
    zone_id: str
    name: str
    floor: str
    zone_type: str
    risk: str
    # normal baseline ranges: (min, max)
    temp_range: tuple[float, float]
    smoke_range: tuple[float, float]
    gas_range: tuple[float, float]
    humidity_range: tuple[float, float]
    # SVG floor plan rect (x, y, w, h) in viewBox units
    rect: tuple[float, float, float, float]

ZONES: list[ZoneSpec] = [
    # rects are laid out in a tidy grid: ground floor = two rows, 1st floor = one row.
    ZoneSpec("Z01", "Reception & Lobby",      "Ground", "Public",     "Low",         (22, 26), (0, 8),   (0, 5),  (40, 55), (468, 40, 134, 64)),
    ZoneSpec("Z02", "Administration Office",  "Ground", "Office",     "Low",         (21, 25), (0, 6),   (0, 4),  (40, 50), (18, 112, 134, 64)),
    ZoneSpec("Z03", "Science Laboratory",     "Ground", "Lab",        "High",        (20, 27), (0, 12),  (0, 15), (35, 50), (168, 40, 134, 64)),
    ZoneSpec("Z04", "Computer Lab / Server",  "Ground", "IT",         "Medium-High", (19, 24), (0, 7),   (0, 6),  (35, 45), (168, 112, 134, 64)),
    ZoneSpec("Z05", "Library",                "1st Floor","Study",    "Low-Medium",  (21, 25), (0, 9),   (0, 5),  (40, 55), (18, 216, 134, 64)),
    ZoneSpec("Z06", "Classroom Block A",      "1st Floor","Classroom","Low",         (22, 27), (0, 10),  (0, 6),  (40, 60), (168, 216, 134, 64)),
    ZoneSpec("Z07", "Classroom Block B",      "1st Floor","Classroom","Low",         (22, 27), (0, 10),  (0, 6),  (40, 60), (318, 216, 134, 64)),
    ZoneSpec("Z08", "Kitchen & Cafeteria",    "Ground", "Kitchen",    "High",        (24, 32), (0, 18),  (0, 25), (45, 70), (318, 40, 134, 64)),
    ZoneSpec("Z09", "Assembly Hall / Gym",    "Ground", "Open",       "Medium",      (21, 28), (0, 10),  (0, 8),  (40, 60), (18, 40, 134, 64)),
    ZoneSpec("Z10", "Electrical Room / Store","Ground", "Utility",    "High",        (23, 30), (0, 8),   (0, 10), (30, 45), (318, 112, 134, 64)),
]

ZONE_MAP: dict[str, ZoneSpec] = {z.zone_id: z for z in ZONES}

# ── Event system ──────────────────────────────────────────────────────────────

@dataclass
class ActiveEvent:
    event_type: str          # slow_smolder | flash_fire | cooking_activity | sensor_fault | false_alarm_spike
    zone_id: str
    intensity: float         # 0..1
    started_at: float        # epoch
    duration: float          # seconds (sim-time)
    elapsed: float = 0.0

# ── Per-zone live state ───────────────────────────────────────────────────────

@dataclass
class ZoneState:
    zone_id: str
    temperature: float
    smoke: float
    gas: float
    humidity: float
    flame: bool = False
    flame_confidence: float = 0.0
    status: str = "normal"           # normal | warning | critical | fault
    trend: str = "stable"            # rising | falling | stable
    # rate-of-rise tracking
    temp_history: list[tuple[float, float]] = field(default_factory=list)  # (epoch, temp)
    sensor_stuck_since: Optional[float] = None
    last_values_snapshot: tuple[float, float, float] = (0.0, 0.0, 0.0)
    fault: bool = False

# ── Alert record ──────────────────────────────────────────────────────────────

@dataclass
class AlertRecord:
    alert_id: str
    zone_id: str
    level: str                    # warning | critical | fault
    triggered_at: datetime
    reason: str                   # human-readable reasoning trace
    readings: dict
    acknowledged: bool = False
    acknowledged_by: Optional[str] = None
    acknowledged_at: Optional[datetime] = None
    cleared: bool = False
    cleared_at: Optional[datetime] = None

# ── Simulator ─────────────────────────────────────────────────────────────────

class DataSimulator:
    def __init__(self, speed: float = 1.0):
        self.speed = speed
        self.paused = False
        self.mode = "normal"        # normal | high_risk | demo_sequence
        self.outdoor_temp = 18.0
        self._sim_clock = time.time()
        self._last_real = time.time()
        self.events: list[ActiveEvent] = []
        self.zone_states: dict[str, ZoneState] = {}
        self.alerts: list[AlertRecord] = []
        self.history: dict[str, list[dict]] = {z.zone_id: [] for z in ZONES}
        self._initialize_zones()

    def _initialize_zones(self):
        for z in ZONES:
            self.zone_states[z.zone_id] = ZoneState(
                zone_id=z.zone_id,
                temperature=random.uniform(*z.temp_range),
                smoke=random.uniform(*z.smoke_range),
                gas=random.uniform(*z.gas_range),
                humidity=random.uniform(*z.humidity_range),
            )

    # ── time ──────────────────────────────────────────────────────────────────
    def _tick(self) -> float:
        """Advance sim clock, return elapsed sim-seconds since last call."""
        now = time.time()
        if self.paused:
            self._last_real = now
            return 0.0
        dt = (now - self._last_real) * self.speed
        self._last_real = now
        self._sim_clock += dt
        return dt

    def now(self) -> datetime:
        return datetime.fromtimestamp(self._sim_clock)

    # ── update loop ───────────────────────────────────────────────────────────
    def update(self) -> dict:
        dt = self._tick()
        if dt <= 0:
            return self._snapshot()

        hour = self.now().hour
        school_hours = 1.0 if 7 <= hour <= 17 else 0.6  # variance multiplier

        # advance events
        for ev in self.events:
            ev.elapsed += dt
        self.events = [e for e in self.events if e.elapsed < e.duration]

        for zid, st in self.zone_states.items():
            spec = ZONE_MAP[zid]
            if st.fault:
                fault_event_active = any(
                    event.zone_id == zid
                    and event.event_type == "sensor_fault"
                    and event.elapsed < event.duration
                    for event in self.events
                )
                if fault_event_active:
                    continue  # frozen values during an injected fault
                st.fault = False
                st.sensor_stuck_since = None
            self._update_zone(st, spec, dt, school_hours)

        self._detect()
        self._record_history()
        return self._snapshot()

    def _update_zone(self, st: ZoneState, spec: ZoneSpec, dt: float, variance_mult: float):
        # base mean-reversion random walk
        noise_scale = 0.4 * variance_mult
        st.temperature = self._mean_revert(st.temperature, sum(spec.temp_range) / 2, spec.temp_range, dt, noise_scale * 0.8)
        st.smoke = self._mean_revert(st.smoke, sum(spec.smoke_range) / 2, spec.smoke_range, dt, noise_scale * 0.5)
        st.gas = self._mean_revert(st.gas, sum(spec.gas_range) / 2, spec.gas_range, dt, noise_scale * 0.5)
        st.humidity = self._mean_revert(st.humidity, sum(spec.humidity_range) / 2, spec.humidity_range, dt, noise_scale * 0.3)

        # outdoor weather drift (10% pull)
        st.temperature += (self.outdoor_temp - st.temperature) * 0.0002 * dt

        # Events move readings toward bounded targets instead of adding an
        # unbounded amount on every refresh.
        base_temp = sum(spec.temp_range) / 2
        base_smoke = sum(spec.smoke_range) / 2
        base_gas = sum(spec.gas_range) / 2

        for ev in self.events:
            if ev.zone_id != st.zone_id:
                continue
            progress = min(1.0, ev.elapsed / max(ev.duration, 1e-6))
            approach = lambda value, target, rate: value + (target - value) * (1 - math.exp(-rate * dt))
            if ev.event_type == "slow_smolder":
                # A gradual smolder reaches fire-alarm levels without pegging
                # every sensor at its physical maximum.
                ramp = min(progress * 1.2, 1.0) * ev.intensity
                st.temperature = approach(st.temperature, base_temp + 48 * ramp, 0.035)
                st.smoke = approach(st.smoke, base_smoke + 72 * ramp, 0.035)
                st.gas = approach(st.gas, base_gas + 65 * ramp, 0.035)
                if ramp > 0.6:
                    st.flame = True
                    st.flame_confidence = min(95, 70 + ramp * 25)
            elif ev.event_type == "flash_fire":
                ramp = min(progress * 3, 1.0) * ev.intensity
                st.temperature = approach(st.temperature, base_temp + 78 * ramp, 0.2)
                st.smoke = approach(st.smoke, base_smoke + 85 * ramp, 0.2)
                st.gas = approach(st.gas, base_gas + 75 * ramp, 0.2)
                st.flame = True
                st.flame_confidence = min(98, 80 + ramp * 18)
            elif ev.event_type == "cooking_activity":
                ramp = max(0.65, math.sin(progress * math.pi)) * ev.intensity
                st.temperature = approach(st.temperature, base_temp + 14 * ramp, 0.06)
                st.smoke = approach(st.smoke, base_smoke + 30 * ramp, 0.06)
                st.gas = approach(st.gas, base_gas + 32 * ramp, 0.06)
            elif ev.event_type == "false_alarm_spike":
                ramp = math.sin(progress * math.pi) * ev.intensity
                st.smoke = approach(st.smoke, base_smoke + 30 * ramp, 0.12)
                st.gas = approach(st.gas, base_gas + 20 * ramp, 0.12)
            elif ev.event_type == "sensor_fault":
                st.fault = True

        # cross-correlation: high temp nudges smoke & gas up, humidity down
        temp_excess = max(0, st.temperature - 35)
        if temp_excess > 0:
            st.smoke += temp_excess * 0.002 * dt
            st.gas += temp_excess * 0.0015 * dt
            st.humidity -= temp_excess * 0.01 * dt

        # clamp
        st.temperature = max(-20, min(120, st.temperature))
        st.smoke = max(0, min(100, st.smoke))
        st.gas = max(0, min(100, st.gas))
        st.humidity = max(5, min(100, st.humidity))
        st.flame_confidence = max(0, min(100, st.flame_confidence))

        # if no flame event active, decay flame
        has_flame_event = any(e.zone_id == st.zone_id and e.event_type in ("slow_smolder", "flash_fire") and e.elapsed < e.duration for e in self.events)
        if not has_flame_event:
            st.flame = False
            st.flame_confidence = max(0, st.flame_confidence - dt * 5)

        # rate-of-rise tracking
        now_e = self._sim_clock
        st.temp_history.append((now_e, st.temperature))
        cutoff = now_e - 60
        st.temp_history = [(t, v) for t, v in st.temp_history if t >= cutoff]

        # trend
        if len(st.temp_history) >= 5:
            recent = st.temp_history[-5:]
            delta = recent[-1][1] - recent[0][1]
            st.trend = "rising" if delta > 0.5 else "falling" if delta < -0.5 else "stable"
        else:
            st.trend = "stable"

        # sensor stuck detection
        snap = (round(st.temperature, 1), round(st.smoke, 1), round(st.gas, 1))
        if snap == st.last_values_snapshot:
            if st.sensor_stuck_since is None:
                st.sensor_stuck_since = now_e
            elif now_e - st.sensor_stuck_since > 300 and not st.fault:
                st.fault = True
        else:
            st.sensor_stuck_since = None
        st.last_values_snapshot = snap

        # clear fault if event expired
        if st.fault:
            still_fault_event = any(e.zone_id == st.zone_id and e.event_type == "sensor_fault" and e.elapsed < e.duration for e in self.events)
            if not still_fault_event:
                st.fault = False
                st.sensor_stuck_since = None

        # status
        if st.fault:
            st.status = "fault"
        elif self._is_critical(st):
            st.status = "critical"
        elif self._is_warning(st):
            st.status = "warning"
        else:
            st.status = "normal"

    @staticmethod
    def _mean_revert(val: float, baseline: float, rng: tuple[float, float], dt: float, noise: float) -> float:
        decay = math.exp(-0.02 * dt)
        diffusion = random.gauss(0, noise) * math.sqrt(dt)
        return baseline + (val - baseline) * decay + diffusion

    @staticmethod
    def _is_warning(st: ZoneState) -> bool:
        return st.temperature >= 40 or st.smoke >= 25 or st.gas >= 30

    @staticmethod
    def _is_critical(st: ZoneState) -> bool:
        if st.smoke >= 60:
            return True
        if st.flame and st.flame_confidence > 70:
            return True
        if st.temperature >= 55 and (st.smoke >= 40 or st.gas >= 45):
            return True
        # rate of rise
        if len(st.temp_history) >= 2:
            earliest = st.temp_history[0]
            latest = st.temp_history[-1]
            if latest[0] - earliest[0] <= 60 and latest[1] - earliest[1] > 8:
                return True
        return False

    # ── detection → alerts ─────────────────────────────────────────────────────
    def _detect(self):
        now = self.now()
        active_by_zone: dict[str, AlertRecord] = {}
        for a in self.alerts:
            if not a.cleared:
                active_by_zone.setdefault(a.zone_id, a)

        for zid, st in self.zone_states.items():
            existing = active_by_zone.get(zid)
            if st.status in ("warning", "critical", "fault"):
                if existing is None:
                    self.alerts.append(AlertRecord(
                        alert_id=f"{zid}-{int(now.timestamp())}",
                        zone_id=zid,
                        level=st.status,
                        triggered_at=now,
                        reason=self._reason_trace(st),
                        readings=self._readings_dict(st),
                    ))
                elif existing.level != st.status:
                    # escalate (or de-escalate within active states)
                    existing.level = st.status
                    existing.reason = self._reason_trace(st)
                    existing.readings = self._readings_dict(st)
            elif st.status == "normal" and existing is not None:
                existing.cleared = True
                existing.cleared_at = now

    @staticmethod
    def _readings_dict(st: ZoneState) -> dict:
        return {
            "temperature": round(st.temperature, 1),
            "smoke": round(st.smoke, 1),
            "gas": round(st.gas, 1),
            "humidity": round(st.humidity, 1),
            "flame": st.flame,
            "flame_confidence": round(st.flame_confidence, 1),
        }

    def _reason_trace(self, st: ZoneState) -> str:
        parts = []
        if st.fault:
            stuck = "Sensor values frozen for >5 minutes." if st.sensor_stuck_since else "Values outside physical range."
            return f"Sensor fault: {stuck}"
        if st.temperature >= 55:
            parts.append(f"Temperature {st.temperature:.1f}°C exceeded 55°C threshold")
        elif st.temperature >= 40:
            parts.append(f"Temperature {st.temperature:.1f}°C exceeded 40°C warning threshold")
        if st.smoke >= 60:
            parts.append(f"Smoke {st.smoke:.1f} ≥ 60 (auto-critical)")
        elif st.smoke >= 40:
            parts.append(f"Smoke {st.smoke:.1f} ≥ 40")
        elif st.smoke >= 25:
            parts.append(f"Smoke {st.smoke:.1f} ≥ 25 warning threshold")
        if st.gas >= 45:
            parts.append(f"Gas {st.gas:.1f} ≥ 45")
        elif st.gas >= 30:
            parts.append(f"Gas {st.gas:.1f} ≥ 30 warning threshold")
        if st.flame and st.flame_confidence > 70:
            parts.append(f"Flame detector positive (confidence {st.flame_confidence:.0f}%)")
        if len(st.temp_history) >= 2:
            d = st.temp_history[-1][1] - st.temp_history[0][1]
            if d > 8:
                parts.append(f"Rapid rate-of-rise: +{d:.1f}°C in 60s")
        return "; ".join(parts) if parts else "Threshold exceeded"

    # ── history ────────────────────────────────────────────────────────────────
    def _record_history(self):
        ts = self.now().isoformat()
        for zid, st in self.zone_states.items():
            self.history[zid].append({
                "timestamp": ts,
                "temperature": round(st.temperature, 1),
                "smoke": round(st.smoke, 1),
                "gas": round(st.gas, 1),
                "humidity": round(st.humidity, 1),
                "flame": st.flame,
                "status": st.status,
            })
            # cap history ~48h at 5s intervals
            if len(self.history[zid]) > 35000:
                self.history[zid] = self.history[zid][-30000:]

    # ── snapshot ───────────────────────────────────────────────────────────────
    def _snapshot(self) -> dict:
        zones = {}
        for zid, st in self.zone_states.items():
            zones[zid] = {
                "temperature": round(st.temperature, 1),
                "smoke": round(st.smoke, 1),
                "gas": round(st.gas, 1),
                "humidity": round(st.humidity, 1),
                "flame": st.flame,
                "flame_confidence": round(st.flame_confidence, 1),
                "status": st.status,
                "trend": st.trend,
            }
        active = [a for a in self.alerts if not a.cleared]
        if any(a.level == "critical" for a in active):
            sys_status = "CRITICAL"
        elif active:
            sys_status = "WARNING"
        else:
            sys_status = "ALL CLEAR"
        return {
            "timestamp": self.now().strftime("%Y-%m-%d %H:%M:%S"),
            "zones": zones,
            "active_alerts": active,
            "system_status": sys_status,
        }

    # ── public controls ────────────────────────────────────────────────────────
    def inject_event(self, zone_id: str, event_type: str, intensity: float = 1.0, duration: float = 180.0):
        self.events.append(ActiveEvent(
            event_type=event_type,
            zone_id=zone_id,
            intensity=max(0.1, min(1.0, intensity)),
            started_at=self._sim_clock,
            duration=duration,
        ))

    def _start_scenario(self, zone_id: str, event_type: str, intensity: float,
                        duration: float, initial_level: str):
        """Start a scenario with representative readings so detection is immediate."""
        self.inject_event(zone_id, event_type, intensity=intensity, duration=duration)
        state = self.zone_states[zone_id]

        if initial_level == "critical":
            state.temperature = max(state.temperature, 58.0)
            state.smoke = max(state.smoke, 62.0)
            state.gas = max(state.gas, 46.0)
            state.flame = True
            state.flame_confidence = 94.0
        elif initial_level == "warning":
            state.smoke = max(state.smoke, 28.0)
            state.gas = max(state.gas, 34.0)
        elif initial_level == "fault":
            state.fault = True
            state.sensor_stuck_since = self._sim_clock

        state.status = (
            "fault" if state.fault
            else "critical" if self._is_critical(state)
            else "warning" if self._is_warning(state)
            else "normal"
        )
        self._detect()

    def trigger_science_lab_fire(self):
        self._start_scenario("Z03", "slow_smolder", 0.9, 420, "critical")

    def trigger_kitchen_spike(self):
        self._start_scenario("Z08", "cooking_activity", 0.7, 240, "warning")

    def trigger_flash_fire(self, zone_id: str = "Z04"):
        self._start_scenario(zone_id, "flash_fire", 1.0, 120, "critical")

    def inject_sensor_fault(self, zone_id: str = "Z05"):
        self._start_scenario(zone_id, "sensor_fault", 1.0, 300, "fault")

    def trigger_electrical_smolder(self):
        self._start_scenario("Z10", "slow_smolder", 0.8, 360, "critical")

    def trigger_hall_flash_fire(self):
        self._start_scenario("Z09", "flash_fire", 1.0, 120, "critical")

    def force_all_clear(self):
        self.events.clear()
        # reset zones to baseline
        for zid, st in self.zone_states.items():
            spec = ZONE_MAP[zid]
            st.temperature = random.uniform(*spec.temp_range)
            st.smoke = random.uniform(*spec.smoke_range)
            st.gas = random.uniform(*spec.gas_range)
            st.humidity = random.uniform(*spec.humidity_range)
            st.flame = False
            st.flame_confidence = 0.0
            st.fault = False
            st.sensor_stuck_since = None
            st.status = "normal"
            st.temp_history.clear()
        for a in self.alerts:
            if not a.cleared:
                a.cleared = True
                a.cleared_at = self.now()

    def acknowledge_alert(self, alert_id: str, user: str = "operator"):
        for a in self.alerts:
            if a.alert_id == alert_id and not a.acknowledged:
                a.acknowledged = True
                a.acknowledged_by = user
                a.acknowledged_at = self.now()
                return True
        return False

    def reset_alert(self, alert_id: str):
        """Close out an alert the operator has acknowledged. Guards against
        silently dismissing an alarm that no-one has confirmed."""
        for a in self.alerts:
            if a.alert_id == alert_id and a.acknowledged and not a.cleared:
                a.cleared = True
                a.cleared_at = self.now()
                return True
        return False

    def set_speed(self, speed: float):
        self.speed = speed

    def pause(self):
        self.paused = True

    def resume(self):
        self.paused = False

    def set_weather(self, outdoor_temp: float):
        self.outdoor_temp = outdoor_temp

    def get_history_df(self, zone_id: str, minutes: int = 60) -> list[dict]:
        cutoff = self.now() - timedelta(minutes=minutes)
        return [r for r in self.history[zone_id] if datetime.fromisoformat(r["timestamp"]) >= cutoff]
