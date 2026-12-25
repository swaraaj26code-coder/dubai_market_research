// Charts drawn at the real width of their container, so text keeps its size on a phone.
import { amount, el, money, percent, short, shown, table, unit } from "./ui.js";

const NS = "http://www.w3.org/2000/svg";
function s(tag, props = {}, ...kids) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(props)) k.startsWith("on") ? e.addEventListener(k.slice(2), v) : k === "fill" || k === "stroke" ? e.style.setProperty(k, v) : e.setAttribute(k, v);
  e.append(...kids.flat(4).filter(k => k || k === 0));
  return e;
}
const text = (x, y, t, props = {}) => s("text", { x, y, ...props }, t);
const line = (x1, y1, x2, y2, stroke = "var(--line)", more = {}) => s("line", { x1, y1, x2, y2, stroke, ...more });

function ticks(low, high, count = 5) {
  const rough = (high - low) / count || 1, step = 10 ** Math.floor(Math.log10(rough)), size = [1, 2, 5, 10].map(k => k * step).find(k => k >= rough), out = [];
  for (let v = Math.ceil(low / size - 1e-9) * size; v <= high + size * 1e-9; v += size) out.push(Math.abs(v) < size / 1e6 ? 0 : v);
  return out;
}
const bounds = (low, high, count) => { const t = ticks(low, high, count), size = t[1] - t[0]; return [Math.floor(low / size + 1e-9) * size, Math.ceil(high / size - 1e-9) * size]; };

// Set once the evidence is loaded.
export const research = { date: "" };
// Title, one line of explanation, the drawing, what it covers, and the same data as a table.
function figure(title, about, legend, draw, data, [period, unit, method]) {
  const plot = el("div", { className: "plot" }), tip = el("div", { className: "tip", hidden: true });
  const node = el("figure", {}, el("figcaption", {}, el("h3", {}, title), el("p", {}, about)), legend && el("div", { className: "legend" }, legend), plot, tip, el("p", { className: "about" }, `Area: Dubai. Period: ${period}. Unit: ${unit}. Source: this app's forecast, from the stored inputs and any you changed. Method: ${method}. Evidence last read ${research.date}.`),
    data && el("details", { className: "no-print" }, el("summary", {}, "Show as a table"), data));
  const say = (x, y, ...kids) => {
    tip.replaceChildren(...kids.flat()); tip.hidden = false;
    const left = plot.offsetLeft + x + 12;
    tip.style.top = `${plot.offsetTop + y}px`; tip.style.left = `${left + tip.offsetWidth > node.clientWidth ? Math.max(0, plot.offsetLeft + x - tip.offsetWidth - 12) : left}px`;
  };
  let width = 0;
  new ResizeObserver(() => { const w = Math.floor(plot.clientWidth); if (w && w !== width) { width = w; tip.hidden = true; plot.replaceChildren(draw(w, say, () => tip.hidden = true)); } }).observe(plot);
  return node;
}
export const key = (color, name, box) => el("span", {}, el("i", { className: `key${box ? " box" : ""}`, style: `background:var(--${color})` }), name);
const row = (color, value, name) => el("div", {}, el("i", { className: "key", style: `background:var(--${color})` }), el("strong", {}, value), ` ${name}`);

