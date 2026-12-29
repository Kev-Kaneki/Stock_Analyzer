// The page only asks Python for results and draws them. All finance math happens in valuation.py.

const slider = document.getElementById("discount");
const discountLabel = document.getElementById("discount-label");
const rows = document.getElementById("rows");
const chart = document.getElementById("chart");
const notShown = document.getElementById("not-shown");
const picker = document.getElementById("picker");

// Chart size and the empty space around the plot for axis labels
const WIDTH = 640;
const HEIGHT = 440;
const LEFT = 60;
const RIGHT = 20;
const TOP = 20;
const BOTTOM = 50;

// Turn 0.095 into "9.5%"
function percent(value) {
  if (value === null) {
    return "No answer";
  }
  return (value * 100).toFixed(1) + "%";
}

// Show a plus sign on positive gaps, so +5% and -5% are easy to tell apart
function gapText(gap) {
  if (gap === null) {
    return "-";
  }
  // An arrow as well as the color, so the meaning does not rely on seeing red and green
  return (gap > 0 ? "▲ +" : "▼ ") + percent(gap);
}

// "up" (green) if it grew faster than its price needs, "down" (red) if not, "flat" if no answer
function gapClass(gap) {
  if (gap === null) {
    return "flat";
  }
  return gap > 0 ? "up" : "down";
}

// Every company from the last request, and the tickers the user has ticked
let allCompanies = [];
const picked = new Set();

async function load() {
  discountLabel.textContent = slider.value + "%";
  const discount = slider.value / 100;
  const response = await fetch(`/api/companies?discount=${discount}`);
  allCompanies = await response.json();

  // The first time, tick every company and build the tick boxes
  if (picked.size === 0 && !picker.hasChildNodes()) {
    for (const company of allCompanies) {
      picked.add(company.symbol);
    }
    drawPicker();
  }
  render();
}

// Redraw the table and chart with only the ticked companies (no new request needed)
function render() {
  const chosen = allCompanies.filter((c) => picked.has(c.symbol));
  drawTable(chosen);
  drawChart(chosen);
}

// One tick box per company
function drawPicker() {
  picker.replaceChildren();
  for (const company of allCompanies) {
    const label = document.createElement("label");
    const box = document.createElement("input");
    box.type = "checkbox";
    box.checked = picked.has(company.symbol);
    box.addEventListener("change", () => {
      if (box.checked) {
        picked.add(company.symbol);
      } else {
        picked.delete(company.symbol);
      }
      render();
    });
    label.append(box, " " + company.symbol);
    label.title = company.name;
    picker.appendChild(label);
  }
}

// The "All" and "None" buttons tick or untick every box
function pickAll(on) {
  picked.clear();
  if (on) {
    for (const company of allCompanies) {
      picked.add(company.symbol);
    }
  }
  drawPicker();
  render();
}
document.getElementById("pick-all").addEventListener("click", () => pickAll(true));
document.getElementById("pick-none").addEventListener("click", () => pickAll(false));

function drawTable(companies) {
  rows.replaceChildren();
  for (const company of companies) {
    const row = document.createElement("tr");
    addCell(row, company.name, "");
    addCell(row, percent(company.needed), "number");
    addCell(row, percent(company.delivered), "number");
    addCell(row, gapText(company.gap), "number " + gapClass(company.gap));
    addCell(row, company.warnings.join(" "), "warning");

    const cell = document.createElement("td");
    const button = document.createElement("button");
    button.textContent = "Explain";
    button.addEventListener("click", () => showExplanation(company));
    cell.appendChild(button);
    row.appendChild(cell);

    rows.appendChild(row);
  }
}

// Ask Python for a plain words explanation of one company and show it above the table
async function showExplanation(company) {
  const box = document.getElementById("explanation");
  const text = document.getElementById("explanation-text");
  const source = document.getElementById("explanation-source");
  box.hidden = false;
  text.textContent = "Writing an explanation of " + company.name + "...";
  source.textContent = "";

  const discount = slider.value / 100;
  const response = await fetch(`/api/explain/${company.symbol}?discount=${discount}`);
  const result = await response.json();
  text.textContent = result.text;
  source.textContent = result.source === "model"
    ? "Written by a language model from the numbers on this page, and checked for invented numbers."
    : "Plain template: the model was unavailable or used a number that is not on this page.";
}

function addCell(row, text, className) {
  const cell = document.createElement("td");
  cell.textContent = text;
  cell.className = className;
  row.appendChild(cell);
}

