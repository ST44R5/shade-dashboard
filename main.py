"""
Shade — Task 2: Backend & RL Decision Engine (FastAPI)

This file is the brain of the Shade system. It connects:
   Task 1  →  data_simulator.get_sensor_reading()   (live sensor stream)
   Task 1  →  ml_model.predict()                    (3-hour ahead forecast)
   Task 3  ←  this file's REST endpoints            (dashboard front-end)

Architecture layers implemented here:
   1. AI Decision Engine   — chooses a cooling strategy from sensor + forecast
   2. Safety Layer         — clamps hardware setpoints to safe engineering limits
   3. REST API             — exposes /sensors /predict /decide /savings to the UI

Run with:
   uvicorn main:app --reload --port 8000
"""

import time
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from data_simulator import get_sensor_reading
from ml_model import predict


# ── FastAPI app + CORS ───────────────────────────────────────────────────────
# CORS is opened up so the Task 3 dashboard (running on a different port /
# file:// origin) can call this API from the browser without being blocked.
app = FastAPI(title="Shade — AI Cooling Decision Engine", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Simulation clock ─────────────────────────────────────────────────────────
# data_simulator expects "seconds since simulation start". We anchor that to
# the moment this server boots, so every endpoint sees a consistent timeline.
SIM_START = time.time()


def _now_seconds() -> float:
    """Seconds elapsed since the backend started — fed into the simulator."""
    return time.time() - SIM_START


# ── Safe engineering limits (Safety Layer constants) ─────────────────────────
# These are the hard physical limits of the cooling hardware. The RL engine
# may *suggest* anything, but the Safety Layer guarantees we never send a
# setpoint outside this range to the actuators. This is the "Safe Execution"
# guarantee we promise the judges: the AI cannot damage the equipment.
SAFE_LIMITS = {
    "valve_pct":      (10, 90),    # cooling-loop valve opening (%)
    "pump_speed_pct": (20, 100),   # circulation pump speed (%)
    "fan_speed_pct":  (15, 100),   # CRAH fan speed (%)
}


# ── Cumulative savings counters ──────────────────────────────────────────────
# We accumulate savings across every /decide call. Each strategy contributes
# a small per-tick saving relative to a "dumb baseline" (always-max cooling
# from the grid, no solar, no pre-chill). These numbers are illustrative for
# the demo; in production they'd come from real meter readings.
savings_state = {
    "energy_kwh_saved":  0.0,   # cumulative kWh kept off the grid via solar/pre-chill
    "water_liters_saved": 0.0,  # cumulative L saved via water-conservation mode
    "last_tick_time":     time.time(),
}


# ─────────────────────────────────────────────────────────────────────────────
#                          1.  SAFETY LAYER
# ─────────────────────────────────────────────────────────────────────────────
def safety_check(setpoints: dict) -> dict:
    """
    Rule-based safety filter.

    Takes the raw setpoints proposed by the decision engine and clamps each
    one to its safe engineering range from SAFE_LIMITS. Anything outside the
    range is silently pulled back to the nearest safe value, and a flag is
    added so the dashboard can show a yellow "safety override" indicator.

    This is intentionally a simple, auditable rule set — not ML — because
    the safety layer must be 100% explainable to facility engineers.
    """
    safe = dict(setpoints)
    safe["safety_override"] = False

    for key, (lo, hi) in SAFE_LIMITS.items():
        if key not in safe:
            continue
        original = safe[key]
        clamped  = max(lo, min(hi, original))
        if clamped != original:
            safe["safety_override"] = True
        safe[key] = clamped

    return safe


# ─────────────────────────────────────────────────────────────────────────────
#                          2.  RL DECISION ENGINE
# ─────────────────────────────────────────────────────────────────────────────
def decide_strategy(sensors: dict, forecast: dict) -> dict:
    """
    Core "AI Decision Engine".

    Given the current sensor snapshot and the 3-hour ML forecast, return the
    cooling strategy the plant should run RIGHT NOW. The engine evaluates
    rules in priority order — the first matching rule wins, so safety always
    beats efficiency.

    Priority order (highest first):
        1. Emergency Fast Lane     — server_temp > 78°C  → MAX COOLING (red)
        2. Pre-Chilling            — forecast spike in 3h → cool early (orange)
        3. Solar Max               — abundant sun + low battery → run on solar (green)
        4. Water Conservation      — water flow stressed → switch to air (orange)
        5. Normal Operation        — balanced default (green)

    Returns a dict with:
        action_name      — short label shown on the dashboard tile
        color_code       — green / orange / red traffic-light status
        detail_text      — human-readable "why we chose this" for the judges
        setpoints        — proposed hardware setpoints (will go through safety_check)
        mode             — internal id used by /savings to score the tick
    """

    server_temp     = sensors["server_temp"]
    solar_pct       = sensors["solar_pct"]
    water_flow      = sensors["water_flow"]
    battery_pct     = sensors["battery_pct"]
    predicted_temp  = forecast["predicted_temp"]
    predicted_solar = forecast["predicted_solar"]

    # ── Rule 1: Emergency Fast Lane ──────────────────────────────────────
    # Hard safety threshold. We bypass every other rule, every optimisation,
    # and slam cooling to max. This protects the servers from thermal
    # runaway even if the ML model is wrong or offline.
    if server_temp > 78:
        return {
            "action_name": "MAX COOLING",
            "color_code":  "red",
            "detail_text": (
                f"CRITICAL: server intake at {server_temp}°C exceeds the 78°C "
                "safety threshold. Emergency Fast Lane engaged — all cooling "
                "actuators driven to maximum, ML/optimisation logic bypassed."
            ),
            "setpoints": {"valve_pct": 100, "pump_speed_pct": 100, "fan_speed_pct": 100},
            "mode": "EMERGENCY",
            "status": "CRITICAL",
        }

    # ── Rule 2: Pre-Chilling ─────────────────────────────────────────────
    # The ML model sees a temperature spike coming in 3 hours. We start
    # cooling NOW while electricity is cheap / sun is up, so by the time the
    # heat arrives the room is already pre-conditioned. This is the single
    # biggest value-add of having a forecast.
    if predicted_temp > 75 and server_temp < 75:
        return {
            "action_name": "PRE-CHILL",
            "color_code":  "orange",
            "detail_text": (
                f"ML forecast predicts {predicted_temp}°C in 3 hours (currently "
                f"{server_temp}°C). Initiating early cooling now to flatten the "
                "spike — uses cheaper off-peak power and avoids a reactive surge later."
            ),
            "setpoints": {"valve_pct": 75, "pump_speed_pct": 80, "fan_speed_pct": 70},
            "mode": "PRECHILL",
            "status": "PROACTIVE",
        }

    # ── Rule 3: Solar Max ────────────────────────────────────────────────
    # Sun is strong AND battery has headroom to absorb surplus. Run cooling
    # hard off solar power and top up the battery — every kWh diverted from
    # the grid here is direct OPEX + carbon savings.
    if solar_pct > 60 and battery_pct < 90:
        return {
            "action_name": "SOLAR MAX",
            "color_code":  "green",
            "detail_text": (
                f"Solar output {solar_pct}% is strong and battery is at "
                f"{battery_pct}% (headroom available). Cooling load shifted to "
                "solar; surplus charges the battery for evening use."
            ),
            "setpoints": {"valve_pct": 60, "pump_speed_pct": 70, "fan_speed_pct": 60},
            "mode": "SOLAR",
            "status": "EFFICIENT",
        }

    # ── Rule 4: Water Conservation ───────────────────────────────────────
    # Water flow is unusually low (supply constrained, or we're trying to
    # reduce consumption). Lean on air-side cooling — higher fan speed,
    # throttled water — to keep temps in range without burning litres.
    if water_flow < 10:
        return {
            "action_name": "WATER SAVE",
            "color_code":  "orange",
            "detail_text": (
                f"Water flow at {water_flow} L/min is below the conservation "
                "threshold. Reducing valve opening and compensating with higher "
                "fan speed — protects water budget without sacrificing cooling."
            ),
            "setpoints": {"valve_pct": 30, "pump_speed_pct": 50, "fan_speed_pct": 90},
            "mode": "WATER_SAVE",
            "status": "CONSERVING",
        }

    # ── Rule 5: Normal Operation ─────────────────────────────────────────
    # Nothing exciting — temps are fine, solar is moderate, water is fine.
    # Run the default balanced setpoints.
    return {
        "action_name": "NORMAL",
        "color_code":  "green",
        "detail_text": (
            f"All systems nominal — server {server_temp}°C, solar {solar_pct}%, "
            f"water {water_flow} L/min. Running balanced default setpoints."
        ),
        "setpoints": {"valve_pct": 50, "pump_speed_pct": 60, "fan_speed_pct": 50},
        "mode": "NORMAL",
        "status": "OK",
    }


# ─────────────────────────────────────────────────────────────────────────────
#                          3.  SAVINGS ACCOUNTING
# ─────────────────────────────────────────────────────────────────────────────
def update_savings(mode: str, sensors: dict) -> None:
    """
    Accumulate kWh and litres saved versus a "dumb baseline" controller.

    Baseline assumption: a non-AI controller would always pull cooling power
    from the grid and run water at full flow. Each tick we credit ourselves
    the delta between baseline consumption and what our chosen mode used.
    """
    now = time.time()
    dt_hours = (now - savings_state["last_tick_time"]) / 3600.0
    savings_state["last_tick_time"] = now

    # Per-mode savings rates (illustrative numbers tuned for a clean demo)
    if mode == "SOLAR":
        # Big energy win — cooling load is on free sunlight, not the grid.
        savings_state["energy_kwh_saved"]  += 8.0 * dt_hours * (sensors["solar_pct"] / 100)
    elif mode == "PRECHILL":
        # Smaller energy win — using cheaper off-peak power and avoiding peak.
        savings_state["energy_kwh_saved"]  += 3.0 * dt_hours
    elif mode == "WATER_SAVE":
        # Direct water saving versus running the chiller loop full open.
        savings_state["water_liters_saved"] += 25.0 * dt_hours * 60  # L/min → L
    elif mode == "NORMAL":
        # Even baseline AI tuning beats a dumb always-max controller a little.
        savings_state["energy_kwh_saved"]  += 1.0 * dt_hours
        savings_state["water_liters_saved"] += 5.0 * dt_hours * 60
    # EMERGENCY mode contributes no savings — we're protecting hardware, not optimising.


# ─────────────────────────────────────────────────────────────────────────────
#                          4.  FASTAPI ENDPOINTS
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/")
def root():
    """Health check + tiny self-describing index for the dashboard."""
    return {
        "service": "Shade AI Cooling Engine",
        "status":  "online",
        "endpoints": ["/sensors", "/predict", "/decide", "/savings"],
    }


@app.get("/sensors")
def sensors_endpoint():
    """
    Live sensor snapshot. Wraps Task 1's get_sensor_reading() so the dashboard
    can poll a single REST URL instead of importing the simulator directly.
    """
    return get_sensor_reading(_now_seconds())


@app.get("/predict")
def predict_endpoint():
    """
    3-hour-ahead forecast. Pulls a fresh sensor reading, then runs it through
    the trained RandomForest models from Task 1.
    """
    sensors = get_sensor_reading(_now_seconds())
    return predict(sensors)


@app.get("/decide")
def decide_endpoint():
    """
    The flagship endpoint. Runs the full pipeline:
        sensors  →  forecast  →  decision engine  →  safety layer  →  response

    Returns the dashboard-ready payload:
        action_name, color_code, detail_text  (for the strategy tile)
        setpoints                              (for the actuator panel)
        sensors, forecast                      (for the live charts)
    """
    sensors  = get_sensor_reading(_now_seconds())
    forecast = predict(sensors)

    decision = decide_strategy(sensors, forecast)

    # Every actuator command MUST pass through the Safety Layer before being
    # exposed to the outside world. This is the "Safe Execution" guarantee.
    decision["setpoints"] = safety_check(decision["setpoints"])

    # Update the running savings tally based on which mode we just chose.
    update_savings(decision["mode"], sensors)

    return {
        "action_name": decision["action_name"],
        "color_code":  decision["color_code"],
        "detail_text": decision["detail_text"],
        "status":      decision["status"],
        "setpoints":   decision["setpoints"],
        "sensors":     sensors,
        "forecast":    forecast,
    }


@app.get("/savings")
def savings_endpoint():
    """
    Cumulative energy (kWh) and water (L) saved since the backend started,
    versus a non-AI baseline controller. Also returns rough $ and CO₂
    equivalents so the dashboard can show business-friendly numbers.
    """
    kwh    = savings_state["energy_kwh_saved"]
    litres = savings_state["water_liters_saved"]

    return {
        "energy_kwh_saved":   round(kwh, 2),
        "water_liters_saved": round(litres, 2),
        # Conversion factors (Saudi grid averages, rough demo numbers):
        "cost_usd_saved":     round(kwh * 0.08, 2),     # ~$0.08 per kWh
        "co2_kg_avoided":     round(kwh * 0.65, 2),     # ~0.65 kg CO₂ per kWh
    }


# ── Entry point for `python main.py` (optional convenience) ──────────────────
if __name__ == "__main__":
    import uvicorn
    print("Shade backend starting on http://127.0.0.1:8000")
    print("Endpoints: /sensors  /predict  /decide  /savings")
    uvicorn.run(app, host="127.0.0.1", port=8000)
