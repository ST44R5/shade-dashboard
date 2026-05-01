"""
Shade — Task 1: Data Simulator
Generates realistic synthetic sensor readings for a Riyadh data center.

Simulated sensors:
  - server_temp   : Server intake temperature (°C)
  - solar_pct     : Solar panel output (0–100%)
  - water_flow    : Cooling water flow rate (L/min)
  - outdoor_temp  : Outdoor ambient temperature (°C)
  - battery_pct   : Battery storage level (0–100%)
  - hour          : Simulated hour of day (0–24)

Usage:
  from data_simulator import get_sensor_reading
  reading = get_sensor_reading(t_seconds)   # t_seconds = seconds since sim start
"""

import numpy as np
import math


def get_sensor_reading(t_seconds: float) -> dict:
    """
    Returns a dict of sensor values for the given simulation timestamp.

    Args:
        t_seconds: Seconds elapsed since simulation start.
                   The simulation compresses time: 1 real second = 1 sim minute,
                   so 24 real minutes = 1 full simulated day.

    Returns:
        dict with keys: server_temp, solar_pct, water_flow,
                        outdoor_temp, battery_pct, hour
    """
    # Map elapsed seconds to simulated hour of day (cycles every 24 sim-hours)
    hour = (t_seconds / 60) % 24

    # --- Server Temperature ---
    # Base: 65°C at midnight, peaks ~73°C at noon (follows server load + outdoor heat)
    base_temp = 65 + 8 * math.sin(math.pi * hour / 12)
    server_temp = base_temp + np.random.normal(0, 0.8)   # ±0.8°C sensor noise

    # --- Solar Output ---
    # Bell curve centred at 12:00 (noon), drops to 0 at night
    solar = max(0, 100 * math.exp(-0.5 * ((hour - 12) / 3) ** 2))
    solar += np.random.normal(0, 3)   # ±3% cloud variation

    # --- Water Flow Rate ---
    # Tracks server load curve: higher midday, lower at night
    water_flow = 12 + 4 * math.sin(math.pi * hour / 12) + np.random.normal(0, 0.5)

    # --- Outdoor Temperature ---
    # Riyadh profile: ~28°C at dawn, peaks ~43°C mid-afternoon
    outdoor_temp = 28 + 15 * math.sin(math.pi * (hour - 6) / 12)

    # --- Battery Level ---
    # Charges during solar hours, drains at night; clamped to [20, 100]%
    battery = min(100, max(20, 60 + solar * 0.3 - 5 * math.sin(hour)))

    return {
        "server_temp":  round(server_temp, 1),
        "solar_pct":    round(min(100, max(0, solar)), 1),
        "water_flow":   round(water_flow, 2),
        "outdoor_temp": round(outdoor_temp, 1),
        "battery_pct":  round(battery, 1),
        "hour":         round(hour, 2),
    }


# ── Quick sanity check ───────────────────────────────────────────────────────
if __name__ == "__main__":
    print("data_simulator.py — spot check across 24 simulated hours\n")
    print(f"{'Hour':>5}  {'Srv°C':>6}  {'Solar%':>7}  {'H2O L/m':>8}  {'Out°C':>6}  {'Batt%':>6}")
    print("-" * 52)
    for h in range(0, 25, 3):
        r = get_sensor_reading(h * 60)   # h hours → h*60 seconds
        print(
            f"{r['hour']:>5.1f}  "
            f"{r['server_temp']:>6.1f}  "
            f"{r['solar_pct']:>7.1f}  "
            f"{r['water_flow']:>8.2f}  "
            f"{r['outdoor_temp']:>6.1f}  "
            f"{r['battery_pct']:>6.1f}"
        )
    print("\n✓ data_simulator.py OK — ready for ml_model.py to import")
