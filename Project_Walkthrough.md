# Greenwood Fire Safety — Project Walkthrough

**System:** Smart Fire Detection & Monitoring System
**Real-world testbed:** Greenwood Secondary School (Main Academic Block)
**Document version:** v2.0

---

## 1. What is this system?

Greenwood Fire Safety is a **smart fire detection system** that continuously monitors a building and raises an alarm the moment fire-risk conditions appear.

It works just like a real commercial fire panel, except every reading, threshold, and alert is computed by software and shown on one live dashboard. We built and validated it using **Greenwood Secondary School's Main Academic Block** as the real-world reference — 10 zones across the Ground and 1st floors, covering everything from the Reception Lobby to the Science Lab and Kitchen.

Instead of guessing, the system uses **deterministic rules with a full reasoning trace** — every alert tells you exactly *why* it fired (e.g. "temperature 58°C ≥ 55°C with smoke 42 ≥ 40"). There is no black-box AI; every decision is auditable.

---

## 2. What you are looking at

### 2.1 The 10 monitored zones

| Zone ID | Name | Floor | Risk level |
|---|---|---|---|
| Z01 | Reception & Lobby | Ground | Low |
| Z02 | Administration Office | Ground | Low |
| Z03 | Science Laboratory | Ground | **High** |
| Z04 | Computer Lab / Server | Ground | Medium-High |
| Z05 | Library | 1st Floor | Low-Medium |
| Z06 | Classroom Block A | 1st Floor | Low |
| Z07 | Classroom Block B | 1st Floor | Low |
| Z08 | Kitchen & Cafeteria | Ground | **High** |
| Z09 | Assembly Hall / Gym | Ground | Medium |
| Z10 | Electrical Room / Store | Ground | **High** |

Each zone is fitted (virtually) with sensors for **temperature, smoke, gas, humidity**, and a **flame detector**. The dashboard reads these every 2 seconds.

### 2.2 Status colors

| Color | Status | Meaning |
|---|---|---|
| 🟢 Green | Normal | All readings inside safe range |
| 🟡 Amber | Warning | One reading elevated — watch, but no alarm |
| 🔴 Red | Critical | Fire-alarm level — siren + alert |
| 🔴 Dashed | Fault | Sensor frozen or out of physical range |

---

## 3. Logging in

You have two ways in:

- **Enter Demo Mode** — one click, no password. You land as a **Viewer** and can see everything, trigger demo scenarios, and work the acknowledge/silence/reset flow. *Use this to explore.*
- **Staff Login** — uses your school-issued username and password. Grants **Operator** or **Admin** access depending on your account.

> Your role is shown as a coloured badge under your name in the sidebar (grey = Viewer, blue = Operator, amber = Admin).

---

## 4. The Dashboard page

This is your operations center. Reading it top-to-bottom:

1. **Header** — page title and the timestamp of the latest sensor update.
2. **System Status** (top-right) — one of `ALL CLEAR`, `WARNING`, or `CRITICAL`.
3. **Active Alert banners** (only when an alert is live) — each banner shows the zone, level, the human reason it fired, and the trigger time.
4. **KPI cards** — quick counts: Zones Normal, Warnings, Critical, Sensor Faults, Peak Temp, Peak Smoke.
5. **Live Floor Plan** — the school map with each zone's live temperature; zones change color by status so you can spot a problem at a glance.
6. **Zone Status list** — every zone with its current status badge.
7. **Temperature Trend chart** — the last 30 minutes across all zones, with the Warning (40°C) and Critical (55°C) lines drawn in.

### When a critical alert fires

You will see and hear three things at once:

1. **A red "CRITICAL FIRE ALARM ACTIVE" banner** at the top of *every* page (not just the dashboard).
2. **A toast pop-up** naming the zone, the first time that alert fires.
3. **An audible siren** — a wailing two-tone sound generated in the browser.

> The first time you click or press any key in the app, the browser unlocks audio. If the siren is live but still blocked, a floating **"Enable alert sound"** button appears bottom-right — click it once and the siren starts.

### The operator sequence: Silence → Acknowledge → Reset

This is the safety workflow built into every real fire panel. You cannot skip steps:

1. **Silence Alarm** — stops the siren *for this alert only*. The alert stays live on screen.
2. **Acknowledge & Silence Alarm** — picks a specific alert, marks it as seen by you (your name + time are logged), and silences the siren.
3. **Reset Alert** — only appears *after* an alert has been acknowledged. Clears it from the active list.

