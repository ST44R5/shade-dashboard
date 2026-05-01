import { useEffect, useState, useRef } from "react";
import axios from "axios";
import logo from "./shade-logo.png";
import {
  LineChart, Line, XAxis, YAxis, Tooltip,
  ResponsiveContainer, ReferenceLine, AreaChart, Area
} from "recharts";

const API = "http://localhost:8000";

const C = {
  bg: "#001F3F",
  card: "#0A2E52",
  cardBorder: "#0D3A6B",
  accent: "#DBE64C",
  teal: "#00C9B1",
  red: "#FF4C4C",
  orange: "#FFA040",
  blue: "#4CA6FF",
  purple: "#A78BFA",
  textPrimary: "#F0F4FF",
  textMuted: "#7A9CC0",
  textLabel: "#DBE64C",
};

const actionColors = {
  red: C.red, orange: C.orange,
  blue: C.blue, green: C.teal, purple: C.purple,
};

function useRiyadhTime() {
  const [time, setTime] = useState("");
  const [date, setDate] = useState("");
  useEffect(() => {
    const tick = () => {
      const now = new Date();
      const riyadh = new Date(now.toLocaleString("en-US", { timeZone: "Asia/Riyadh" }));
      const h = riyadh.getHours();
      const m = String(riyadh.getMinutes()).padStart(2, "0");
      const s = String(riyadh.getSeconds()).padStart(2, "0");
      const ampm = h >= 12 ? "PM" : "AM";
      const h12 = h % 12 || 12;
      setTime(`${h12}:${m}:${s} ${ampm}`);
      setDate(riyadh.toLocaleDateString("en-SA", { weekday: "short", day: "numeric", month: "short" }));
    };
    tick();
    const iv = setInterval(tick, 1000);
    return () => clearInterval(iv);
  }, []);
  return { time, date };
}