// Cumulative cash by month. The dashed line is the money available.
export const NAMES = { base: "Base", conservative: "Cautious", optimistic: "Optimistic" };
const COLOR = { base: "base", conservative: "cautious", optimistic: "optimistic" };
export function cashCurve(series, visible, limit, toggles) {
  series = Object.fromEntries(Object.entries(series).map(([k, v]) => [k, v.map(shown)])); limit = shown(limit);
  const lines = ["conservative", "base", "optimistic"].filter(k => visible.has(k)), all = lines.flatMap(k => series[k]);
  const months = [0, 6, 12, 18, 24, 36, 48, 60];
  return figure("Running cash position over five years", `Money in minus money out since the start, before any funding. The plan runs out where a line drops below the dashed limit of ${money(limit, short)}.`, toggles, (w, say, hide) => {
    const h = w < 500 ? 280 : 340, L = 56, R = 12, T = 12, B = 40;
    const [low, high] = bounds(Math.min(...all, -limit), Math.max(...all, 0)), x = m => L + m / 60 * (w - L - R), y = v => T + (high - v) / (high - low) * (h - T - B);
    const cross = line(0, T, 0, h - B, "var(--neutral)", { visibility: "hidden" }), rings = lines.map(k => s("circle", { r: 5, fill: `var(--${COLOR[k]})`, stroke: "var(--card)", "stroke-width": 2, visibility: "hidden" }));
    let at = 60;
    const point = m => { at = Math.max(0, Math.min(60, m)); for (const e of [cross, ...rings]) e.setAttribute("visibility", "visible"); cross.setAttribute("x1", x(at)); cross.setAttribute("x2", x(at));
      lines.forEach((k, i) => { rings[i].setAttribute("cx", x(at)); rings[i].setAttribute("cy", y(series[k][at])); });
      say(x(at), T, el("b", {}, at ? `Month ${at}` : "Before opening"), lines.map(k => row(COLOR[k], money(series[k][at]), NAMES[k].toLowerCase()))); };
    const off = () => { hide(); for (const e of [cross, ...rings]) e.setAttribute("visibility", "hidden"); };
    return s("svg", { viewBox: `0 0 ${w} ${h}`, height: h, role: "img", tabindex: 0, "aria-label": `Running cash by month. ${lines.map(k => `${NAMES[k]}: lowest ${money(Math.min(...series[k]))}, after five years ${money(series[k][60])}`).join(". ")}. Use the arrow keys to read months.`,
      onpointermove: e => point(Math.round((e.offsetX - L) / (w - L - R) * 60)), onpointerleave: off, onblur: off, onfocus: () => point(at), onkeydown: e => { const d = { ArrowLeft: -1, ArrowRight: 1 }[e.key]; if (d) { e.preventDefault(); point(at + d); } } },
      ticks(low, high).map(v => [line(L, y(v), w - R, y(v), v ? "var(--line)" : "var(--neutral)"), text(L - 8, y(v) + 4, short(v, true), { "text-anchor": "end" })]),
      [0, 12, 24, 36, 48, 60].map(m => text(x(m), h - B + 18, m, { "text-anchor": m === 60 ? "end" : "middle" })), text(L, h - 4, "Months since opening"),
      line(L, y(-limit), w - R, y(-limit), "var(--soft)", { "stroke-width": 1.5, "stroke-dasharray": "6 4" }), text(w - R, y(-limit) - 6, `Limit ${money(limit, short)}`, { "text-anchor": "end" }),
      lines.map(k => s("path", { d: series[k].map((v, m) => `${m ? "L" : "M"}${x(m).toFixed(1)} ${y(v).toFixed(1)}`).join(""), fill: "none", stroke: `var(--${COLOR[k]})`, "stroke-width": 2, "stroke-linejoin": "round" })), cross, rings);
  }, table(["Month", ...lines.map(k => [NAMES[k], "n"])], months.map(m => [String(m), ...lines.map(k => amount(series[k][m]))]), { scroll: true }), ["months 0 to 60 from opening", unit(), "monthly receipts minus payments, added up"]);
}

