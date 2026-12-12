"use strict";
const $ = id => document.getElementById(id);
const picker = [$("cohort"), $("date"), $("policy")];
const add = (el, labels) => labels.forEach((v, i) => el.add(new Option(v, i)));
const quantity = n => n.toLocaleString("en-US", {maximumFractionDigits: 1});
const share = x => (100 * x).toFixed(1) + "%";
const signed = x => (x > 0 ? "+" : "") + quantity(x);
const time = i => String(Math.floor(i / 2)).padStart(2, "0") + ":" + (i % 2 ? "30" : "00");
const d = STUDIO;
add(picker[0], d.cohorts);
add(picker[1], d.dates);
add(picker[2], d.policies);
picker[0].value = "2";
picker[1].value = String(d.campaign.findIndex(day => day[2]));
picker[2].value = "1";
let current = 24;
let buttons = [];
const svg = $("chart");
const namespace = "http://www.w3.org/2000/svg";
function node(name, props, content) {
  const item = document.createElementNS(namespace, name);
  Object.entries(props).forEach(([k, v]) => item.setAttribute(k, v));
  if (content !== undefined) item.textContent = content;
  svg.append(item);
  return item;
}
function selection() {
  const [cohort, day, policy] = picker.map(el => Number(el.value));
  return {cohort, day, policy, rows: d.curves[day][cohort]};
}
function inspect(i, focus = false) {
  current = i;
  buttons.forEach((button, j) => {
    button.classList.toggle("active", i === j);
    button.tabIndex = i === j ? 0 : -1;
    button.setAttribute("aria-pressed", String(i === j));
  });
  if (focus) buttons[i].focus();
  const {policy, rows} = selection();
  const row = rows[i];
  const gap = row[policy + 3] - row[6];
  $("inspection").innerHTML = "<strong>" + time(i) + "</strong> · " + quantity(row[0]) + " arrivals · " +
    quantity(row[6]) + " seats required · " + quantity(row[policy + 3]) + " rostered · " + signed(gap) + " pooled gap";
  const cursor = $("chart-cursor");
  if (cursor) {
    cursor.setAttribute("x1", 58 + 14.3 * i);
    cursor.setAttribute("x2", 58 + 14.3 * i);
  }
}
function draw(rows, policy) {
  svg.replaceChildren();
  const bound = Math.ceil(Math.max(...rows.flatMap(r => [r[6], r[policy + 3]])) / 40) * 40;
  const x = i => 58 + 14.3 * i;
  const y = val => 216 - 188 * val / bound;
  const pts = key => rows.map((r, i) => x(i) + "," + y(r[key])).join(" ");
  for (let i = 0; i <= 4; ++i) {
    const tick = bound * i / 4;
    node("line", {x1: 58, y1: y(tick), x2: 730, y2: y(tick), stroke: "#593a51"});
    node("text", {x: 45, y: y(tick) + 4, "text-anchor": "end", fill: "#d2b8ca", "font-size": 15}, tick);
  }
  for (const i of [0, 12, 24, 36, 47]) {
    node("text", {x: x(i), y: 245, "text-anchor": "middle", fill: "#d2b8ca", "font-size": 15}, time(i));
  }
  node("polygon", {points: x(0) + ",216 " + pts(6) + " " + x(47) + ",216", fill: "#b7cb6a", opacity: ".15"});
  node("polyline", {points: pts(6), fill: "none", stroke: "#e4fa94", "stroke-width": "3"});
  node("polyline", {points: pts(policy + 3), fill: "none", stroke: "#f691ba", "stroke-width": "3", "stroke-dasharray": "6 5"});
  node("line", {id: "chart-cursor", x1: x(current), x2: x(current), y1: 28, y2: 216, stroke: "#fbf1f8", "stroke-dasharray": "2 4"});
}
function render() {
  const {day, cohort, policy, rows} = selection();
  const special = d.campaign[day][cohort] ? " · Scheduled launch day" : "";
  $("caption").textContent = d.cohorts[cohort] + " / " + d.dates[day] + special;
  draw(rows, policy);
  $("ribbon").replaceChildren();
  buttons = rows.map((r, i) => {
    const gap = r[policy + 3] - r[6];
    const button = document.createElement("button");
    button.type = "button";
    button.setAttribute("aria-label", time(i) + ": " + signed(gap) + " pooled seats");
    button.title = time(i) + " · " + signed(gap) + " pooled seats";
    if (gap < 0) button.classList.add("bad");
    button.style.setProperty("--opacity", String(.35 + Math.min(.65, Math.abs(gap) / 80)));
    button.addEventListener("click", () => inspect(i));
    button.addEventListener("keydown", e => {
      if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key)) return;
      e.preventDefault();
      const step = e.key === "ArrowLeft" ? i - 1 : i + 1;
      inspect(e.key === "Home" ? 0 : e.key === "End" ? 47 : Math.max(0, Math.min(47, step)), true);
    });
    $("ribbon").append(button);
    return button;
  });
  inspect(current);
  const m = d.daily[day][cohort][policy];
  $("readouts").innerHTML = [[share(m[3] / m[6]), "site intervals understaffed"], [quantity(m[4] / 2), "short seat-hours"], [quantity(m[5] / 2), "excess seat-hours"]]
    .map(([amount, label]) => "<div><strong>" + amount + "</strong><span>" + label + "</span></div>").join("");
  $("table-caption").textContent = "All 28 test days · " + d.cohorts[cohort] + " cohort";
  const [baseline, point, buffer] = d.totals[cohort];
  $("narrative").textContent = "In " + d.cohorts[cohort] + ", the calendar forecast’s test WAPE was " + share(point[1] / point[0]) +
    " vs. " + share(baseline[1] / baseline[0]) + " for last week. The buffered plan left " + share(buffer[3] / buffer[6]) +
    " of site intervals understaffed and added " + quantity((buffer[5] - point[5]) / 2) + " excess seat-hours versus its unbuffered version.";
  $("comparison").innerHTML = d.totals[cohort].map((r, i) => "<tr" + (i === policy ? " class='active'" : "") +
    "><th scope='row'>" + d.policies[i] + "</th>" +
    [share(r[1] / r[0]), (r[2] > 0 ? "+" : "") + share(r[2] / r[0]), share(r[3] / r[6]), quantity(r[4] / 2), quantity(r[5] / 2)]
      .map(x => "<td>" + x + "</td>").join("") + "</tr>").join("");
}
picker.forEach(el => el.addEventListener("change", render));
$("export").addEventListener("click", () => {
  const {day, cohort, policy, rows} = selection();
  const lines = ["date,cohort,policy,interval,arrivals,planned_volume,required_seats,rostered_seats,pooled_gap"];
  rows.forEach((r, i) => lines.push([d.dates[day], d.cohorts[cohort], d.policies[policy], time(i), r[0], r[[1, 2, 7][policy]], r[6], r[3 + policy], r[3 + policy] - r[6]].join(",")));
  const url = URL.createObjectURL(new Blob([lines.join("\n") + "\n"], {type: "text/csv;charset=utf-8"}));
  const a = document.createElement("a");
  a.href = url;
  a.download = "interval-capacity-" + d.dates[day] + ".csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
render();
