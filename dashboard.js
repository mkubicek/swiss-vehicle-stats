"use strict";
const get = (id) => document.getElementById(id);
const fmt = (n) => n.toLocaleString("en-US");
const percent = (n) => (n == null ? "N/A" : (100 * n).toFixed(1) + "%");
const signed = (n) => (n == null ? "N/A" : (n > 0 ? "+" : "") + fmt(n));
const change = (n) => (n > 0 ? "+" : "") + percent(n);
const dateLabel = (month) =>
  new Date(month + "-01T12:00Z").toLocaleDateString("en-GB", {
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
const repo = "https://github.com/mkubicek/swiss-vehicle-stats/blob/main/";
const element = (tag, text, cls) => {
  const el = document.createElement(tag);
  if (text != null) el.textContent = text;
  if (cls) el.className = cls;
  return el;
};
function link(label, href) {
  const a = element("a", label);
  a.href = href;
  return a;
}
async function read(url) {
  const response = await fetch(url);
  if (!response.ok) throw Error(url);
  return response.json();
}
function table(headers, rows, label) {
  const wrap = element("div", null, "scroll");
  const el = element("table");
  el.setAttribute("aria-label", label);
  const head = el.createTHead().insertRow();
  for (const text of headers) head.append(element("th", text));
  const body = el.createTBody();
  for (const values of rows) {
    const row = body.insertRow();
    for (const value of values) row.insertCell().textContent = value;
  }
  wrap.append(el);
  return wrap;
}
function svgNode(tag, parent, attrs, text) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  if (text != null) node.textContent = text;
  parent.append(node);
  return node;
}
function trend(d) {
  const box = get("trend");
  box.append(element("div", "New passenger car registrations", "sub"));
  const line = element("div", null, "between");
  line.append(
    element("div", fmt(d.total), "big"),
    element("strong", change(d.yoy) + " year over year", d.yoy >= 0 ? "up" : "down"),
  );
  box.append(line);
  const svg = svgNode("svg", box, {
    viewBox: "0 0 480 180",
    role: "img",
    "aria-label": "Monthly registrations compared with one year earlier",
  });
  const max = Math.max(...d.trend.flatMap((r) => [r.total, r.prior]));
  d.trend.forEach(({ month, total, prior }, i) => {
    const group = svgNode("g", svg, { transform: "translate(" + 40 * i + ",0)" });
    svgNode(
      "title",
      group,
      {},
      dateLabel(month) + " · " + fmt(total) + (prior ? " vs " + fmt(prior) + " a year earlier" : ""),
    );
    for (const [n, x, fill] of [
      [prior, 5, "#495871"],
      [total, 19, i === d.trend.length - 1 ? "#8affd1" : "#40b591"],
    ]) {
      if (n == null) continue;
      const height = max ? (n / max) * 138 : 0;
      svgNode("rect", group, { x, y: 148 - height, width: 12, height, rx: 2, fill });
    }
    svgNode(
      "text",
      group,
      { x: 18, y: 170, fill: "#a9b8c9", "text-anchor": "middle", "font-size": 12 },
      dateLabel(month).slice(0, 3),
    );
  });
  const key = element("div", null, "between sub");
  key.append(element("span", "■  Year earlier"), element("span", "■  Latest 12 months", "up"));
  box.append(key);
  const legend = element("div", null, "between legend sub");
  for (const name of ["bev", "plugin"]) {
    const item = element("div", d.measures[name].label + "  ");
    item.append(element("strong", percent(d.measures[name].share)));
    if (name === "plugin" && d.measures.plugin.upper > d.measures.plugin.share)
      item.append(
        element("small", "Up to " + percent(d.measures.plugin.upper) + " including unresolved hybrids"),
      );
    legend.append(item);
  }
  box.append(legend);
}
async function briefing() {
  const [b, d] = await Promise.all(
    ["briefing", "dashboard"].map((k) => read("data/processed/" + k + ".json")),
  );
  if (b.month !== d.month || b.data_date !== d.data_date) throw Error("Release mismatch");
  get("period").textContent = b.label;
  get("status").replaceChildren(
    "ASTRA/IVZ · Data as of " + d.data_date + "  ",
    link("Read full report ↗", repo + "reports/" + b.month + ".md"),
  );
  for (const text of b.sentences) get("story").append(element("p", text));
  trend(d);
  for (const [key, label] of [
    ["monthly", b.label],
    ["ytd", "Year to date"],
  ]) {
    if (key === "ytd" && b.month.endsWith("-01")) continue;
    const block = element("div", null, "rank");
    const title = "Top brands · " + label;
    block.append(
      element("h3", title),
      table(
        ["Rank", "Brand", "Cars", "Share", "Year ago"],
        b[key].map((r) => [
          r.rank + (r.tied ? "=" : ""),
          r.brand,
          fmt(r.count),
          percent(r.share),
          r.previous ?? "–",
        ]),
        title,
      ),
    );
    block.append(element("p", "Year ago shows rank for the same period. = indicates a tie.", "sub"));
    get("ranks").append(block);
  }
  get("fuel").append(
    table(
      ["Powertrain", "Cars", "Share", "Change", "YoY"],
      b.fuels.map((r) => [r.fuel, fmt(r.count), percent(r.share), signed(r.delta), change(r.yoy)]),
      "Powertrains",
    ),
  );
  const archive = get("archive");
  const grid = element("div");
  for (const past of b.earlier) {
    const a = link(dateLabel(past.month) + " ↗", repo + "reports/" + past.month + ".md");
    a.append(
      element("small", fmt(past.total) + " · " + change(past.yoy) + " YoY"),
      element("small", percent(past.bev) + " fully electric"),
    );
    grid.append(a);
  }
  if (b.earlier.length)
    archive.append(
      element("h3", "Earlier briefings"),
      grid,
      element(
        "p",
        "Figures use the latest data. Archived reports reflect their original release.",
        "sub",
      ),
    );
  archive.append(link("All monthly reports ↗", repo.replace("/blob/", "/tree/") + "reports"));
}
briefing().catch(() =>
  get("status").replaceChildren(
    "Briefing unavailable. ",
    link("Browse the reports", repo.replace("/blob/", "/tree/") + "reports"),
  ),
);

const views = {
  ev_race: [
    "Top 10 fully electric brands",
    "BEV registrations over the trailing 12 months.",
    ["Brand", "Registrations"],
  ],
  brand_race: [
    "Top 10 fully electric brands since 2016",
    "Cumulative BEV registrations since January 2016.",
    ["Brand", "Registrations"],
  ],
  model_race: [
    "Largest model gains and losses",
    "Trailing 12-month registrations compared with the preceding 12 months.",
    ["Model", "Latest", "Previous", "Change"],
  ],
  ev_wave: [
    "Fully electric share by canton",
    "Trailing 12 months across 26 Swiss cantons. The market total includes Liechtenstein and special codes.",
    ["Canton", "BEVs", "All cars", "Share"],
  ],
};
const slider = get("slider");
let active,
  data,
  outlines,
  timer,
  tabular = false,
  csvURL;
function stop() {
  clearInterval(timer);
  timer = null;
  get("play").textContent = "Play";
  get("play").setAttribute("aria-pressed", "false");
}
function shade(n) {
  return "hsl(160 51% " + (12 + 65 * n) + "%)";
}
function drawMap(frame) {
  const plot = get("plot");
  const svg = svgNode("svg", plot, {
    viewBox: "0 0 " + outlines.w + " " + outlines.h,
    "aria-label": "BEV share by canton",
  });
  const base = "Switzerland and Liechtenstein · " + percent(frame.national[0] / frame.national[1]);
  const note = element("p", base);
  note.id = "map-note";
  for (const [code, n, total] of frame.rows) {
    const canton = outlines.c[code];
    const strength = total ? ((n / total) * 100) / data.maximum : 0;
    const label =
      canton.name + " · " + fmt(n) + " / " + fmt(total) + " · " + percent(total ? n / total : null);
    const path = svgNode("path", svg, {
      d: canton.d,
      fill: shade(strength),
      stroke: "#0d1117",
      tabindex: 0,
      "aria-label": label,
    });
    svgNode("title", path, {}, label);
    for (const event of ["focus", "pointerenter", "click"])
      path.addEventListener(event, () => (note.textContent = label));
    for (const event of ["blur", "pointerleave"])
      path.addEventListener(event, () => (note.textContent = base));
  }
  for (const [code, n, total] of frame.rows) {
    const { x, y } = outlines.c[code];
    svgNode(
      "text",
      svg,
      {
        x,
        y,
        fill: total && ((n / total) * 100) / data.maximum > 0.58 ? "#091d1c" : "white",
        "font-size": 19,
        "font-weight": 650,
        "text-anchor": "middle",
        "pointer-events": "none",
      },
      code,
    );
  }
  plot.append(note);
  const key = element("div", null, "between sub");
  for (let i = 0; i <= 4; i++) {
    const box = element("span", Math.round((data.maximum * i) / 4) + "%");
    box.style.borderTop = "7px solid " + shade(i / 4);
    box.style.width = "19%";
    key.append(box);
  }
  plot.append(key);
}
function drawBars(rows, models) {
  const value = (row) => (models ? row[3] : row[1]);
  const max = data.maximum;
  let previous;
  for (const row of rows) {
    const n = value(row);
    if (models && (previous == null || Math.sign(n) !== previous))
      get("plot").append(element("h4", n > 0 ? "Gains" : "Losses"));
    previous = Math.sign(n);
    const bar = element("div", null, "bar");
    const track = element("i");
    const color = models ? (n > 0 ? "#4ade80" : "#fb7185") : row[2];
    const width = (100 * Math.abs(n)) / max + "%";
    track.style.background =
      "linear-gradient(to right," + color + " " + width + ",#26303d " + width + ")";
    bar.title = row[0] + " · " + fmt(row[1]) + (models ? " vs " + fmt(row[2]) + " a year earlier" : "");
    bar.append(element("span", row[0]), track, element("b", models ? signed(n) : fmt(n)));
    get("plot").append(bar);
  }
}
function csvField(value) {
  const s = typeof value === "string" && /^[=+@-]/.test(value) ? "'" + value : String(value);
  return '"' + s.replaceAll('"', '""') + '"';
}
function render() {
  if (!data) return;
  const frame = data.frames[Number(slider.value)];
  const [title, , headers] = views[active];
  const rows = frame.rows.map((row) =>
    active === "model_race"
      ? row
      : active === "ev_wave"
        ? [...row, percent(row[2] ? row[1] / row[2] : null)]
        : row.slice(0, 2),
  );
  get("date").textContent = dateLabel(frame.month);
  slider.setAttribute("aria-valuetext", dateLabel(frame.month));
  get("plot").replaceChildren();
  if (tabular)
    get("plot").append(
      table(
        headers,
        rows.map((row) => row.map((v) => (typeof v === "number" ? fmt(v) : v))),
        title,
      ),
    );
  else if (active === "ev_wave") drawMap(frame);
  else drawBars(frame.rows, active === "model_race");
  const csv = [["Month", ...headers], ...rows.map((row) => [frame.month, ...row])]
    .map((row) => row.map(csvField).join(","))
    .join("\r\n");
  if (csvURL) URL.revokeObjectURL(csvURL);
  csvURL = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  get("csv").href = csvURL;
  get("csv").download = active + "-" + frame.month + ".csv";
}
async function select(name) {
  stop();
  active = name;
  data = null;
  slider.disabled = get("play").disabled = true;
  get("csv").removeAttribute("href");
  get("gif").href = "charts/" + name + ".gif";
  get("date").textContent = "";
  get("plot").textContent = "Loading…";
  get("chart-title").textContent = views[name][0];
  get("description").textContent = views[name][1];
  for (const button of get("views").children)
    button.setAttribute("aria-pressed", button.dataset.view === name);
  try {
    const [frames, geometry] = await Promise.all([
      read("charts/" + name + ".json"),
      name === "ev_wave" ? read("data/cantons.json") : null,
    ]);
    if (name !== active) return;
    if (name !== "ev_wave") {
      const column = name === "model_race" ? 3 : 1;
      frames.maximum = Math.max(
        ...frames.frames.map(({ rows }) => Math.max(...rows.map((row) => Math.abs(row[column])))),
      );
    }
    data = frames;
    outlines = geometry;
    slider.max = String(data.frames.length - 1);
    slider.value = slider.max;
    slider.disabled = get("play").disabled = false;
    render();
  } catch {
    if (active === name) get("plot").textContent = "Chart unavailable. Download the GIF below.";
  }
}
for (const button of get("views").children) button.onclick = () => select(button.dataset.view);
slider.oninput = () => {
  stop();
  render();
};
get("table").onclick = () => {
  stop();
  tabular = !tabular;
  get("table").setAttribute("aria-pressed", tabular);
  get("table").textContent = tabular ? "Show chart" : "Show table";
  render();
};
get("play").onclick = () => {
  if (timer) return stop();
  if (slider.value === slider.max) {
    slider.value = 0;
    render();
  }
  get("play").textContent = "Pause";
  get("play").setAttribute("aria-pressed", "true");
  timer = setInterval(() => {
    slider.stepUp();
    render();
    if (slider.value === slider.max) stop();
  }, 300);
};
document.addEventListener("visibilitychange", () => {
  if (document.hidden) stop();
});
new IntersectionObserver(([entry]) => {
  if (!entry.isIntersecting) stop();
}).observe(get("explore"));
select("ev_race");
for (const [name, label] of [
  ["yearly_registrations", "Annual registrations and seasonal forecast"],
  ["powertrain_absolute", "Annual registrations by powertrain"],
  ["brand_rankings", "Top ten brands, full-year and comparable year-to-date ranks and shares"],
  ["ev_taste_lq", "Regional concentration of the top six BEV brands across 26 cantons"],
  ["china_bev_share", "Chinese ownership, joint ventures and brand heritage"],
  ["china_powertrain_mix", "Registrations of Chinese brands by powertrain"],
]) {
  const fig = element("figure");
  const a = link("", "charts/" + name + ".png");
  const image = element("img");
  image.loading = "lazy";
  image.src = a.href;
  image.alt = label;
  a.append(image);
  fig.append(a, element("figcaption", label));
  get("figures").append(fig);
}