// Make one SVG element, like a circle or a line, with the given attributes
function svg(tag, attributes, parent) {
  const element = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const name in attributes) {
    element.setAttribute(name, attributes[name]);
  }
  parent.appendChild(element);
  return element;
}

function drawChart(companies) {
  chart.replaceChildren();

  // Companies with no answer cannot be placed on the chart, so list them under it
  const shown = companies.filter((c) => c.needed !== null);
  const missing = companies.filter((c) => c.needed === null);
  notShown.textContent = missing.length
    ? "Not on the chart, because no growth rate fits: " + missing.map((c) => c.name).join("; ")
    : "";

  // Each axis gets its own range, in whole steps of 10%, always including 0%
  const xLow = Math.floor(Math.min(0, ...shown.map((c) => c.delivered)) * 10);
  let xHigh = Math.ceil(Math.max(0, ...shown.map((c) => c.delivered)) * 10);
  const yLow = Math.floor(Math.min(0, ...shown.map((c) => c.needed)) * 10);
  let yHigh = Math.ceil(Math.max(0, ...shown.map((c) => c.needed)) * 10);
  // With nothing picked both ends are 0%, so widen the range to avoid dividing by zero
  if (xHigh === xLow) {
    xHigh = xLow + 1;
  }
  if (yHigh === yLow) {
    yHigh = yLow + 1;
  }

  // Turn a growth rate into a pixel position
  const x = (v) => LEFT + ((v * 10 - xLow) / (xHigh - xLow)) * (WIDTH - LEFT - RIGHT);
  const y = (v) => HEIGHT - BOTTOM - ((v * 10 - yLow) / (yHigh - yLow)) * (HEIGHT - TOP - BOTTOM);

  // Grid lines and axis numbers every 10%
  for (let step = yLow; step <= yHigh; step++) {
    const v = step / 10;
    svg("line", { x1: LEFT, x2: WIDTH - RIGHT, y1: y(v), y2: y(v), class: "grid" }, chart);
    svg("text", { x: LEFT - 8, y: y(v) + 4, "text-anchor": "end", class: "axis-text" }, chart)
      .textContent = step * 10 + "%";
  }
  for (let step = xLow; step <= xHigh; step++) {
    const v = step / 10;
    svg("line", { x1: x(v), x2: x(v), y1: TOP, y2: HEIGHT - BOTTOM, class: "grid" }, chart);
    svg("text", { x: x(v), y: HEIGHT - BOTTOM + 18, "text-anchor": "middle", class: "axis-text" }, chart)
      .textContent = step * 10 + "%";
  }

  // Axis titles
  svg("text", { x: (LEFT + WIDTH - RIGHT) / 2, y: HEIGHT - 8, "text-anchor": "middle", class: "axis-text" }, chart)
    .textContent = "Growth delivered last year (revenue)";
  svg("text", {
    x: 0, y: 0, "text-anchor": "middle", class: "axis-text",
    transform: `translate(16 ${(TOP + HEIGHT - BOTTOM) / 2}) rotate(-90)`,
  }, chart).textContent = "Growth needed per year (free cash flow)";

  // Dashed line where growth needed equals growth delivered, drawn where both axes overlap
  const start = Math.max(xLow, yLow) / 10;
  const end = Math.min(xHigh, yHigh) / 10;
  svg("line", { x1: x(start), y1: y(start), x2: x(end), y2: y(end), class: "equal-line" }, chart);

  // One dot per company, with its ticker beside it
  const placed = [];
  for (const c of shown) {
    const cx = x(c.delivered);
    const cy = y(c.needed);
    const dot = svg("circle", { cx: cx, cy: cy, r: 6, class: "dot " + gapClass(c.gap) }, chart);
    // Hover text
    svg("title", {}, dot).textContent =
      `${c.name}: needs ${percent(c.needed)} a year, delivered ${percent(c.delivered)}`;

    // Move a label down if it would sit on top of one already drawn
    let labelY = cy + 4;
    while (placed.some((p) => Math.abs(p.x - cx) < 40 && Math.abs(p.y - labelY) < 13)) {
      labelY += 13;
    }
    placed.push({ x: cx, y: labelY });
    svg("text", { x: cx + 10, y: labelY, class: "dot-label" }, chart).textContent = c.symbol;
  }
}

// Redraw whenever the slider moves, and once when the page opens
slider.addEventListener("input", load);
load();
