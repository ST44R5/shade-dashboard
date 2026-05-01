"""
Shade — Task 1: ML Prediction Model
Trains a RandomForest to predict sensor conditions 3 hours ahead.

Implements:
  - Phase 4 (State Analyser): feature vector from current sensors
  - Phase 5 (ML Prediction):  3-hour ahead forecasts for temp, water, solar

Three separate RandomForest models are trained:
  models['temp']  → predicted server temperature in 3 hours (°C)
  models['water'] → predicted water flow in 3 hours (L/min)
  models['solar'] → predicted solar output in 3 hours (%)

Usage:
  from ml_model import predict
  result = predict(sensor_dict)   # sensor_dict from data_simulator
"""

import numpy as np
from sklearn.ensemble import RandomForestRegressor
from data_simulator import get_sensor_reading


# ── Training Data Generation ─────────────────────────────────────────────────

def generate_training_data(n: int = 2000):
    """
    Generates n synthetic (current → future) training pairs.

    For each sample:
      X  = current sensor readings (6 features)
      y  = sensor readings 3 simulated hours later (3 targets)

    The 3-hour lookahead is achieved by calling get_sensor_reading(t + 10800)
    where 10800 = 3 hours × 3600 seconds.

    Returns:
        X        : np.ndarray of shape (n, 6)  — feature matrix
        y_temp   : list of n floats            — future server_temp
        y_water  : list of n floats            — future water_flow
        y_solar  : list of n floats            — future solar_pct
    """
    X, y_temp, y_water, y_solar = [], [], [], []

    for _ in range(n):
        t = np.random.uniform(0, 86400)          # random second in one day

        current = get_sensor_reading(t)
        future  = get_sensor_reading(t + 10800)  # +3 simulated hours

        # Feature vector: 6 current sensor values
        X.append([
            current["server_temp"],
            current["solar_pct"],
            current["water_flow"],
            current["outdoor_temp"],
            current["battery_pct"],
            current["hour"],
        ])

        # Regression targets: 3 future values
        y_temp.append(future["server_temp"])
        y_water.append(future["water_flow"])
        y_solar.append(future["solar_pct"])

    return np.array(X), y_temp, y_water, y_solar


# ── Model Training ───────────────────────────────────────────────────────────

print("Shade ML — generating training data (n=2000)...")
X, y_temp, y_water, y_solar = generate_training_data(n=2000)

models = {}
for target_name, y in [("temp", y_temp), ("water", y_water), ("solar", y_solar)]:
    m = RandomForestRegressor(
        n_estimators=50,   # fast to train, accurate enough for demo
        random_state=42,
    )
    m.fit(X, y)
    models[target_name] = m
    print(f"  ✓ models['{target_name}'] trained — {len(y)} samples")

print("Shade ML — all models ready.\n")


# ── Prediction Function (called by Task 2 backend) ───────────────────────────

def predict(sensor_data: dict) -> dict:
    """
    Given current sensor readings, returns 3-hour-ahead predictions.

    Args:
        sensor_data: dict from data_simulator.get_sensor_reading()
                     Keys: server_temp, solar_pct, water_flow,
                           outdoor_temp, battery_pct, hour

    Returns:
        dict with keys:
          predicted_temp  (°C)     — server temperature in 3 hours
          predicted_water (L/min)  — water flow in 3 hours
          predicted_solar (%)      — solar output in 3 hours
    """
    x = [[
        sensor_data["server_temp"],
        sensor_data["solar_pct"],
        sensor_data["water_flow"],
        sensor_data["outdoor_temp"],
        sensor_data["battery_pct"],
        sensor_data["hour"],
    ]]

    return {
        "predicted_temp":  round(float(models["temp"].predict(x)[0]),  1),
        "predicted_water": round(float(models["water"].predict(x)[0]), 2),
        "predicted_solar": round(float(models["solar"].predict(x)[0]), 1),
    }


# ── Quick sanity check ───────────────────────────────────────────────────────

if __name__ == "__main__":
    print("ml_model.py — prediction spot check\n")
    test_hours = [0, 6, 10, 12, 15, 20]

    print(f"{'Hour':>5}  {'Now Tmp':>8}  {'→3h Tmp':>8}  {'Now Sol':>8}  {'→3h Sol':>8}  {'Now H2O':>8}  {'→3h H2O':>8}")
    print("-" * 68)

    for h in test_hours:
        sensor = get_sensor_reading(h * 60)
        pred   = predict(sensor)
        print(
            f"{sensor['hour']:>5.1f}  "
            f"{sensor['server_temp']:>8.1f}  "
            f"{pred['predicted_temp']:>8.1f}  "
            f"{sensor['solar_pct']:>8.1f}  "
            f"{pred['predicted_solar']:>8.1f}  "
            f"{sensor['water_flow']:>8.2f}  "
            f"{pred['predicted_water']:>8.2f}"
        )

    print("\n✓ ml_model.py OK — ready for main.py (Task 2) to import")