This guarantees an unattended alarm can never be cleared without a human confirming it.

---

## 5. Sidebar controls

The left sidebar holds the controls you will use most:

- **Audible alarm toggle** — turn the siren on/off at any time.
- **Quick Actions** (one-click demo scenarios):
  - **Lab Fire** — slow smolder in the Science Lab (Z03).
  - **Kitchen** — cooking spike in the Kitchen (Z08).
  - **Flash Fire** — fast flash fire in the Computer Lab (Z04).
  - **Fault** — inject a sensor fault in the Library (Z05).
- **Force All Clear** *(Admin only)* — system-wide reset of every alert.
- **Simulation** — speed multiplier (1×/2×/5×/10×) and Pause/Resume. *(Operator +)*
- **Logout**

---

## 6. Other pages

### Live Sensors
A card for every zone showing its live temperature, smoke, gas, humidity, and flame status — plus the *reasoning trace* explaining why it is Normal/Warning/Critical. This is the page that proves the system is not guessing.

### Alerts & History
A table of every alert the system has raised, with trigger time, level, zone, reason, and acknowledgement/clearing info. Use this to review past incidents.

### Analytics
Cross-zone comparison and historical trends for reporting.

### Settings
- **Simulation Control** — speed, pause, and reset-all (reset-all is Admin-only).
- **Outdoor Weather Influence** — drag the outdoor temperature; indoor zones drift toward it, mimicking real thermal influence. *(Operator +)*
- **Alarm Thresholds** — read-only display of every rule the system uses.
- **Zone Configuration** — the full list of zones, floors, and risk levels.
- **Demo Scenario Scripts** — a bigger set of scripted events for presentations (Science Lab Fire, Computer Lab Flash Fire, Kitchen Spike, Library Sensor Fault, Electrical Room Smolder, Hall Flash Fire).

### About
System overview, feature list, monitored zones, and the technical stack.

---

## 7. The detection rules (so you trust the numbers)

The system raises an alert using these transparent thresholds:

**Warning** (any reading sustained > 30 seconds):
- Temperature ≥ 40°C
- Smoke ≥ 25
- Gas ≥ 30

**Critical / Fire alarm** (any one of these):
- Temperature ≥ 55°C **and** (Smoke ≥ 40 **or** Gas ≥ 45)
- Flame detector positive with confidence > 70%
- Smoke ≥ 60 (regardless of temperature)
- Rapid rate-of-rise: > 8°C in 60 seconds

**Sensor fault:**
- A sensor's value frozen for more than 5 minutes, or a reading outside physical range (temp < -10°C or > 120°C).

---

## 8. Roles & what each can do

| Capability | Viewer (Demo) | Operator | Admin |
|---|---|---|---|
| View all pages | ✅ | ✅ | ✅ |
| Acknowledge / Silence / Reset alerts | ✅ | ✅ | ✅ |
| Trigger demo scenarios | ✅ | ✅ | ✅ |
| Simulation speed / pause / weather | 🔒 | ✅ | ✅ |
| Force All Clear | 🔒 | 🔒 | ✅ |

> The Demo (Viewer) account can run the full showcase — fires, alerts, scenarios — while system-level controls stay with staff.

---

## 9. Quick-start tour (5 minutes)

If you only have a few minutes, do this:

1. Click **Enter Demo Mode**.
2. On the dashboard, note the **System Status: ALL CLEAR** and green floor plan.
3. In the sidebar, click **Lab Fire**. Watch the Science Lab (Z03) turn amber then red, and the KPI cards update.
4. When the **CRITICAL** banner appears, click **Enable alert sound** (bottom-right) if it shows up, and listen for the siren.
5. Click **Acknowledge & Silence Alarm** — the siren stops, your name is logged.
6. Click **Reset Alert** to clear it.
7. Try **Kitchen**, **Flash Fire**, and **Fault** to see different alert types.
8. Open **Live Sensors** to read the reasoning trace for a zone.
9. Open **Settings → Demo Scenario Scripts** for the full scenario set.

---

## 10. Support

If you see anything unexpected, open the **☰ menu → Manage app → Logs** on Streamlit and share the output with your delivery team. All alert history and audit actions are also stored in the backend database.

---

*Greenwood Fire Safety Monitoring System — built on a real-school layout, auditable by design.*
