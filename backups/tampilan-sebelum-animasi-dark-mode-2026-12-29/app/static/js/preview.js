function renderScore(gauge) {
  const score = Number(gauge.dataset.score);
  const fraction = Math.max(0, Math.min(1, (score + 4) / 8));
  const angle = fraction * Math.PI;
  const marker = gauge.querySelector("circle");
  gauge.querySelector(".reading").style.strokeDasharray = (fraction * 100) + " 100";
  marker.setAttribute("cx", 100 - 88 * Math.cos(angle));
  marker.setAttribute("cy", 99 - 88 * Math.sin(angle));
  if (score < -2 || score > 3) gauge.classList.add("outside-range");
}

function renderCurve(chart) {
  const points = JSON.parse(chart.dataset.series);
  const height = Number(chart.dataset.height);
  const month = Number(chart.dataset.age);
  const low = Math.floor(Math.min(height, ...points.map(p => p.limit))) - 1;
  const high = Math.ceil(Math.max(height, ...points.map(p => p.median))) + 1;
  const x = age => 52 + (age - points[0].month) * 24;
  const y = value => 125 - (value - low) / (high - low) * 108;

  function draw(tag, attributes, label) {
    const item = document.createElementNS(chart.namespaceURI, tag);
    for (const [key, value] of Object.entries(attributes)) item.setAttribute(key, value);
    if (label !== undefined) item.textContent = label;
    chart.append(item);
  }

  for (const value of [low, Math.round((low + high) / 2), high]) {
    draw("line", {x1: 52, x2: 340, y1: y(value), y2: y(value)});
    draw("text", {x: 45, y: y(value) + 4, "text-anchor": "end"}, value + " cm");
  }
  for (const point of points.filter((_, index) => index % 3 === 0)) {
    draw("text", {x: x(point.month), y: 148, "text-anchor": "middle"}, point.month);
  }
  for (const key of ["median", "limit"]) {
    const coordinates = points.map(point => x(point.month) + "," + y(point[key]));
    draw("polyline", {points: coordinates.join(" "), class: key});
  }
  draw("circle", {cx: x(month), cy: y(height), r: 6});
  draw("text", {x: Math.min(315, Math.max(76, x(month))), y: y(height) + (y(height) > 90 ? -13 : 21),
    "text-anchor": "middle", class: "value"}, height + " cm");
}

document.querySelectorAll(".gauge").forEach(renderScore);
document.querySelectorAll("[data-series]").forEach(renderCurve);

const measurementForm = document.querySelector(".measurements form");
const submitPrediction = measurementForm.querySelector("button");
const originalLabel = submitPrediction.lastChild.textContent;
measurementForm.addEventListener("submit", () => {
  submitPrediction.disabled = true;
  submitPrediction.lastChild.textContent = "Memproses data…";
});
window.addEventListener("pageshow", () => {
  submitPrediction.disabled = false;
  submitPrediction.lastChild.textContent = originalLabel;
});
const resultSummary = document.querySelector("#hasil");
const editData = document.querySelector(".edit-data");
if (editData) {
  const fields = document.querySelector("#child-fields");
  const compact = matchMedia("(max-width: 800px)");
  function toggleFields(open) {
    fields.hidden = !open;
    editData.setAttribute("aria-expanded", String(open));
    editData.textContent = open ? "Tutup formulir" : "Ubah data";
  }
  toggleFields(!compact.matches || !!document.querySelector(".flash-danger"));
  compact.addEventListener("change", () => toggleFields(true));
  editData.addEventListener("click", () => toggleFields(fields.hidden));
}
if (resultSummary && new URLSearchParams(location.search).get("hasil") === "1") {
  resultSummary.focus({preventScroll: true});
  resultSummary.scrollIntoView({block: "nearest"});
  history.replaceState(null, "", "/dashboard");
}
