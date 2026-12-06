"use strict";

const $ = selector => document.querySelector(selector);
const number = (n, places = 2) => n == null ? "—" : n.toFixed(places);
const opt = (value, label) => new Option(label, value);
const policyInfo = {
  baseline: ["No monitor", "#777d80"], n1: ["N = 1", "#977b7e"],
  n2: ["N = 2", "#686b70"], n3: ["N = 3", "#e63946"],
  n4: ["N = 4", "#4b5155"], n5: ["N = 5", "#111111"],
  two_of_three: ["2 of 3", "#9a202c"],
};
const cases = {
  bias: ["4 m primary bias", "Only the primary position is biased. Velocity is ideal."],
  velocity: ["Biased and noisy velocity", "Both controllers use 0.15 m/s velocity bias plus temporally correlated error."],
  gust: ["Lateral gust", "An external 0.8 m/s² acceleration acts from 5 to 7 seconds."],
  shared: ["Shared 4 m bias", "The same offset on both position channels cancels in their difference."],
  missing: ["Position loss", "Both monitors switch immediately when the primary position goes missing."],
  outlier: ["Single outlier", "The primary channel is biased for one tick at 3.0 seconds."],
  nominal: ["Nominal noise", "Sensor noise is present throughout. No fault is introduced."],
};
const controls = ["noise", "bias", "policy", "threshold", "case", "tick", "play"].map(id => $("#" + id));
let study, points = [], playFrame = 0, sizeObserver;
const chosen = () => ({
  sigma: +$("#noise").value, bias: +$("#bias").value,
  policy: $("#policy").value, threshold: +$("#threshold").value,
});

function selection(el, choices, selected) {
  el.replaceChildren(...choices.map(([value, label]) => opt(value, label)));
  el.value = selected;
}

function legend(element, keys) {
  element.replaceChildren(...keys.map(key => {
    const span = document.createElement("span");
    span.style.setProperty("--series", policyInfo[key][1]);
    span.textContent = policyInfo[key][0];
    return span;
  }));
}

function plot(canvas, xDomain, yDomain, xTicks, yTicks, opts = {}) {
  const width = canvas.clientWidth, height = canvas.clientHeight;
  if (!width || !height) return null;
  const scale = Math.min(window.devicePixelRatio || 1, 2);
  canvas.width = Math.round(width * scale);
  canvas.height = Math.round(height * scale);
  const ctx = canvas.getContext("2d");
  if (!ctx) return null;
  ctx.scale(scale, scale);
  ctx.font = "11px IBM Plex Mono, Consolas, monospace";
  const box = { left: 36, right: width - 17, top: 17, bottom: height - 26 };
  const x = value => box.left + (box.right - box.left) *
    (xDomain(value) - opts.start) / (opts.end - opts.start);
  const y = value => box.bottom - (box.bottom - box.top) * value / yDomain;
  const line = (a, b, c, d, color, dash = []) => {
    ctx.beginPath(); ctx.setLineDash(dash); ctx.strokeStyle = color; ctx.lineWidth = 1;
    ctx.moveTo(a, b); ctx.lineTo(c, d); ctx.stroke(); ctx.setLineDash([]);
  };
  const path = (values, color, lineWidth) => {
    ctx.beginPath(); ctx.strokeStyle = color; ctx.lineWidth = lineWidth;
    values.forEach(([a, b], i) => i ? ctx.lineTo(x(a), y(b)) : ctx.moveTo(x(a), y(b)));
    ctx.stroke();
  };
  const dot = (a, b, size, color, fill = true) => {
    ctx.beginPath(); ctx.arc(x(a), y(b), size, 0, 2 * Math.PI);
    if (fill) { ctx.fillStyle = color; ctx.fill(); }
    else { ctx.strokeStyle = color; ctx.lineWidth = 2; ctx.stroke(); }
  };
  ctx.fillStyle = "#333333";
  ctx.textAlign = "right";
  yTicks.forEach(value => {
    line(box.left, y(value), box.right, y(value), "#c1c5c8");
    ctx.fillText(String(value), box.left - 7, y(value) + 3);
  });
  ctx.textAlign = "center";
  xTicks.forEach(([value, title]) => {
    line(x(value), box.top, x(value), box.bottom, "#e5e7eb");
    ctx.fillText(title, x(value), box.bottom + 17);
  });
  return { ctx, box, x, y, line, path, dot };
}

