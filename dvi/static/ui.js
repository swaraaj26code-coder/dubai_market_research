// Reusable pieces. Each takes plain data from the API and returns an element.
// Quotes come from outside pages, so text is always inserted as text and never as HTML.
export const $ = s => document.querySelector(s);
export function el(tag, props = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) if (v !== undefined && v !== null) k in e && !k.startsWith("aria") ? e[k] = v : e.setAttribute(k, v);
  e.append(...kids.flat(4).filter(k => k || k === 0));
  return e;
}
export function icon(d) {
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"), p = document.createElementNS("http://www.w3.org/2000/svg", "path");
  for (const [k, v] of Object.entries({ viewBox: "0 0 16 16", class: "icon", "aria-hidden": "true" })) s.setAttribute(k, v);
  for (const [k, v] of Object.entries({ d, fill: "none", stroke: "currentColor", "stroke-width": 1.5, "stroke-linecap": "round", "stroke-linejoin": "round" })) p.setAttribute(k, v);
  s.append(p); return s;
}
export const button = (text, onclick, quiet) => el("button", { type: "button", className: quiet ? "quiet" : "", onclick }, text);

// --- Numbers ---
const minus = s => s.replace("-", "−");
export const whole = n => minus(Math.round(n).toLocaleString("en"));
// Every amount in the data is in AED. Only what a person reads or types is turned into rupees, at one fixed rate.
export const currency = { rupees: false, rate: 1 };
export const shown = n => currency.rupees ? n * currency.rate : n;
export const entered = n => currency.rupees ? +(n / currency.rate).toFixed(6) : n;
export const unit = () => currency.rupees ? "rupees" : "AED";
// These three take amounts that are already in the shown currency.
export const amount = n => minus(Math.round(n).toLocaleString(currency.rupees ? "en-IN" : "en"));
export function short(n, tight) {
  const a = Math.abs(n), cut = (d, name) => minus((n / d).toLocaleString("en", { maximumFractionDigits: a / d < 10 ? 2 : a / d < 100 ? 1 : 0 })) + name;
  if (currency.rupees) return a >= 9.95e6 ? cut(1e7, tight ? " Cr" : " crore") : a >= 1e5 ? cut(1e5, tight ? " L" : " lakh") : amount(n);
  return a >= 1e9 ? cut(1e9, "bn") : a >= 999500 ? cut(1e6, "m") : a >= 1e4 ? minus(Math.round(n / 1e3).toString()) + "k" : whole(n);
}
export const money = (n, format = amount) => currency.rupees ? `${Math.round(n) < 0 ? "−" : ""}₹${format(Math.abs(n))}` : `AED ${format(n)}`;
// These take AED.
export const aed = n => money(shown(n), short);
export const exact = n => money(shown(n));
export const plain = n => amount(shown(n));
// Amounts inside a sentence. Quotes, claims and worked formulas are never passed through this, so they stay as written.
const N = "(\\d+(?:,\\d{3})*(?:\\.\\d+)?)", AMOUNT = new RegExp(`AED ([−-]?)${N}(?:(–| to AED | to )${N})?(?: (thousand|million|billion))?`, "g");
export const inWords = text => !currency.rupees ? String(text) : String(text).replace(AMOUNT, (_, below, a, between, b, size) => {
  const turn = x => (size ? short : amount)(shown(+x.replaceAll(",", "") * ({ thousand: 1e3, million: 1e6, billion: 1e9 }[size] || 1)));
  return `${below ? "−" : ""}₹${turn(a)}${b ? between.replace("AED ", "₹") + turn(b) : ""}`;
});
export const percent = n => minus(`${(n * 100).toLocaleString("en", { maximumFractionDigits: Math.abs(n) < 0.1 ? 1 : 0 })}%`);
export function show(m, full) {
  if (m.value === null || m.value === undefined) return m.unit === "MONTH" ? "Not in 5 years" : "Not available";
  const n = m.value;
  const cash = (full ? exact : aed)(n);
  return { AED: cash, SHARE: percent(n), RATIO: `${n.toFixed(1)}×`, MONTH: `Month ${n}`, COUNT: m.note.startsWith("AED") ? cash : `${whole(n)} ${m.note.replace(" a month", "")}` }[m.unit];
}

// Red for a loss. Green only for a result that earns money, never for an idea that merely looks good.
export const tone = m => m.value === null ? "soft" : m.value < 0 ? "bad" : m.result && m.value > 0 ? "good" : "";
export const day = d => new Date(d).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