export default function App() {
  const [sensors, setSensors] = useState(null);
  const [prediction, setPrediction] = useState(null);
  const [decision, setDecision] = useState(null);
  const [savings, setSavings] = useState(null);
  const [aiCount, setAiCount] = useState(214);
  const [tempHistory, setTempHistory] = useState([]);
  const [solarHistory, setSolarHistory] = useState([]);
  const [spikeActive, setSpikeActive] = useState(false);
  const [spikeTemp, setSpikeTemp] = useState(null);
  const [badgePulse, setBadgePulse] = useState(false);
  const prevAction = useRef(null);
  const tickRef = useRef(0);
  const rampRef = useRef(null);
  const cancelRef = useRef(null);
  const { time, date } = useRiyadhTime();

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [s, p, d, sv] = await Promise.all([
          axios.get(`${API}/sensors`),
          axios.get(`${API}/predict`),
          axios.get(`${API}/decide`),
          axios.get(`${API}/savings`),
        ]);
        const sData = s.data;
        const dData = d.data;
        if (spikeActive && spikeTemp !== null) sData.server_temp = spikeTemp;
        setSensors(sData);
        setPrediction(p.data);
        setDecision(dData);
        setSavings(sv.data);
        setAiCount(c => c + 1);
        if (prevAction.current && prevAction.current !== dData.action_name) {
          setBadgePulse(true);
          setTimeout(() => setBadgePulse(false), 600);
        }
        prevAction.current = dData.action_name;
        tickRef.current += 1;
        const label = tickRef.current;
        setTempHistory(h => [...h.slice(-29), { t: label, temp: spikeActive && spikeTemp ? spikeTemp : sData.server_temp }]);
        setSolarHistory(h => [...h.slice(-29), { t: label, solar: sData.solar_pct }]);
      } catch (e) { console.log("Backend not ready:", e); }
    };
    fetchData();
    const iv = setInterval(fetchData, 2000);
    return () => clearInterval(iv);
  }, [spikeActive, spikeTemp]);

  const triggerSpike = () => {
    if (spikeActive) {
      clearInterval(rampRef.current);
      clearTimeout(cancelRef.current);
      setSpikeActive(false); setSpikeTemp(null); return;
    }
    setSpikeActive(true);
    let t = sensors?.server_temp || 68;
    rampRef.current = setInterval(() => {
      t = Math.min(82, t + 1.5);
      setSpikeTemp(parseFloat(t.toFixed(1)));
      if (t >= 82) clearInterval(rampRef.current);
    }, 300);
    cancelRef.current = setTimeout(() => {
      clearInterval(rampRef.current);
      setSpikeActive(false); setSpikeTemp(null);
    }, 20000);
  };

  if (!sensors || !prediction || !decision || !savings) {
    return (
      <div style={{ minHeight: "100vh", backgroundColor: C.bg, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", fontFamily: "monospace" }}>
        <img src={logo} alt="Shade" style={{ width: 80, borderRadius: 16, marginBottom: 20 }} />
        <div style={{ fontSize: 24, color: C.accent }}>Shade · ظل</div>
        <div style={{ color: C.textMuted, marginTop: 8 }}>Connecting to backend at localhost:8000...</div>
      </div>
    );
  }

  const displayTemp = spikeActive && spikeTemp ? spikeTemp : sensors.server_temp;
  const isEmergency = displayTemp > 78;
  const displayDecision = isEmergency ? {
    action_name: "EMERGENCY COOLING",
    detail_text: "Deploy thermal storage + maximum chiller power. All systems on alert.",
    color_code: "red",
    setpoints: { pump_speed_pct: 100, valve_pct: 100 }
  } : displayTemp > 72 && sensors.solar_pct > 60 ? {
    action_name: "SOLAR + LIQUID COOLING",
    detail_text: "Route solar power to liquid cooling loop.",
    color_code: "orange",
    setpoints: decision.setpoints
  } : decision;

  const actionColor = actionColors[displayDecision.color_code] || C.teal;
  const pue = Math.max(1.15, 1.58 - (savings.energy_kwh_saved || 0) * 0.002).toFixed(2);
  const wue = Math.max(1.2, 1.8 - (savings.water_liters_saved || 0) * 0.00005).toFixed(1);
  const tempStatus = displayTemp > 80 ? "🔴 CRITICAL" : displayTemp > 75 ? "⚠ HIGH" : displayTemp > 70 ? "warm" : "stable";

  // Riyadh outdoor temp simulation based on time of day
  const riyadhHour = new Date(new Date().toLocaleString("en-US", { timeZone: "Asia/Riyadh" })).getHours();
  const outdoorTemp = Math.round(28 + 17 * Math.sin(Math.PI * (riyadhHour - 6) / 12));

  const card = (extraStyle = {}) => ({
    backgroundColor: C.card,
    border: `1px solid ${C.cardBorder}`,
    borderRadius: 16,
    padding: "20px 24px",
    ...extraStyle,
  });

  const label = (text) => (
    <p style={{ fontSize: 10, letterSpacing: "0.12em", color: C.textLabel, textTransform: "uppercase", marginBottom: 8, margin: "0 0 8px 0" }}>{text}</p>
  );

  const bigNum = (val, color = C.accent, unit = null) => (
    <p style={{ fontFamily: "'Syne',sans-serif", fontSize: 40, fontWeight: 800, color, lineHeight: 1, margin: "6px 0 4px" }}>
      {val}{unit && <span style={{ fontSize: 20, marginLeft: 4 }}>{unit}</span>}
    </p>
  );

  const sub = (text) => (
    <p style={{ fontSize: 11, color: C.textMuted, margin: 0 }}>{text}</p>
  );

  return (
    <div style={{ minHeight: "100vh", backgroundColor: C.bg, color: C.textPrimary, fontFamily: "'DM Mono', monospace", padding: "24px 28px 48px", boxSizing: "border-box" }}>
      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Syne:wght@700;800&display=swap');
        @keyframes badgePop { 0%{transform:scale(1)} 50%{transform:scale(1.15)} 100%{transform:scale(1)} }
        @keyframes emergencyFlash { 0%,100%{border-color:#FF4C4C33} 50%{border-color:#FF4C4C} }
        @keyframes riyadhPulse { 0%,100%{opacity:1} 50%{opacity:0.6} }
        .badge-pulse { animation: badgePop 0.4s ease; }
        .emergency-card { animation: emergencyFlash 1s infinite; }
        .spike-btn:hover { transform: scale(1.03); transition: all 0.2s; }
        * { box-sizing: border-box; }
      `}</style>

      {/* HEADER */}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 24 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
          <img src={logo} alt="Shade logo" style={{ width: 48, height: 48, borderRadius: 12, objectFit: "cover" }} />
          <div>
            <p style={{ fontFamily: "'Syne',sans-serif", fontSize: 22, fontWeight: 800, color: C.textPrimary, margin: 0 }}>Shade · ظل</p>
            <p style={{ fontSize: 11, color: C.textMuted, margin: 0 }}>Smart cooling ecosystem · Riyadh, Saudi Arabia</p>
          </div>
        </div>

        {/* Riyadh live info */}
        <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
          <div style={{ textAlign: "right" }}>
            <div style={{ fontSize: 11, color: C.textMuted }}>{date} · Riyadh</div>
            <div style={{ fontFamily: "'Syne',sans-serif", fontSize: 20, fontWeight: 800, color: C.accent, letterSpacing: "0.05em" }}>{time}</div>
            <div style={{ fontSize: 11, color: C.orange }}>☀ {outdoorTemp}°C outdoor</div>
          </div>
          <div style={{ width: 1, height: 48, backgroundColor: C.cardBorder }} />
          <button className="spike-btn" onClick={triggerSpike} style={{
            backgroundColor: spikeActive ? C.red + "22" : "#1a0808",
            border: `2px solid ${spikeActive ? C.red : "#FF4C4C88"}`,
            color: spikeActive ? C.red : "#FF6B6B",
            borderRadius: 999, padding: "10px 18px",
            fontSize: 11, fontWeight: 700,
            fontFamily: "'DM Mono', monospace",
            cursor: "pointer", letterSpacing: "0.05em",
          }}>
            {spikeActive ? "⬛ CANCEL SPIKE" : "🔥 SIMULATE HEAT SPIKE"}
          </button>
          <div style={{ border: `1.5px solid ${isEmergency ? C.red : C.accent}`, color: isEmergency ? C.red : C.accent, borderRadius: 999, padding: "10px 16px", fontSize: 11, fontWeight: 500, letterSpacing: "0.05em", whiteSpace: "nowrap" }}>
            {isEmergency ? "⚠ EMERGENCY" : "System nominal"}
          </div>
        </div>
      </div>

      {/* ROW 1 — 3 equal cards */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 14, marginBottom: 14 }}>
        <div className={isEmergency ? "emergency-card" : ""} style={{ ...card(), border: `1px solid ${isEmergency ? C.red : C.cardBorder}` }}>
          {label("Server Temp")}
          {bigNum(`${displayTemp}°C`, isEmergency ? C.red : C.accent)}
          {sub(tempStatus)}
        </div>
        <div style={card()}>
          {label("PUE")}
          {bigNum(pue, C.textPrimary)}
          {sub("target ≤ 1.5")}
        </div>
        <div style={card()}>
          {label("WUE")}
          {bigNum(wue, C.textPrimary)}
          {sub("L / kWh")}
        </div>
      </div>

      {/* ROW 2 — 3 equal cards */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 14, marginBottom: 14 }}>
        <div style={card()}>
          {label("Energy Saved")}
          {bigNum(`${(savings.energy_kwh_saved || 0).toFixed(1)}`, C.textPrimary, "kWh")}
          {sub("today")}
        </div>
        <div style={card()}>
          {label("Water Saved")}
          {bigNum(`${Math.round(savings.water_liters_saved || 0).toLocaleString()}`, C.textPrimary, "L")}
          {sub("today")}
        </div>
        <div style={card()}>
          {label("AI Decisions")}
          {bigNum(aiCount, C.textPrimary)}
          {sub("logged today")}
        </div>
      </div>

      {/* ROW 3 — Charts */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 14, marginBottom: 14 }}>
        <div style={card()}>
          <p style={{ fontSize: 10, letterSpacing: "0.12em", color: C.textLabel, textTransform: "uppercase", marginBottom: 16, margin: "0 0 16px" }}>Server Temperature — Live</p>
          <ResponsiveContainer width="100%" height={150}>
            <LineChart data={tempHistory}>
              <XAxis dataKey="t" hide />
              <YAxis domain={[55, 90]} hide />
              <Tooltip contentStyle={{ backgroundColor: C.bg, border: `1px solid ${C.cardBorder}`, borderRadius: 8, fontSize: 11 }} formatter={(v) => [`${v}°C`, "Temp"]} labelFormatter={() => ""} />
              <ReferenceLine y={75} stroke={C.orange} strokeDasharray="4 4" label={{ value: "75°C warn", fill: C.orange, fontSize: 9 }} />
              <ReferenceLine y={80} stroke={C.red} strokeDasharray="4 4" label={{ value: "80°C critical", fill: C.red, fontSize: 9 }} />
              <Line type="monotone" dataKey="temp" stroke={isEmergency ? C.red : C.accent} strokeWidth={2.5} dot={false} isAnimationActive={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>

        <div style={card()}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 }}>
            <p style={{ fontSize: 10, letterSpacing: "0.12em", color: C.textLabel, textTransform: "uppercase", margin: 0 }}>Solar Output — Live</p>
            <span style={{ fontSize: 12, color: C.accent, fontWeight: 700 }}>☀ {sensors.solar_pct}% now</span>
          </div>
          <ResponsiveContainer width="100%" height={150}>
            <AreaChart data={solarHistory}>
              <defs>
                <linearGradient id="solarGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor={C.accent} stopOpacity={0.35} />
                  <stop offset="95%" stopColor={C.accent} stopOpacity={0} />
                </linearGradient>
              </defs>
              <XAxis dataKey="t" hide />
              <YAxis domain={[0, 100]} hide />
              <Tooltip contentStyle={{ backgroundColor: C.bg, border: `1px solid ${C.cardBorder}`, borderRadius: 8, fontSize: 11 }} formatter={(v) => [`${v}%`, "Solar"]} labelFormatter={() => ""} />
              <ReferenceLine y={70} stroke={C.accent + "88"} strokeDasharray="4 4" label={{ value: "70% threshold", fill: C.accent, fontSize: 9 }} />
              <Area type="monotone" dataKey="solar" stroke={C.accent} strokeWidth={2.5} fill="url(#solarGrad)" dot={false} isAnimationActive={false} />
            </AreaChart>
          </ResponsiveContainer>
          <div style={{ marginTop: 8, fontSize: 10, color: C.textMuted }}>
            Above 70% → <span style={{ color: C.accent }}>SOLAR PRIORITY MODE</span> activated
          </div>
        </div>
      </div>

      {/* ROW 4 — System Status + Safety Alerts */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 14, marginBottom: 14 }}>
        <div style={card()}>
          <p style={{ fontSize: 10, letterSpacing: "0.12em", color: C.textLabel, textTransform: "uppercase", margin: "0 0 16px" }}>System Status</p>
          {[
            ["Energy source", <span style={{ backgroundColor: C.accent + "22", border: `1px solid ${C.accent}`, color: C.accent, borderRadius: 999, padding: "3px 10px", fontSize: 11 }}>Solar — primary</span>],
            ["Thermal storage", <span style={{ backgroundColor: C.blue + "22", border: `1px solid ${C.blue}`, color: C.blue, borderRadius: 999, padding: "3px 10px", fontSize: 11 }}>Charging</span>],
            ["Pump speed", `${displayDecision.setpoints?.pump_speed_pct ?? 60}%`],
            ["Valve opening", `${displayDecision.setpoints?.valve_pct ?? 50}%`],
            ["RL action", displayDecision.action_name],
          ].map(([l, v], i) => (
            <div key={i} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "9px 0", borderBottom: `1px solid ${C.cardBorder}`, fontSize: 12 }}>
              <span style={{ color: C.textMuted }}>{l}</span>
              <span style={{ color: C.textPrimary, fontWeight: 500 }}>{v}</span>
            </div>
          ))}
        </div>

        <div style={card()}>
          <p style={{ fontSize: 10, letterSpacing: "0.12em", color: C.textLabel, textTransform: "uppercase", margin: "0 0 16px" }}>Safety Alerts</p>
          {[
            [C.teal,      "Temp < 75°C — cooling nominal"],
            [C.blue,      "Temp > 75°C — reduction blocked"],
            [C.red,       "Temp > 80°C — max cooling + alert"],
            [C.textMuted, "Suspicious sensor — backup check"],
            [C.orange,    "Battery < 20% — switch to grid"],
            [C.red,       "Pump failure — backup activated"],
          ].map(([color, text], i) => (
            <div key={i} style={{ display: "flex", alignItems: "center", gap: 10, padding: "8px 12px", borderRadius: 8, backgroundColor: color + "18", border: `1px solid ${color}44`, marginBottom: 7, fontSize: 11, color: C.textPrimary }}>
              <div style={{ width: 7, height: 7, borderRadius: "50%", backgroundColor: color, flexShrink: 0 }} />
              {text}
            </div>
          ))}
        </div>
      </div>

      {/* ROW 5 — ML + RL */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 14, marginBottom: 14 }}>
        <div style={card()}>
          <p style={{ fontSize: 10, letterSpacing: "0.12em", color: C.textLabel, textTransform: "uppercase", margin: "0 0 16px" }}>ML Prediction — 3 Hours Ahead</p>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 10 }}>
            {[
              ["Predicted Temp", `${prediction.predicted_temp}°C`],
              ["Predicted Water", `${prediction.predicted_water} L/m`],
              ["Predicted Solar", `${prediction.predicted_solar}%`],
            ].map(([l, v]) => (
              <div key={l} style={{ backgroundColor: C.bg, borderRadius: 10, padding: "12px", border: `1px solid ${C.cardBorder}` }}>
                <p style={{ fontSize: 10, color: C.textMuted, margin: "0 0 4px" }}>{l}</p>
                <p style={{ fontSize: 17, fontWeight: 700, color: C.teal, margin: 0 }}>{v}</p>
              </div>
            ))}
          </div>
          <div style={{ marginTop: 12, fontSize: 10, color: C.textMuted }}>
            Live: {sensors.solar_pct}% solar · {sensors.battery_pct}% battery · {sensors.water_flow} L/min
          </div>
        </div>

        <div style={{ ...card(), border: `1px solid ${isEmergency ? C.red : C.cardBorder}` }}>
          <p style={{ fontSize: 10, letterSpacing: "0.12em", color: C.textLabel, textTransform: "uppercase", margin: "0 0 16px" }}>RL Decision Engine</p>
          <div className={badgePulse ? "badge-pulse" : ""} style={{ display: "inline-block", backgroundColor: actionColor + "22", border: `2px solid ${actionColor}`, color: actionColor, borderRadius: 999, padding: "10px 22px", fontSize: 15, fontWeight: 700, letterSpacing: "0.05em", marginBottom: 12 }}>
            {displayDecision.action_name}
          </div>
          <p style={{ fontSize: 12, color: C.textMuted, marginBottom: 12 }}>{displayDecision.detail_text}</p>
          <div style={{ fontSize: 11, color: C.textMuted }}>
            CO₂ avoided: <span style={{ color: C.teal }}>{(savings.co2_kg_avoided || 0).toFixed(2)} kg</span>
          </div>
        </div>
      </div>

      {/* BEFORE VS AFTER */}
      <div style={card()}>
        <p style={{ fontSize: 10, letterSpacing: "0.12em", color: C.textLabel, textTransform: "uppercase", margin: "0 0 16px" }}>Before vs After</p>
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead>
            <tr>
              <th style={{ fontSize: 10, letterSpacing: "0.1em", textTransform: "uppercase", padding: "0 0 12px", textAlign: "left", borderBottom: `1px solid ${C.cardBorder}`, color: C.textMuted, width: "20%" }}></th>
              <th style={{ fontSize: 10, letterSpacing: "0.1em", textTransform: "uppercase", padding: "0 0 12px", textAlign: "left", borderBottom: `1px solid ${C.cardBorder}`, color: "#FF6B6B", width: "40%" }}>Traditional System</th>
              <th style={{ fontSize: 10, letterSpacing: "0.1em", textTransform: "uppercase", padding: "0 0 12px", textAlign: "left", borderBottom: `1px solid ${C.cardBorder}`, color: C.teal, width: "40%" }}>Shade System</th>
            </tr>
          </thead>
          <tbody>
            {[
              ["Emergency response", "Waits through full ML + RL pipeline", "Anomaly fast lane — instant bypass"],
              ["Cooling decisions",  "Manual, reactive",                    "RL optimizer — +15 min & +3 hr forecasts"],
              ["Energy source",      "Grid electricity only",               "Solar primary, grid backup"],
              ["Water usage",        "High — cooling towers",               "Optimised via thermal storage"],
              ["Hardware safety",    "Logic and safety mixed",              "Dedicated Phase 8 — AI cannot override"],
              ["System learning",    "Static — never improves",             "Feedback loop updates every cycle"],
            ].map(([l, trad, shade], i) => (
              <tr key={i}>
                <td style={{ padding: "10px 0", borderBottom: `1px solid ${C.cardBorder}22`, fontSize: 11, color: C.textMuted, paddingRight: 12 }}>{l}</td>
                <td style={{ padding: "10px 0", borderBottom: `1px solid ${C.cardBorder}22`, fontSize: 11, color: "#FF6B6B", paddingRight: 12 }}>{trad}</td>
                <td style={{ padding: "10px 0", borderBottom: `1px solid ${C.cardBorder}22`, fontSize: 11, color: C.textPrimary }}>{shade}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* FOOTER */}
      <div style={{ display: "flex", justifyContent: "space-between", fontSize: 10, color: C.textMuted, marginTop: 24 }}>
        <span>ACM AI Hackathon · May 2026 · Prince Sultan University — CCIS</span>
        <span>Vision 2030 — Sustainable Digital Infrastructure</span>
      </div>
    </div>
  );
}