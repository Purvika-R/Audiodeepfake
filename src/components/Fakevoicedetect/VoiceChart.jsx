import React, { useEffect, useRef, useState } from "react";
import "./VoiceChart.css";

/**
 * VoiceChart
 * ----------
 * Props (all from detectData returned by /api/detect/):
 *   humanPct  : number  (0–100)
 *   aiPct     : number  (0–100)
 *   result    : string  ("Genuine" | "Deepfake")
 *   mfccData  : number[][]  (optional – 13 × ≤200 array for heatmap)
 *   file      : File object (optional – for waveform canvas)
 */
const VoiceChart = ({ humanPct = 0, aiPct = 0, result = "", mfccData = null, file = null }) => {
  const waveRef  = useRef(null);
  const mfccRef  = useRef(null);
  const [show,   setShow]   = useState(false);
  const [animPct, setAnimPct] = useState({ h: 0, a: 0 });

  const isDeepfake  = result === "Deepfake";
  const accent      = isDeepfake ? "#ff3b4e" : "#00e5a0";
  const accentRgb   = isDeepfake ? "255,59,78" : "0,229,160";

  // Entrance animation
  useEffect(() => {
    const t1 = setTimeout(() => setShow(true), 80);
    const t2 = setTimeout(() => setAnimPct({ h: humanPct, a: aiPct }), 200);
    return () => { clearTimeout(t1); clearTimeout(t2); };
  }, [humanPct, aiPct]);

  // ── Waveform canvas ─────────────────────────────────────────────────────────
  useEffect(() => {
    if (!file || !waveRef.current) return;
    const canvas = waveRef.current;
    const ctx    = canvas.getContext("2d");
    const W = canvas.width, H = canvas.height;

    file.arrayBuffer().then(buf => {
      const ac = new (window.AudioContext || window.webkitAudioContext)();
      ac.decodeAudioData(buf.slice(0), ab => {
        const data = ab.getChannelData(0);
        const step = Math.ceil(data.length / W);
        const amp  = H / 2;

        ctx.clearRect(0, 0, W, H);
        ctx.fillStyle = "#0b0b16";
        ctx.fillRect(0, 0, W, H);

        // subtle grid
        ctx.strokeStyle = "rgba(255,255,255,0.04)";
        ctx.lineWidth = 1;
        for (let y = 0; y <= H; y += 20) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke(); }
        for (let x = 0; x <= W; x += 40) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, H); ctx.stroke(); }

        ctx.strokeStyle = accent;
        ctx.lineWidth = 1.5;
        ctx.shadowColor = accent;
        ctx.shadowBlur = 8;
        ctx.beginPath();
        for (let i = 0; i < W; i++) {
          let mn = 1, mx = -1;
          for (let j = 0; j < step; j++) {
            const d = data[i * step + j] ?? 0;
            if (d < mn) mn = d;
            if (d > mx) mx = d;
          }
          ctx.moveTo(i, (1 + mn) * amp);
          ctx.lineTo(i, (1 + mx) * amp);
        }
        ctx.stroke();
        ctx.shadowBlur = 0;
      }).catch(() => {});
    }).catch(() => {});
  }, [file, accent]);

  // ── MFCC heatmap canvas ─────────────────────────────────────────────────────
  useEffect(() => {
    if (!mfccData || !mfccRef.current) return;
    const canvas = mfccRef.current;
    const ctx    = canvas.getContext("2d");
    const rows   = mfccData.length;
    const cols   = mfccData[0]?.length ?? 0;
    if (!cols) return;

    let mn = Infinity, mx = -Infinity;
    mfccData.forEach(r => r.forEach(v => { if (v < mn) mn = v; if (v > mx) mx = v; }));

    const cW = canvas.width  / cols;
    const cH = canvas.height / rows;

    ctx.clearRect(0, 0, canvas.width, canvas.height);

    mfccData.forEach((row, i) => {
      row.forEach((val, j) => {
        const t = (val - mn) / (mx - mn + 1e-9);
        let r, g, b;
        if (isDeepfake) {
          r = Math.floor(t > 0.5 ? 200 + (t - 0.5) * 110 : t * 400);
          g = Math.floor(t * 60);
          b = Math.floor((1 - t) * 160);
        } else {
          r = 0;
          g = Math.floor(t > 0.5 ? 160 + (t - 0.5) * 180 : t * 320);
          b = Math.floor(t < 0.5 ? 200 - t * 200 : (1 - t) * 160);
        }
        ctx.fillStyle = `rgb(${r},${g},${b})`;
        ctx.fillRect(j * cW, i * cH, cW + 0.5, cH + 0.5);
      });
    });
  }, [mfccData, isDeepfake]);

  // ── SVG donut arc helper ────────────────────────────────────────────────────
  const arc = (pct, r, cx, cy) => {
    const a  = (pct / 100) * 2 * Math.PI - Math.PI / 2;
    const x  = cx + r * Math.cos(a);
    const y  = cy + r * Math.sin(a);
    const lg = pct > 50 ? 1 : 0;
    return pct >= 99.9
      ? `M ${cx} ${cy - r} A ${r} ${r} 0 1 1 ${cx - 0.01} ${cy - r}`
      : `M ${cx} ${cy - r} A ${r} ${r} 0 ${lg} 1 ${x} ${y}`;
  };

  const hu = animPct.h;
  const ai = animPct.a;

  return (
    <div className={`vc-root ${show ? "vc-show" : ""}`}>

      {/* ── Header ── */}
      <div className="vc-header">
        <div className="vc-hdr-left">
          <span className="vc-sys">FOICEDETECT — SPECTRAL ANALYSIS</span>
          <span className="vc-sub">SVM · RBF kernel · 206 acoustic features</span>
        </div>
        <div className={`vc-badge ${isDeepfake ? "vc-fake" : "vc-real"}`}>
          <span className="vc-dot" />
          {isDeepfake ? "⚠ AI VOICE DETECTED" : "✔ HUMAN VOICE VERIFIED"}
        </div>
      </div>

      {/* ── Main grid ── */}
      <div className="vc-grid">

        {/* Donut chart */}
        <div className="vc-card vc-donut-card">
          <span className="vc-card-lbl">VOICE PROBABILITY</span>
          <svg className="vc-donut-svg" viewBox="0 0 200 200">
            {/* Track */}
            <circle cx="100" cy="100" r="70" fill="none"
              stroke="rgba(255,255,255,0.06)" strokeWidth="20"/>
            {/* AI arc */}
            <circle cx="100" cy="100" r="70" fill="none"
              stroke="#ff3b4e" strokeWidth="20"
              strokeDasharray={`${ai / 100 * 439.82} 439.82`}
              strokeDashoffset={-hu / 100 * 439.82}
              strokeLinecap="butt"
              transform="rotate(-90 100 100)"
              style={{ transition: "stroke-dasharray 1.2s cubic-bezier(.4,0,.2,1)" }}
            />
            {/* Human arc */}
            <circle cx="100" cy="100" r="70" fill="none"
              stroke="#00e5a0" strokeWidth="20"
              strokeDasharray={`${hu / 100 * 439.82} 439.82`}
              strokeLinecap="butt"
              transform="rotate(-90 100 100)"
              style={{ transition: "stroke-dasharray 1.2s cubic-bezier(.4,0,.2,1)" }}
            />
            {/* Centre label */}
            <text x="100" y="92" textAnchor="middle"
              style={{ fill: accent, fontSize: "28px", fontFamily: "'Share Tech Mono', monospace", fontWeight: "bold" }}>
              {isDeepfake ? ai.toFixed(0) : hu.toFixed(0)}%
            </text>
            <text x="100" y="114" textAnchor="middle"
              style={{ fill: "rgba(255,255,255,0.4)", fontSize: "11px", fontFamily: "'Share Tech Mono', monospace" }}>
              {isDeepfake ? "AI" : "HUMAN"}
            </text>
          </svg>

          {/* Legend */}
          <div className="vc-legend">
            <div className="vc-leg-item">
              <span className="vc-leg-dot" style={{ background: "#00e5a0" }} />
              <span className="vc-leg-lbl">Human</span>
              <span className="vc-leg-val" style={{ color: "#00e5a0" }}>{hu.toFixed(1)}%</span>
            </div>
            <div className="vc-leg-item">
              <span className="vc-leg-dot" style={{ background: "#ff3b4e" }} />
              <span className="vc-leg-lbl">AI / Synthetic</span>
              <span className="vc-leg-val" style={{ color: "#ff3b4e" }}>{ai.toFixed(1)}%</span>
            </div>
          </div>
        </div>

        {/* Horizontal bars */}
        <div className="vc-card vc-bars-card">
          <span className="vc-card-lbl">CLASSIFICATION BREAKDOWN</span>

          <div className="vc-bar-group">
            <div className="vc-bar-label">
              <span>Human Voice</span>
              <span style={{ color: "#00e5a0" }}>{hu.toFixed(1)}%</span>
            </div>
            <div className="vc-track">
              <div className="vc-fill"
                style={{
                  width: `${hu}%`,
                  background: "linear-gradient(90deg,#009e70,#00e5a0)",
                  transition: "width 1.2s cubic-bezier(.4,0,.2,1)"
                }} />
            </div>
          </div>

          <div className="vc-bar-group">
            <div className="vc-bar-label">
              <span>AI / Synthetic</span>
              <span style={{ color: "#ff3b4e" }}>{ai.toFixed(1)}%</span>
            </div>
            <div className="vc-track">
              <div className="vc-fill"
                style={{
                  width: `${ai}%`,
                  background: "linear-gradient(90deg,#a01020,#ff3b4e)",
                  transition: "width 1.2s cubic-bezier(.4,0,.2,1) 0.15s"
                }} />
            </div>
          </div>

          {/* Threat level */}
          <div className="vc-threat">
            <span className="vc-threat-lbl">THREAT LEVEL</span>
            <div className="vc-threat-bars">
              {[1,2,3,4,5].map(i => {
                const filled = i <= Math.round(ai / 20);
                return (
                  <div key={i} className="vc-tb"
                    style={{
                      background: filled ? `rgba(${accentRgb},${0.4 + i * 0.12})` : "rgba(255,255,255,0.08)",
                      boxShadow:  filled ? `0 0 6px rgba(${accentRgb},0.5)` : "none",
                      transition: `background 0.4s ease ${i * 0.08}s`
                    }} />
                );
              })}
            </div>
            <span className="vc-threat-val" style={{ color: accent }}>
              {ai < 20 ? "LOW" : ai < 50 ? "MODERATE" : ai < 75 ? "HIGH" : "CRITICAL"}
            </span>
          </div>

          {/* Meta */}
          <div className="vc-meta">
            <div className="vc-meta-item">
              <span className="vc-mk">MODEL</span>
              <span className="vc-mv">SVM RBF</span>
            </div>
            <div className="vc-meta-item">
              <span className="vc-mk">FEATURES</span>
              <span className="vc-mv">206-DIM</span>
            </div>
            <div className="vc-meta-item">
              <span className="vc-mk">VERDICT</span>
              <span className="vc-mv" style={{ color: accent }}>{result.toUpperCase()}</span>
            </div>
          </div>
        </div>

        {/* Waveform (full width) */}
        {file && (
          <div className="vc-card vc-wave-card">
            <div className="vc-card-head">
              <span className="vc-card-lbl">AUDIO WAVEFORM</span>
              <span className="vc-badge-sm">RAW SIGNAL</span>
            </div>
            <canvas ref={waveRef} className="vc-canvas" width={720} height={100} />
          </div>
        )}

        {/* MFCC heatmap (full width) */}
        {mfccData && mfccData.length > 0 && (
          <div className="vc-card vc-mfcc-card">
            <div className="vc-card-head">
              <span className="vc-card-lbl">MFCC HEATMAP</span>
              <span className="vc-badge-sm">13 CEPSTRAL COEFFICIENTS × TIME</span>
            </div>
            <canvas ref={mfccRef} className="vc-canvas vc-mfcc-px" width={720} height={120} />
            <div className="vc-axis">
              {Array.from({ length: 13 }, (_, i) => (
                <span key={i} className="vc-axis-lbl">C{i + 1}</span>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Phishing alert banner */}
      {isDeepfake && (
        <div className="vc-alert">
          <span className="vc-alert-icon">⚠</span>
          <div className="vc-alert-body">
            <strong>PHISHING RISK DETECTED</strong>
            <span>This audio exhibits characteristics of AI-synthesised speech. Do not disclose personal or financial information.</span>
          </div>
        </div>
      )}
    </div>
  );
};

export default VoiceChart;