function updateSweep() {
  const { sigma, bias, policy, threshold } = chosen();
  const slice = study.sweep.filter(r => r.sigma === sigma && r.bias === bias);
  const row = slice.find(r => r.policy === policy && r.threshold === threshold);
  if (!row) return;
  $("#inspection-title").textContent = policyInfo[policy][0] + " · " + threshold.toFixed(2) + " m";
  $("#false-readout").textContent = row.false + " / " + row.seeds;
  $("#median-readout").textContent = row.median_delay == null ? "No detections" : number(row.median_delay) + " s";
  $("#p90-readout").textContent = number(row.p90_penalized) + " s";
  $("#detection-readout").textContent = row.detected + " post-fault · " + row.early + " early · " + row.missed + " missed";
  $("#uncertainty").textContent = row.false ? "" :
    "Zero observed alarms still allows up to " + number(100 * study.zero_upper) + "% at a one-sided 95% bound.";
  const axis = value => Math.log10(1 + value);
  const graph = plot($("#trade"), axis, study.horizon,
    [0, 1, 5, 10, 25, 50, 100].map(t => [t, t + "%"]), [0, 1, 2, 4, 6, 9],
    { start: 0, end: axis(100) });
  points = [];
  if (!graph) return;
  // Draw the selected rule last so its markers remain legible at overlapping operating points.
  const keys = Object.keys(policyInfo).filter(k => k !== "baseline" && k !== policy).concat(policy);
  keys.forEach(key => {
    const rows = slice.filter(r => r.policy === key).sort((a, b) => a.threshold - b.threshold);
    const values = rows.map(r => [r.false * 100 / r.seeds, r.p90_penalized]);
    graph.ctx.globalAlpha = key === policy ? 1 : 0.62;
    graph.path(values, policyInfo[key][1], key === policy ? 2.5 : 1.15);
    values.forEach(([x, y], i) => {
      graph.dot(x, y, key === policy ? 3.2 : 2.4, policyInfo[key][1]);
      points.push({ x: graph.x(x), y: graph.y(y), row: rows[i] });
    });
    graph.ctx.globalAlpha = 1;
  });
  graph.dot(row.false * 100 / row.seeds, row.p90_penalized, 7, "#111111", false);
}

function choosePoint(event) {
  const rect = event.currentTarget.getBoundingClientRect();
  const x = event.clientX - rect.left, y = event.clientY - rect.top;
  const current = chosen();
  let nearest, distance = 15;
  for (const point of points) {
    const candidate = Math.hypot(point.x - x, point.y - y);
    if (candidate < distance || (candidate === distance && point.row.policy === current.policy)) {
      distance = candidate;
      nearest = point.row;
    }
  }
  if (!nearest) return;
  $("#policy").value = nearest.policy;
  $("#threshold").value = nearest.threshold;
  updateSweep();
}

function rowsForCase() {
  return study.stress.filter(r => r.case === $("#case").value);
}

function updateStress() {
  stopReplay();
  const active = $("#case").value;
  $("#case-note").textContent = cases[active][1];
  $("#stress-rows").replaceChildren(...rowsForCase().map(row => {
    const tr = document.createElement("tr");
    const values = [policyInfo[row.policy][0], row.fallback + " / " + row.seeds,
      number(row.peak, 3) + " m", number(row.final, 3) + " m",
      row.drift == null ? "—" : number(row.drift, 3) + " m"];
    values.forEach((value, index) => {
      const cell = document.createElement(index ? "td" : "th");
      if (!index) cell.scope = "row";
      cell.textContent = value;
      tr.append(cell);
    });
    return tr;
  }));
  updateReplay();
}