// Where a name may stand: side of the dot (1 right, -1 left, 0 centred) and distance up or down.
const SPOTS = [[1, 0], [-1, 0], [0, -18], [0, 18], ...[18, 36, 54].flatMap(d => [[1, -d], [1, d], [-1, -d], [-1, d]])];
// One dot per idea. Up is more money back, left is fewer simulated losses.
export function matrix(points, open) {
  return figure("Risk against return", `Higher is a better five-year return in the base case. Further left means fewer simulated futures lose money.${points.length > 6 ? " Dots without a name are named in the table." : ""}`, [...new Map(points.map(p => [p.word, p.color]))].map(([word, color]) => key(color, word, true)), (w, say, hide) => {
    const h = Math.max(320, points.length * 20 + 88), L = 52, R = 12, T = 24, B = 44, [low, high] = bounds(Math.min(-1, ...points.map(p => p.y)), Math.max(1, ...points.map(p => p.y)), 8);
    const x = v => L + v * (w - L - R), y = v => T + (high - v) / (high - low) * (h - T - B);
    // Each name takes the free place nearest to its dot, best idea first. A name that fits nowhere is left out.
    const pen = document.createElement("canvas").getContext("2d"), taken = points.map(p => [x(p.x) - 20, y(p.y) - 9, x(p.x) + 20, y(p.y) + 9]);
    pen.font = "600 12px Inter,system-ui,sans-serif";
    const placed = points.map((p, own) => {
      const cx = x(p.x), cy = y(p.y), wide = pen.measureText(p.short).width;
      for (const [side, dy] of SPOTS) {
        const from = cx + 14 * side - wide * (1 - side) / 2, box = [from, cy + dy - 8, from + wide, cy + dy + 8];
        if (box[0] < L || box[2] > w || box[1] < T - 8 || box[3] > h - B || taken.some((t, i) => i !== own && box[0] < t[2] && box[2] > t[0] && box[1] < t[3] && box[3] > t[1])) continue;
        taken.push(box);
        return { ...p, cx, cy, from, side, dy };
      }
      return { ...p, cx, cy };
    });
    return s("svg", { viewBox: `0 0 ${w} ${h}`, height: h, role: "group", "aria-label": "Risk against return for each idea" },
      ticks(low, high, 8).map(v => [line(L, y(v), w - R, y(v), v ? "var(--line)" : "var(--neutral)"), text(L - 8, y(v) + 4, percent(v), { "text-anchor": "end" })]),
      [0, .25, .5, .75, 1].map(v => text(x(v), h - B + 18, percent(v), { "text-anchor": v === 1 ? "end" : "middle" })), text(L, h - 4, "Simulated futures that lose money"), text(L, 12, "Five-year return, base case"),
      placed.map(p => { const { cx, cy, from, side, dy } = p, tell = () => say(cx, cy, el("b", {}, p.name), el("div", {}, `${percent(p.y)} return, ${percent(p.x)} of futures lose money`));
        return s("g", { class: "dot", tabindex: 0, role: "link", "aria-label": `${p.name}: return ${percent(p.y)}, ${percent(p.x)} of simulated futures lose money`, onclick: () => open(p.id), onkeydown: e => e.key === "Enter" && open(p.id), onpointerenter: tell, onfocus: tell, onpointerleave: hide, onblur: hide },
          s("circle", { cx, cy, r: 14, fill: "transparent" }), side && dy !== 0 && line(cx, cy, cx + 12 * side, cy + dy, "var(--neutral)"), s("circle", { cx, cy, r: 7, fill: `var(--${p.color})`, stroke: "var(--card)", "stroke-width": 2 }),
          from && text(from, cy + dy + 4, p.short, { class: "strong" })); }));
  }, table(["Idea", ["Five-year return", "n"], ["Futures that lose money", "n"]], points.map(p => [p.name, percent(p.y), percent(p.x)])), ["60 months from opening", "%", "return is base-case cash after five years over money needed, losses are counted in 500 simulated runs"]);
}