// --- What a figure rests on ---
const MARKS = { fact: "Verified fact", open: "Partly verified: original source, not confirmed by you", estimate: "Third-party estimate", opinion: "Customer opinion or survey", assumption: "Assumption", yours: "Your figure", calc: "Calculated", view: "Claude's view, an AI hypothesis", unseen: "Unverified: seen only in a search result", out: "Rejected or out of date" };
export const mark = (kind, text) => el("span", { className: `mark ${kind}` }, text || MARKS[kind]);
export const pill = (kind, text) => el("span", { className: `pill ${kind}` }, text || { open: "Partly verified", estimate: "Estimated", opinion: "Opinion or survey", out: "Rejected", fact: "Verified" }[kind]);
export const claimKind = (c, sources) => ["OUTDATED", "CONTRADICTED"].includes(c.status) || c.supported === false ? "out" : c.kind === "OPINION" ? "opinion" : c.status === "VERIFIED" ? "fact" : c.evidence.some(e => sources[e.source_id]?.primary) ? "open" : "estimate";
const BASIS = { evidence: "open", founder_input: "yours", illustrative: "assumption" };
export const inputMark = (i, claims, sources) => i.basis === "evidence" && claims[i.claim] ? mark(claimKind(claims[i.claim], sources)) : mark(BASIS[i.basis]);
export function metricMark(m, claims, sources) {
  if (m.value === null && !m.steps) return mark("assumption", "Not enough evidence");
  if (m.formula === "Input") return inputMark(m.inputs[0], claims, sources);
  if (m.formula === "Taken directly from the source") return mark(claimKind(claims[m.claims[0]], sources));
  const guessed = (m.inputs || []).filter(i => i.basis === "illustrative").length;
  return mark("calc", m.inputs?.length ? guessed ? `${guessed} of ${m.inputs.length} inputs assumed` : "Calculated from sources" : "Calculated");
}

// --- Decisions ---
const WORDS = { PROCEED: ["Proceed", "good", "M3 8.5l3.2 3.2L13 5"], PILOT: ["Pilot only", "go", "M8 2v6l4 2M8 1.5a6.5 6.5 0 100 13 6.5 6.5 0 000-13"], HOLD: ["Hold", "wait", "M5.5 3v10M10.5 3v10"], REJECT: ["Reject", "bad", "M4 4l8 8M12 4l-8 8"] };
export const wordFor = r => WORDS[r][0];
export function badge(r) {
  const [text, c, d] = WORDS[r];
  return el("span", { className: `pill badge ${c}` }, icon(d), text);
}
const LEVEL = { HIGH: "bad", MEDIUM: "wait" };
export const level = x => el("span", { className: `pill ${LEVEL[x] || ""}` }, { HIGH: "High", MEDIUM: "Medium", LOW: "Low", NOT_MEASURED: "Not measured", NOT_RATED: "Not rated" }[x]);

// --- Tables: labelled blocks on a small screen, or when the columns do not fit, unless `scroll` is set ---
// Columns are "Text" or ["Number", "n"] or ["Long text", "text"].
// `sort` holds the plain values behind each row, and turns the headings into sort buttons. Empty values stay last.
export function table(columns, rows, { scroll, sums = [], sort } = {}) {
  const cols = columns.map(c => Array.isArray(c) ? c : [c, ""]);
  const lines = rows.map((r, n) => el("tr", { className: sums.includes(n) ? "sum" : "" }, r.map((x, i) => el("td", { className: cols[i][1], "data-label": cols[i][0] }, x))));
  const body = el("tbody", {}, lines), heads = cols.map(([h, k], i) => el("th", { className: k, scope: "col" }, sort ? button(h, () => order(i)) : h));
  let by = -1, way = 1;
  function order(i) {
    way = by === i ? -way : 1; by = i;
    const next = lines.map((tr, n) => [sort[n][i] ?? null, tr]).sort(([a], [b]) => (a === null) - (b === null) || way * (typeof a === "string" ? a.localeCompare(b) : a - b));
    body.append(...next.map(([, tr]) => tr));
    heads.forEach((h, n) => n === i ? h.setAttribute("aria-sort", way > 0 ? "ascending" : "descending") : h.removeAttribute("aria-sort"));
  }
  const t = el("table", { className: scroll ? "" : "stack" }, el("thead", {}, el("tr", {}, heads)), body);
  const box = el("div", { className: scroll ? "scroll" : "", tabIndex: scroll ? 0 : -1 }, t);
  if (!scroll) new ResizeObserver(() => t.classList.toggle("cards", innerWidth < 900 || box.clientWidth < cols.length * 88)).observe(box);
  return box;
}
export const facts = list => el("dl", { className: "facts" }, list.filter(([, v]) => v).map(([k, v]) => el("div", {}, el("dt", {}, k), el("dd", {}, v))));