function updateReplay() {
  const caseId = $("#case").value;
  const index = +$("#tick").value;
  const series = study.replay[caseId];
  const time = index * study.dt;
  $("#clock").textContent = time.toFixed(1) + " s";
  $("#tick").setAttribute("aria-valuetext", time.toFixed(1) + " seconds");
  const peak = Math.max(...Object.values(series).flatMap(rows => rows.map(row => Math.abs(row[1]))));
  const ceiling = peak <= 0.5 ? 0.5 : Math.ceil(peak);
  const ticks = (ceiling < 1 ? [0, 0.125, 0.25, 0.375, 0.5] :
    Array.from({length: ceiling + 1}, (_, i) => i));
  const chart = plot($("#trace"), value => value, ceiling,
    [0, 3, 6, 9, 12].map(t => [t, t + "s"]), ticks, {start: 0, end: study.duration});
  const marker = (index + 1) * study.dt;
  if (chart && caseId !== "nominal") {
    const at = chart.x(study.onset);
    chart.line(at, chart.box.top, at, chart.box.bottom, "#595e60", [3, 4]);
  }
  if (chart) chart.line(chart.x(marker), chart.box.top, chart.x(marker), chart.box.bottom, "#e63946", [3, 4]);
  $("#trace-reads").replaceChildren(...Object.entries(series).map(([key, rows]) => {
    const [label, color] = policyInfo[key];
    if (chart) {
      chart.path([[0, 0], ...rows.map(row => [(row[0] + 1) * study.dt, Math.abs(row[1])])], color, 1.7);
      chart.dot(marker, Math.abs(rows[index][1]), 3, color);
    }
    const div = document.createElement("div"), dt = document.createElement("dt"), dd = document.createElement("dd");
    dt.textContent = label;
    dd.textContent = (rows[index][2] ? "Fallback" : "Normal") + " · " + number(Math.abs(rows[index][1]), 3) + " m";
    div.append(dt, dd);
    return div;
  }));
}

function stopReplay() {
  if (playFrame) cancelAnimationFrame(playFrame);
  playFrame = 0;
  $("#play").textContent = "Play replay";
  $("#play").setAttribute("aria-pressed", "false");
}

function toggleReplay() {
  if (playFrame) { stopReplay(); return; }
  const slider = $("#tick"), limit = +slider.max;
  if (+slider.value >= limit) { slider.value = 0; updateReplay(); }
  const startingTick = +slider.value;
  const began = performance.now();
  $("#play").textContent = "Pause replay";
  $("#play").setAttribute("aria-pressed", "true");
  const next = now => {
    const tick = Math.min(limit, startingTick + Math.floor((now - began) / (1000 * study.dt)));
    if (+slider.value !== tick) { slider.value = tick; updateReplay(); }
    if (tick === limit) stopReplay();
    else playFrame = requestAnimationFrame(next);
  };
  playFrame = requestAnimationFrame(next);
}

async function boot() {
  const status = $("#load-status");
  try {
    const response = await fetch("results/v2/study.json");
    if (!response.ok) throw new Error("Recorded experiment is unavailable.");
    study = await response.json();
    if (!study.sweep?.length || !study.replay?.bias) throw new Error("Recorded experiment is incomplete.");
    $("#detector-count").textContent = study.detector_runs.toLocaleString("en");
    $("#stress-count").textContent = study.stress_runs.toLocaleString("en");
    const choices = values => values.map(n => [n, n.toFixed(2) + " m"]);
    const keys = Object.keys(policyInfo).filter(k => k !== "baseline");
    selection($("#noise"), choices(study.noise), 0.25);
    selection($("#bias"), choices(study.faults), 0.8);
    selection($("#policy"), keys.map(k => [k, policyInfo[k][0]]), "n3");
    selection($("#threshold"), choices(study.thresholds), study.threshold);
    selection($("#case"), Object.entries(cases).map(([key, values]) => [key, values[0]]), "bias");
    legend($("#trade-legend"), keys);
    legend($("#replay-legend"), Object.keys(study.replay.bias));
    controls.forEach(control => { control.disabled = false; });
    controls.slice(0, 4).forEach(control => control.addEventListener("change", updateSweep));
    $("#case").addEventListener("change", updateStress);
    $("#tick").addEventListener("input", () => { stopReplay(); updateReplay(); });
    $("#trade").addEventListener("click", choosePoint);
    $("#play").addEventListener("click", toggleReplay);
    document.addEventListener("visibilitychange", () => { if (document.hidden) stopReplay(); });
    sizeObserver = new ResizeObserver(() => { updateSweep(); updateReplay(); });
    sizeObserver.observe($("#trade"));
    sizeObserver.observe($("#trace"));
    updateSweep();
    updateStress();
    status.textContent = "";
  } catch (error) {
    controls.forEach(control => { control.disabled = true; });
    status.textContent = "The charts could not load. Use the report and CSV downloads below.";
    console.error(error);
  }
}
boot();