// How far one assumption alone moves the five-year result.
export function tornado(rows, base, value) {
  rows = rows.map(r => ({ ...r, at_low: shown(r.at_low), at_high: shown(r.at_high) })); base = shown(base);
  const all = rows.flatMap(r => [r.at_low, r.at_high]).concat(base, 0);
  return figure("Which assumptions matter most", `Five-year cash when one number moves across its range and the rest stay at base. The upright line is the base case, ${money(base, short)}.`, [key("danger", "Worse than base", true), key("success", "Better than base", true)], (w, say, hide) => {
    const H = 52, h = rows.length * H + 24, low = Math.min(...all), high = Math.max(...all), x = v => 1 + (v - low) / (high - low || 1) * (w - 2);
    return s("svg", { viewBox: `0 0 ${w} ${h}`, height: h, role: "img", "aria-label": `Biggest effect: ${rows[0].label}` },
      low < 0 && high > 0 && [line(x(0), 0, x(0), h - 20, "var(--neutral)"), text(Math.min(Math.max(x(0), 24), w - 24), h - 4, "Zero", { "text-anchor": "middle" })],
      rows.map((r, i) => { const top = i * H + 22, a = Math.min(r.at_low, r.at_high), b = Math.max(r.at_low, r.at_high), tell = () => say(w / 2, top - 16, el("b", {}, r.label), el("div", {}, `At ${value(r, r.low)}: ${money(r.at_low)}`), el("div", {}, `At ${value(r, r.high)}: ${money(r.at_high)}`));
        const bar = (from, to, color) => to > from && s("rect", { x: x(from), y: top, width: Math.max(1, x(to) - x(from)), height: 14, rx: 3, fill: `var(--${color})` });
        return s("g", { onpointerenter: tell, onpointerleave: hide }, s("rect", { x: 0, y: i * H, width: w, height: H, fill: "transparent" }), text(0, top - 7, r.label[0].toUpperCase() + r.label.slice(1), { class: "strong" }), text(w, top - 7, `${short(a, true)} to ${short(b, true)}`, { "text-anchor": "end" }), bar(Math.min(a, base), base, "danger"), bar(base, Math.max(b, base), "success")); }),
      line(x(base), 0, x(base), h - 20, "var(--ink)", { "stroke-width": 1.5 }));
  }, table(["Assumption", ["Range", "n"], ["Five-year cash", "n"]], rows.map(r => [r.label, `${value(r, r.low)} to ${value(r, r.high)}`, `${amount(r.at_low)} to ${amount(r.at_high)}`])), ["60 months from opening", unit(), "one input at a time, set to its cautious and optimistic value"]);
}

// Spread of simulated results.
export function spread(bins, runs) {
  bins = bins.map(b => ({ ...b, from: shown(b.from), to: shown(b.to) }));
  return figure("Spread of simulated results", `Cash after five years in ${runs} simulated futures. The ranges are mostly assumptions, so this shows how fragile the plan is, not real odds.`, [key("danger", "Loses money", true), key("success", "Makes money", true)], (w, say, hide) => {
    const h = 240, L = 32, R = 4, T = 8, B = 40, top = Math.max(...bins.map(b => b.runs)), [, high] = bounds(0, top), band = (w - L - R) / bins.length, y = v => T + (high - v) / high * (h - T - B), every = Math.ceil(bins.length / (w / 90));
    const zero = bins.findIndex(b => b.from >= 0), mark = i => ((i - (zero < 0 ? 0 : zero)) % every) === 0;
    return s("svg", { viewBox: `0 0 ${w} ${h}`, height: h, role: "img", "aria-label": "Histogram of simulated five-year cash" },
      ticks(0, high, 4).map(v => [line(L, y(v), w - R, y(v), v ? "var(--line)" : "var(--neutral)"), text(L - 8, y(v) + 4, v, { "text-anchor": "end" })]),
      bins.map((b, i) => { const px = L + i * band, bw = Math.min(24, band - 2), tell = () => say(px, T, el("b", {}, `${b.runs} futures`), el("div", {}, `${money(b.from, short)} to ${money(b.to, short)}`));
        return s("g", { onpointerenter: tell, onpointerleave: hide }, s("rect", { x: px, y: T, width: band, height: h - T - B, fill: "transparent" }), b.runs && s("rect", { x: px + 1, y: y(b.runs), width: Math.max(1, band > 26 ? bw : band - 2), height: y(0) - y(b.runs), rx: 2, fill: `var(--${b.from < 0 ? "danger" : "success"})` }), mark(i) && text(px, h - B + 18, short(b.from, true), { "text-anchor": i ? "middle" : "start" })); }),
      text(L, h - 4, `Cash after five years, ${unit()}`));
  }, table(["From", ["To", "n"], ["Futures", "n"]], bins.map(b => [amount(b.from), amount(b.to), String(b.runs)])), ["60 months from opening", `${unit()}, and number of futures`, "the six main inputs are drawn between their cautious and optimistic values"]);
}
