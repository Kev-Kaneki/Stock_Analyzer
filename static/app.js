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

// The discount part of every request: the slider's rate, and whether to use CAPM instead
const capmBox = document.getElementById("capm");
function rateQuery() {
  return `discount=${slider.value / 100}&capm=${capmBox.checked}`;
}

// Switching CAPM on shows its inputs (from Python) and reloads every company
capmBox.addEventListener("change", async () => {
  const note = document.getElementById("capm-note");
  note.hidden = !capmBox.checked;
  if (capmBox.checked) {
    const inputs = await (await fetch("/api/capm")).json();
    note.textContent =
      `Each rate = 10-year Treasury yield (${(inputs.risk_free * 100).toFixed(2)}%) + beta x market premium ` +
      `(${percent(inputs.market_premium)}, an assumption), kept between 6% and 20%.`;
  }
  load();
});

// Every company from the last request, and the tickers the user has ticked
let allCompanies = [];
const picked = new Set();

async function load() {
  discountLabel.textContent = capmBox.checked ? "CAPM" : slider.value + "%";
  slider.disabled = capmBox.checked;
  const response = await fetch(`/api/companies?${rateQuery()}`);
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
    addCell(row, percent(company.discount), "number");
    addCell(row, percent(company.needed), "number");
    addCell(row, percent(company.delivered), "number");
    addCell(row, gapText(company.gap), "number " + gapClass(company.gap));
    addCell(row, company.warnings.join(" "), "warning");

    const cell = document.createElement("td");
    const button = document.createElement("button");
    button.textContent = "Explain";
    button.addEventListener("click", () => showExplanation(company));
    const detailsButton = document.createElement("button");
    detailsButton.textContent = "Details";
    detailsButton.addEventListener("click", () => showDetails(company.symbol));
    cell.append(detailsButton, " ", button);
    cell.className = "buttons";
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

  const response = await fetch(`/api/explain/${company.symbol}?${rateQuery()}`);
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

// The chart has two layers: the background (grid, axes, dashed line) is redrawn every time,
// while each company's dot is kept and moved, so CSS can make it glide to its new place
const backLayer = svg("g", {}, chart);
const dotLayer = svg("g", {}, chart);
const dotGroups = new Map();

function drawChart(companies) {
  backLayer.replaceChildren();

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
    svg("line", { x1: LEFT, x2: WIDTH - RIGHT, y1: y(v), y2: y(v), class: "grid" }, backLayer);
    svg("text", { x: LEFT - 8, y: y(v) + 4, "text-anchor": "end", class: "axis-text" }, backLayer)
      .textContent = step * 10 + "%";
  }
  for (let step = xLow; step <= xHigh; step++) {
    const v = step / 10;
    svg("line", { x1: x(v), x2: x(v), y1: TOP, y2: HEIGHT - BOTTOM, class: "grid" }, backLayer);
    svg("text", { x: x(v), y: HEIGHT - BOTTOM + 18, "text-anchor": "middle", class: "axis-text" }, backLayer)
      .textContent = step * 10 + "%";
  }

  // Axis titles
  svg("text", { x: (LEFT + WIDTH - RIGHT) / 2, y: HEIGHT - 8, "text-anchor": "middle", class: "axis-text" }, backLayer)
    .textContent = "Growth delivered last year (revenue)";
  svg("text", {
    x: 0, y: 0, "text-anchor": "middle", class: "axis-text",
    transform: `translate(16 ${(TOP + HEIGHT - BOTTOM) / 2}) rotate(-90)`,
  }, backLayer).textContent = "Growth needed per year (free cash flow)";

  // Dashed line where growth needed equals growth delivered, drawn where both axes overlap
  const start = Math.max(xLow, yLow) / 10;
  const end = Math.min(xHigh, yHigh) / 10;
  svg("line", { x1: x(start), y1: y(start), x2: x(end), y2: y(end), class: "equal-line" }, backLayer);

  // One dot per company, with its ticker beside it
  const placed = [];
  const stillShown = new Set();
  for (const c of shown) {
    const cx = x(c.delivered);
    const cy = y(c.needed);
    stillShown.add(c.symbol);

    // First time we see a company, make its group: a dot, hover text and a label
    let group = dotGroups.get(c.symbol);
    if (!group) {
      group = svg("g", { class: "dot-group" }, dotLayer);
      svg("title", {}, svg("circle", { cx: 0, cy: 0, r: 6 }, group));
      svg("text", { x: 10, class: "dot-label" }, group).textContent = c.symbol;
      group.style.transform = `translate(${cx}px, ${cy}px)`;
      dotGroups.set(c.symbol, group);
    }
    group.querySelector("circle").setAttribute("class", "dot " + gapClass(c.gap));
    group.querySelector("title").textContent =
      `${c.name}: needs ${percent(c.needed)} a year, delivered ${percent(c.delivered)}`;

    // Move a label down if it would sit on top of one already drawn
    let labelY = cy + 4;
    while (placed.some((p) => Math.abs(p.x - cx) < 40 && Math.abs(p.y - labelY) < 13)) {
      labelY += 13;
    }
    placed.push({ x: cx, y: labelY });
    group.querySelector("text").setAttribute("y", labelY - cy);

    // Changing the position is all it takes: the CSS transition animates the move
    group.style.transform = `translate(${cx}px, ${cy}px)`;
  }

  // Remove dots for companies that were unticked or have no answer now
  for (const [symbol, group] of dotGroups) {
    if (!stillShown.has(symbol)) {
      group.remove();
      dotGroups.delete(symbol);
    }
  }
}

