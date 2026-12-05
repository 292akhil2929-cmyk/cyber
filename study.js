"use strict";

const policies = [
  { id: "baseline", label: "Baseline", color: "#bbc6c4" },
  { id: "one", label: "One sample", color: "#ffb16c" },
  { id: "three", label: "Three samples", color: "#7bdbc0" },
];
const scenarios = {
  disagreement: ["Sustained disagreement", "The primary position gains a 4 m offset at 3.0 s and stays biased."],
  nominal: ["Nominal noise", "Both sources receive independent noise. No simulated position fault is introduced."],
  outlier: ["Single outlier", "The primary position gains a 4 m offset for one tick at 3.0 s."],
  missing: ["Position loss", "The primary reading goes missing at 3.0 s. Both monitored policies switch immediately."],
  shared_bias: ["Shared bias", "Both readings gain the same 4 m offset. Their difference cannot reveal that shared error."],
};
const chart = document.querySelector("#chart");
const slider = document.querySelector("#tick");
const context = chart.getContext("2d");
const statusLine = document.querySelector("#status");
let replay, runs;

async function readCsv(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error("Could not load " + path);
  // These simulator CSVs use identifiers and numbers only, with no quoted fields.
  const [header, ...lines] = (await response.text()).trim().split(/\r?\n/);
  const fields = header.split(",");
  return lines.map(line => Object.fromEntries(line.split(",").map((value, i) => [fields[i], value])));
}

function median(values) {
  const sorted = values.slice().sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
}

function draw(series, scenario, tick) {
  if (!context) return;
  const width = chart.clientWidth;
  const height = chart.clientHeight;
  if (!width || !height) return;
  const ratio = Math.min(window.devicePixelRatio || 1, 2);
  chart.width = Math.round(width * ratio);
  chart.height = Math.round(height * ratio);
  context.scale(ratio, ratio);
  context.font = "11px Consolas, monospace";
  const left = 36, right = width - 14, top = 20, bottom = height - 28;
  const maximum = Math.max(...series.flatMap(rows => rows.map(row => Math.abs(+row.next_position_m))));
  const ceiling = maximum <= 0.5 ? 0.5 : Math.max(1, Math.ceil(maximum));
  const x = t => left + (right - left) * t / 12;
  const y = v => bottom - (bottom - top) * v / ceiling;

  function line(x1, y1, x2, y2, color, dash = []) {
    context.beginPath();
    context.setLineDash(dash);
    context.strokeStyle = color;
    context.lineWidth = 1;
    context.moveTo(x1, y1);
    context.lineTo(x2, y2);
    context.stroke();
    context.setLineDash([]);
  }
  context.fillStyle = "#bdccc1";
  context.textAlign = "right";
  for (let i = 0; i <= 4; i++) {
    const value = ceiling * i / 4;
    line(left, y(value), right, y(value), "#375550");
    context.fillText(value.toFixed(ceiling < 1 ? 2 : 1), left - 4, y(value) + 3);
  }
  context.textAlign = "center";
  for (const time of [0, 3, 6, 9, 12]) {
    context.fillText(time + "s", x(time), bottom + 18);
  }
  if (scenario !== "nominal") {
    line(x(3), top, x(3), bottom, "#7c9c95", [4, 4]);
    context.textAlign = "left";
    context.fillText("fault onset", x(3) + 5, top - 5);
  }
  const marker = Math.min(12, (tick + 1) / 10);
  line(x(marker), top, x(marker), bottom, "#cfdfd8", [2, 5]);
  series.forEach((rows, i) => {
    context.beginPath();
    context.lineWidth = 2;
    context.strokeStyle = policies[i].color;
    let lastY = y(Math.abs(+rows[0].position_m));
    context.moveTo(x(0), lastY);
    rows.forEach(row => {
      const nextX = x((+row.tick + 1) / 10);
      context.lineTo(nextX, lastY);
      lastY = y(Math.abs(+row.next_position_m));
      context.lineTo(nextX, lastY);
    });
    context.stroke();
    context.beginPath();
    context.fillStyle = policies[i].color;
    context.arc(x(marker), y(Math.abs(+rows[tick].next_position_m)), 3, 0, Math.PI * 2);
    context.fill();
  });
}

function selection() {
  return document.querySelector('input[name="scenario"]:checked').value;
}

function renderTrace() {
  if (!replay) return;
  const current = selection();
  const tick = +slider.value;
  const series = policies.map(policy => replay.filter(row => row.scenario === current && row.policy === policy.id));
  document.querySelector("#time").textContent = (tick / 10).toFixed(1) + " s";
  slider.setAttribute("aria-valuetext", "Command at " + (tick / 10).toFixed(1) + " seconds");
  series.forEach((rows, i) => {
    const reading = rows[tick];
    const mode = reading.applied_mode === "fallback" ? "Fallback" : "Normal";
    document.querySelector("#" + policies[i].id + "-now").textContent =
      mode + " · " + Math.abs(+reading.next_position_m).toFixed(3) + " m";
  });
  draw(series, current, tick);
}

function renderScenario() {
  const current = selection();
  const [title, description] = scenarios[current];
  document.querySelector("#summary-caption").textContent = title;
  document.querySelector("#scenario-note").textContent = description;
  const table = document.querySelector("#summary");
  table.replaceChildren(...policies.map(policy => {
    const rows = runs.filter(row => row.scenario === current && row.policy === policy.id);
    const delays = rows.filter(row => row.fallback_delay_s !== "").map(row => +row.fallback_delay_s);
    const values = [
      policy.label,
      rows.filter(row => row.first_fallback_tick !== "").length + " / " + rows.length,
      delays.length ? median(delays).toFixed(2) + " s" : "—",
      median(rows.map(row => +row.peak_deviation_m)).toFixed(3) + " m",
    ];
    const tr = document.createElement("tr");
    values.forEach((value, i) => {
      const cell = document.createElement(i ? "td" : "th");
      if (!i) cell.scope = "row";
      cell.textContent = value;
      tr.append(cell);
    });
    return tr;
  }));
  renderTrace();
}

async function init() {
  try {
    [replay, runs] = await Promise.all([readCsv("results/trace_seed0.csv"), readCsv("results/summary.csv")]);
    if (replay.length !== 1800 || runs.length !== 450) throw new Error("Incomplete data");
    renderScenario();
    slider.disabled = false;
    slider.addEventListener("input", renderTrace);
    document.querySelector("#scenario-list").addEventListener("change", renderScenario);
    new ResizeObserver(renderTrace).observe(chart);
    statusLine.textContent = "The replay shows position at the end of each selected command tick.";
  } catch (error) {
    statusLine.textContent = "The experiment could not load. You can still download the CSV files below.";
    document.querySelector("#summary td").textContent = "Results unavailable";
    console.error(error);
  }
}
init();
