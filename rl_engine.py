"""
Shade — Task 2: RL Decision Engine
Rule-based engine that mimics a trained RL agent's output.

Implements:
  - Phase 3 (Anomaly Detector): catches emergency high-temp situations first
  - Phase 6 (RL Optimizer):     selects best cooling strategy based on predictions

Usage:
  from rl_engine import decide_action
  result = decide_action(sensor_dict, prediction_dict)
"""


def decide_action(sensor: dict, prediction: dict) -> dict:
    """
    Selects the optimal cooling action based on current sensor readings
    and 3-hour-ahead ML predictions.

    Args:
        sensor:     dict from data_simulator.get_sensor_reading()
        prediction: dict from ml_model.predict()

    Returns:
        dict with keys:
          action            (str)   — action name shown on dashboard
          detail            (str)   — explanation text shown on dashboard
          color             (str)   — badge color: red/orange/blue/green/purple
          water_saved_pct   (int)   — estimated water savings %
          energy_saved_pct  (int)   — estimated energy savings %
    """
    temp  = prediction["predicted_temp"]
    solar = prediction["predicted_solar"]
    batt  = sensor["battery_pct"]

    # Phase 3 — Anomaly Detector: emergency bypass (highest urgency)
    if temp > 78:
        return {
            "action":           "EMERGENCY COOLING",
            "detail":           "Deploy thermal storage + maximum chiller power",
            "color":            "red",
            "water_saved_pct":  5,
            "energy_saved_pct": 0,
        }

    # Phase 6 — RL Optimizer: select best high-level strategy
    elif temp > 72 and solar > 60:
        return {
            "action":           "SOLAR + LIQUID COOLING",
            "detail":           "Route solar power to liquid cooling loop",
            "color":            "orange",
            "water_saved_pct":  18,
            "energy_saved_pct": 22,
        }

    elif temp > 68 and batt > 50:
        return {
            "action":           "PRE-CHILL THERMAL STORAGE",
            "detail":           "Begin pre-cooling tank now — spike predicted in 3h",
            "color":            "blue",
            "water_saved_pct":  25,
            "energy_saved_pct": 18,
        }

    elif solar > 70:
        return {
            "action":           "SOLAR PRIORITY MODE",
            "detail":           "Maximise solar usage, reduce grid draw",
            "color":            "green",
            "water_saved_pct":  28,
            "energy_saved_pct": 24,
        }

    else:
        return {
            "action":           "STANDARD COOLING",
            "detail":           "Maintain baseline liquid cooling, monitor trends",
            "color":            "purple",
            "water_saved_pct":  12,
            "energy_saved_pct": 10,
        }


# ── Quick sanity check ───────────────────────────────────────────────────────
if __name__ == "__main__":
    from data_simulator import get_sensor_reading
    from ml_model import predict

    print("rl_engine.py — decision spot check\n")
    print(f"{'Hour':>5}  {'Pred Temp':>10}  {'Solar%':>7}  {'Batt%':>6}  {'Action'}")
    print("-" * 70)

    for h in [0, 6, 10, 12, 15, 20]:
        sensor = get_sensor_reading(h * 60)
        pred   = predict(sensor)
        result = decide_action(sensor, pred)
        print(
            f"{sensor['hour']:>5.1f}  "
            f"{pred['predicted_temp']:>10.1f}  "
            f"{pred['predicted_solar']:>7.1f}  "
            f"{sensor['battery_pct']:>6.1f}  "
            f"{result['action']}"
        )

    print("\n✓ rl_engine.py OK — ready for main.py to import")