// Open the details card for one company: price chart and sensitivity table
async function showDetails(symbol) {
  const response = await fetch(`/api/company/${symbol}`);
  const detail = await response.json();

  const card = document.getElementById("details");
  card.hidden = false;
  document.getElementById("details-name").textContent = `${detail.name} (${detail.symbol})`;
  document.getElementById("details-info").textContent =
    `${detail.industry}. Price as of ${detail.as_of}, from Yahoo Finance.`;
  document.getElementById("details-price").textContent = "$" + detail.price.toFixed(2);

  // Green if the price rose over the year, red if it fell
  const direction = detail.year_change >= 0 ? "up" : "down";
  const change = document.getElementById("details-change");
  change.textContent =
    (detail.year_change >= 0 ? "▲ +" : "▼ ") + percent(detail.year_change) + " over the past year";
  change.className = direction;

  drawPriceChart(detail.history, direction);
  drawSensitivity(detail.sensitivity);
  card.scrollIntoView({ behavior: "smooth" });
}

// A line of closing prices with a soft shaded area under it
function drawPriceChart(history, direction) {
  const chartArea = document.getElementById("price-chart");
  chartArea.replaceChildren();
  const width = 640;
  const height = 260;
  const left = 56;
  const right = 16;
  const top = 12;
  const bottom = 30;

  const dates = history.d;
  const prices = history.v;
  const last = prices.length - 1;
  const low = Math.min(...prices);
  const high = Math.max(...prices);

  // Turn a point number and a price into a pixel position
  const x = (i) => left + (i / last) * (width - left - right);
  const y = (p) => height - bottom - ((p - low) / (high - low)) * (height - top - bottom);

  // Four grid lines with price labels, from the lowest price to the highest
  for (let k = 0; k <= 3; k++) {
    const p = low + ((high - low) * k) / 3;
    svg("line", { x1: left, x2: width - right, y1: y(p), y2: y(p), class: "grid" }, chartArea);
    svg("text", { x: left - 8, y: y(p) + 4, "text-anchor": "end", class: "axis-text" }, chartArea)
      .textContent = "$" + p.toFixed(0);
  }

  // First and last dates under the chart
  svg("text", { x: x(0), y: height - 8, class: "axis-text" }, chartArea).textContent = dates[0];
  svg("text", { x: x(last), y: height - 8, "text-anchor": "end", class: "axis-text" }, chartArea)
    .textContent = dates[last];

  // The shaded area and the line itself
  const points = prices.map((p, i) => `${x(i)},${y(p)}`).join(" ");
  const floor = height - bottom;
  svg("polygon", { points: `${x(0)},${floor} ${points} ${x(last)},${floor}`, class: "price-area " + direction }, chartArea);
  svg("polyline", { points: points, class: "price-line " + direction }, chartArea);

  // Invisible points that show the date and price on hover
  prices.forEach((p, i) => {
    const point = svg("circle", { cx: x(i), cy: y(p), r: 4, class: "hover-point" }, chartArea);
    svg("title", {}, point).textContent = `${dates[i]}: $${p.toFixed(2)}`;
  });

  // A dashed line and a dot that follow the slider below the chart
  const markerLine = svg("line", { y1: top, y2: floor, class: "marker-line" }, chartArea);
  const markerDot = svg("circle", { r: 5, class: "marker-dot" }, chartArea);
  const priceSlider = document.getElementById("price-slider");
  const readout = document.getElementById("price-readout");

  function moveMarker() {
    const i = Number(priceSlider.value);
    markerLine.setAttribute("x1", x(i));
    markerLine.setAttribute("x2", x(i));
    markerDot.setAttribute("cx", x(i));
    markerDot.setAttribute("cy", y(prices[i]));
    readout.textContent = `${dates[i]}: $${prices[i].toFixed(2)}`;
  }

  // One slider step per saved price, starting at the latest one
  priceSlider.max = last;
  priceSlider.value = last;
  priceSlider.oninput = moveMarker;
  moveMarker();
}

