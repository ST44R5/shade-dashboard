# Shade · ظل
### AI-Powered Data Center Cooling Dashboard
**ACM AI Hackathon · May 2026 · Prince Sultan University — CCIS**

---

## What is this?

Shade is a live interactive dashboard that simulates an AI cooling system for a Riyadh data center. It uses machine learning to predict temperature spikes 3 hours ahead and a reinforcement learning engine to select the optimal cooling action in real time.

---

## Project Structure

```
shade-dashboard/
├── data_simulator.py      # Task 1 — Generates live synthetic sensor data
├── ml_model.py            # Task 1 — Trains RandomForest, predicts 3hr ahead
├── rl_engine.py           # Task 2 — Rule-based RL decision engine
├── main.py                # Task 2 — FastAPI backend (4 endpoints)
└── src/
    ├── App.js             # Task 3 — React dashboard UI
    ├── shade-logo.png     # Project logo
    └── index.js           # React entry point
```

---

## Setup Instructions

### Requirements
- Python 3.9+
- Node.js 18+

---

### Step 1 — Clone the repo

```bash
git clone https://github.com/ST44R5/shade-dashboard.git
cd shade-dashboard
```

---

### Step 2 — Install Python dependencies

```bash
pip install fastapi "uvicorn[standard]" scikit-learn numpy pandas
```

---

### Step 3 — Install frontend dependencies

```bash
cd shade-dashboard
npm install axios recharts
```

If the `shade-dashboard` React app folder doesn't exist yet, create it first:

```bash
npx create-react-app shade-dashboard
cd shade-dashboard
npm install axios recharts
```

Then copy `App.js` and `shade-logo.png` into `shade-dashboard/src/`.

---

### Step 4 — Run the backend

Open **Terminal 1** and run from the root of the repo:

```bash
uvicorn main:app --reload --port 8000
```

You should see:
```
Shade ML — generating training data (n=2000)...
✓ models['temp'] trained
✓ models['water'] trained
✓ models['solar'] trained
INFO: Application startup complete.
```

Test it at: **http://localhost:8000/docs**

---

### Step 5 — Run the frontend

Open **Terminal 2** and run:

```bash
cd shade-dashboard
npm start
```

---

### Step 6 — Open the dashboard

Go to: **http://localhost:3000**

---

## API Endpoints

| Endpoint | What it returns |
|----------|----------------|
| `GET /sensors` | Live sensor readings (temp, solar, water, battery) |
| `GET /predict` | ML predictions 3 hours ahead |
| `GET /decide` | RL cooling action + hardware setpoints |
| `GET /savings` | Running totals: water saved, energy saved, CO₂ avoided |

---

## Demo Features

- **Live sensor cards** — update every 2 seconds
- **Live temperature chart** — with 75°C and 80°C warning lines
- **Live solar output chart** — with 70% threshold line
- **🔥 Simulate Heat Spike button** — ramps temp to 82°C, triggers EMERGENCY COOLING in the RL panel
- **Before vs After table** — Traditional system vs Shade system
- **Live Riyadh clock** — real time + simulated outdoor temperature

---

## Demo Script (5 minutes)

| Time | What to do |
|------|-----------|
| 0:00 | Open `localhost:3000`, let sensors load |
| 0:40 | Point to live sensor cards updating |
| 1:20 | Point to ML prediction panel |
| 2:10 | Point to RL action badge |
| 3:00 | Press 🔥 SIMULATE HEAT SPIKE — watch temp rise and RL switch to EMERGENCY COOLING |
| 4:00 | Point to savings numbers |
| 4:40 | Close with the Shade tagline |

---

## Troubleshooting

**"Module not found: shade-logo.png"**
→ Make sure `shade-logo.png` is inside `shade-dashboard/src/`

**"Could not import module main"**
→ Make sure you're running uvicorn from the root folder, not inside `shade-dashboard/`

**Dashboard shows "Waiting for backend data..."**
→ Make sure uvicorn is running on port 8000 before opening the browser

---

*Built by Team Imperium · Prince Sultan University*