// Rows are discount rates, columns are long run growth rates
function drawSensitivity(table) {
  const element = document.getElementById("sensitivity");
  element.replaceChildren();

  const header = document.createElement("tr");
  addHeading(header, "Discount rate");
  for (const longRun of table.long_run) {
    addHeading(header, "Long run " + percent(longRun));
  }
  element.appendChild(header);

  for (const row of table.rows) {
    const line = document.createElement("tr");
    addCell(line, percent(row.discount), "");
    row.needed.forEach((needed, j) => {
      const isDefault = row.discount === 0.1 && table.long_run[j] === 0.025;
      addCell(line, percent(needed), "number" + (isDefault ? " default" : ""));
    });
    element.appendChild(line);
  }
}

function addHeading(row, text) {
  const cell = document.createElement("th");
  cell.textContent = text;
  row.appendChild(cell);
}

// Ask Python to compare the ticked companies, then show the answer and its numbered sources
async function comparePicks() {
  const result = document.getElementById("compare-result");
  const text = document.getElementById("compare-text");
  const source = document.getElementById("compare-source");
  const list = document.getElementById("compare-sources");
  result.hidden = false;
  list.replaceChildren();
  source.textContent = "";

  const symbols = [...picked];
  if (symbols.length < 1 || symbols.length > 4) {
    text.textContent = "Tick between 1 and 4 companies first.";
    return;
  }
  text.textContent = "Comparing " + symbols.join(", ") + "... this can take a little while.";

  const response = await fetch(`/api/compare?symbols=${symbols.join(",")}&${rateQuery()}`);
  const answer = await response.json();

  text.textContent = answer.text;
  source.textContent = answer.source === "model"
    ? "Written by a language model, checked: every paragraph cites a source, and every number and source is real."
    : "Plain list of facts: the model was unavailable or failed the checks twice.";

  for (const item of answer.sources) {
    const line = document.createElement("li");
    const link = document.createElement("a");
    link.href = item.url;
    link.target = "_blank";
    link.rel = "noopener";
    link.textContent = item.label;
    line.append("[" + item.id + "] ", link);
    list.appendChild(line);
  }
}
document.getElementById("compare-button").addEventListener("click", comparePicks);

// Redraw whenever the slider moves, and once when the page opens
slider.addEventListener("input", load);
load();
