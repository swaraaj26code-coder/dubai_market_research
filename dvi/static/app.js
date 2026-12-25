import { $, aed, badge, button, claimKind, currency, day, el, entered, exact, facts, icon, inputMark, inWords, level, mark, metricMark, percent, pill, plain, show, shown, table, tone, unit, whole, wordFor } from "./ui.js";
import { cashCurve, key, matrix, NAMES, research, spread, tornado } from "./charts.js";

const EXAMPLE = 500000;
const PAGES = { overview: "Overview", ideas: "Dossiers", compare: "Compare", discover: "Discover", findings: "Findings", evidence: "Evidence", sources: "Sources" };
const GROUPS = { Decide: ["overview", "ideas", "compare"], Research: ["discover", "findings", "evidence"] };
const PARENT = { idea: "ideas", sources: "evidence" };
const ICONS = { overview: "M2 2h5v5H2zM9 2h5v5H9zM2 9h5v5H2zM9 9h5v5H9z", ideas: "M6 13h4M6.5 15h3M8 1a4.5 4.5 0 00-2.5 8.2V11h5V9.2A4.5 4.5 0 008 1z", compare: "M3 14V8M8 14V2M13 14V5M1 14h14", evidence: "M3 1.5h7l3 3v10H3zM5.5 9l1.8 1.8L10.5 7", discover: "M7 2.5a4.5 4.5 0 100 9 4.5 4.5 0 000-9M10.3 10.3L14 14", findings: "M2.5 3.5h11M2.5 8h11M2.5 12.5h7" };
const COLOURS = { PROCEED: "success", PILOT: "accent", HOLD: "warning", REJECT: "danger" };
const RESULTS = ["cash_5", "roi", "irr", "ebitda_3", "median"];
const PARTS = { memo: "Decision memo", market: "Market", financials: "Financials", risks: "Risks" };
const TABS = { prices: "Prices", problems: "Problems", market: "Market size", costs: "Costs", gaps: "Gaps", tests: "Tests with customers" };
const ORDER = ["PROCEED", "PILOT", "HOLD", "REJECT"];
const RISKS = { demand: "Too few buyers", competition: "Stronger rivals", regulation: "Rules and licences", money: "Running out of money", delivery: "Work goes wrong", shock: "Another crisis" };
// Your checks and capital stay in this browser and are sent with each request.
const saved = JSON.parse(localStorage.getItem("dvi") || "{}");
saved.reviews ||= {};
const store = () => localStorage.setItem("dvi", JSON.stringify(saved));
let data = null, claims = {}, sources = {}, detail = null, changes = {}, picked = null, plan = null, planned = null, evidenceFor = "", evidenceKind = "";
const hunt = { text: "", sector: "", class: "", country: "", only: "shortlist" };
let filter = { text: "", customer: "", decision: "", sort: "decision" }, curves = new Set(["base", "conservative"]), yearsOf = "base";

// --- Data ---
async function call(path, body, blob) {
  let r;
  try { r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }); }
  catch { throw new Error("The server could not be reached. Check your connection and try again."); }
  if (!r.ok) { const d = await r.json().catch(() => ({})); throw new Error(typeof d.detail === "string" ? d.detail : `The request was not accepted (code ${r.status}).`); }
  return blob ? r.blob() : r.json();
}
const mine = () => ({ reviews: saved.reviews, capital: saved.capital || null });
function say(text, error) { const m = $("#message"); m.textContent = text || ""; m.className = error ? "error" : ""; }
async function busy(work) {
  say(""); $("#view").setAttribute("aria-busy", "true");
  try { await work(); } catch (e) { say(e.message, true); if (!data) $("#view").replaceChildren(el("p", {}, "Nothing could be loaded."), el("p", {}, button("Try again", () => busy(start)))); }
  $("#view").removeAttribute("aria-busy");
}
const named = idea => { for (const k of RESULTS) if (idea.metrics[k]) idea.metrics[k].result = true; return idea; };
const waiting = c => c.status_reason.startsWith("waiting");
async function refresh() {
  data = await call("/api/overview", mine());
  claims = Object.fromEntries(data.claims.map(c => [c.id, c])); sources = Object.fromEntries(data.sources.map(s => [s.id, s])); detail = null; planned = null;
  currency.rate = data.inr_per_aed; currency.rupees = saved.currency === "INR";
  data.ideas.forEach(i => named(i).place = data.opportunities.find(o => o.dossier === i.id)); research.date = day(data.claims.flatMap(c => c.evidence.map(e => e.fetched_on)).sort().at(-1));
  const n = data.claims.filter(waiting).length; $("#todo").textContent = n ? `${n} to check` : ""; $("#todo").title = "Claims waiting for a person to confirm them"; $("#asof").textContent = `Research as of ${research.date}`;
}
const loadIdea = async id => { detail = named(await call("/api/idea", { ...mine(), scenario: id, changes: changes[id] || {} })); };
const caseOf = idea => idea.cases[idea.cases.length - 1];
const capital = () => caseOf(data.ideas[0]).capital;
const ranked = () => [...data.ideas].sort((a, b) => ORDER.indexOf(caseOf(a).recommendation) - ORDER.indexOf(caseOf(b).recommendation) || a.place.rank - b.place.rank);
const cap = t => t[0].toUpperCase() + t.slice(1);
// Matches from the start of a word, so "pet" finds pet food and not "competitors".
const words = s => ` ${s.toLowerCase().replace(/[^a-z0-9]+/g, " ")} `.replace(/^ +/, " ");
const brief = name => { const cut = name.length > 24 ? name.split(/ for | with | on | at /)[0] : name; return cut.length > 30 ? cut.split(" and ")[0] : cut; };

// --- Drawer: how a figure was made, and where it comes from ---
function drawer(title, ...body) {
  const d = $("#drawer"), was = d.open;
  d.replaceChildren(el("div", {}, el("div", { className: "drawer-head" }, el("h2", { id: "drawer-title" }, title), button("Close", () => d.close(), true)), body));
  if (!was) d.showModal();
  d.scrollTop = 0;
}
const claimLink = id => claims[id] ? el("button", { type: "button", className: "link", onclick: () => drawer(`Claim ${id}`, claimCard(claims[id])) }, id) : id;
const linked = text => String(text).split(/(\(?C-\d{2,}\)?)/).map(x => { const id = x.match(/^\(?(C-\d{2,})\)?$/)?.[1]; return id ? el("span", { className: "nowrap" }, x.startsWith("(") && "(", claimLink(id), x.endsWith(")") && ")") : x; });
const rich = text => linked(inWords(text));
function openMetric(m) {
  const missing = m.value === null;
  drawer(m.label, el("p", { className: `exact ${tone(m)}` }, show(m, true)), el("p", {}, metricMark(m, claims, sources)), m.note && el("p", { className: missing ? "" : "soft" }, rich(m.note)),
    m.formula && [el("h4", {}, "Formula"), el("p", {}, m.formula)], m.steps && [el("h4", {}, `With the numbers${currency.rupees ? ", in AED" : ""}`), el("p", {}, linked(m.steps))],
    m.inputs?.length > 0 && [el("h4", {}, "Inputs, base case"), table(["Input", ["Value", "n"], "Rests on"], m.inputs.map(i => [cap(i.label), input(i), el("span", {}, inputMark(i, claims, sources), i.claim && [" ", claimLink(i.claim)])]))],
    m.claims?.length > 0 && [el("h4", {}, "Claims used"), m.claims.length > 4 ? el("p", {}, m.claims.flatMap(id => [claimLink(id), " "])) : m.claims.map(id => claimCard(claims[id]))]);
}
const input = i => i.unit === "share" ? percent(i.value) : i.unit.startsWith("AED") ? currency.rupees ? exact(i.value) : `AED ${i.value.toLocaleString("en")}` : i.unit === "months" ? `${i.value} months` : i.value.toLocaleString("en");
const metric = m => el("button", { type: "button", className: "metric", title: m.formula ? `Formula: ${m.formula}` : "Show why this is missing", onclick: () => openMetric(m) }, el("span", { className: "name" }, m.label), el("span", { className: `value ${m.value === null ? "none" : tone(m)}` }, show(m)), metricMark(m, claims, sources));
const tiles = (idea, keys, more = "") => el("div", { className: `tiles ${more}` }, keys.map(k => idea.metrics[k]).filter(Boolean).map(m => metric(m)));
const fig = m => el("button", { type: "button", className: `figure ${tone(m)}`, onclick: () => openMetric(m), title: "Show the formula and sources" }, show(m));

// --- Claims and sources ---
// Opens the page at the quote itself where the browser supports it.
const deep = e => e.page ? `${e.url}#page=${e.page}` : /\.pdf$/.test(e.url) ? e.url : `${e.url}#:~:text=${encodeURIComponent(e.excerpt.split(" ").slice(0, 8).join(" ")).replace(/-/g, "%2D")}`;
const outside = (url, text) => el("a", { href: /^https:/.test(url) ? url : "#", target: "_blank", rel: "noopener noreferrer" }, text);
const AREA = { DUBAI: "Dubai", UAE: "UAE", OTHER: "Wider area" };
function claimCard(c) {
  const mineNow = saved.reviews[c.id], name = el("input", { value: saved.name || "", autocomplete: "name", maxLength: 100, required: true, pattern: ".*\\S.*", title: "Write your name" });
  const review = supported => () => name.reportValidity() && busy(async () => {
    saved.name = name.value.trim(); saved.reviews[c.id] = { by: saved.name, supported }; store(); await update(c.id);
  });
  return el("article", { className: "card" }, el("h3", {}, c.text), el("p", {}, mark(claimKind(c, sources))), el("p", {}, `${c.id}: ${c.status_reason}. Confidence ${c.confidence.toLowerCase()}.`),
    c.evidence.map(e => [el("blockquote", {}, e.excerpt), facts([["Organisation", sources[e.source_id]?.organisation], ["First published by", e.original], ["Published", e.published_on || "Not stated on the page"], ["Period covered", c.period || "Not stated"], ["Area", AREA[e.geography]], ["Read on", e.fetched_on], ["Page", e.page || "Opens at the quote where your browser allows it"], ["Our reading", e.reason], ["Address", outside(deep(e), e.url)]])]),
    el("details", { className: "no-print" }, el("summary", {}, mineNow ? `You recorded: ${mineNow.supported ? "the source supports this" : "it does not"}` : "Record your own check"), el("p", {}, "Open the address, compare the quote and the claim, then choose."),
      el("div", { className: "row" }, el("label", {}, "Your name, for the record", name), button("The source supports this", review(true), !mineNow?.supported), button("It does not", review(false), mineNow?.supported !== false), mineNow && button("Clear", () => busy(async () => { delete saved.reviews[c.id]; store(); await update(c.id); }), true))));
}
async function update(id) { const inDrawer = $("#drawer").open, at = scrollY; await refresh(); await draw(); scrollTo(0, at); if (inDrawer) drawer(`Claim ${id}`, claimCard(claims[id])); }

// --- Pages ---
function conclusion(list) {
  const by = r => list.filter(i => caseOf(i).recommendation === r), go = by("PROCEED"), pilot = by("PILOT"), hold = by("HOLD");
  if (go.length) return [`Invest in ${go[0].name.toLowerCase()}`, "Every gate passes with the capital you entered. Read the memo before you commit."];
  if (pilot.length) return [`Run one small, capped test: ${pilot[0].name.toLowerCase()}`, "Nothing here is ready for full investment. This idea returns its money in the base case, but its demand and most of its costs are still assumptions."];
  if (hold.length) return ["Hold: the capital is too small for any of these ideas", `${hold[0].name} comes closest. Its base case needs ${aed(hold[0].metrics.need.value)}.`];
  return ["Do not invest in any of these ideas as planned", "Each one still loses money after five years in its base case, or fails a gate that more money cannot fix."];
}
function capitalForm() {
  const box = el("input", { type: "number", min: 1, step: "any", inputMode: "numeric", value: saved.capital ? Math.round(shown(saved.capital)) : "", placeholder: `${plain(EXAMPLE)}, an example` });
  const go = value => busy(async () => { saved.capital = value; store(); await refresh(); await draw(); });
  return el("form", { className: "row no-print", onsubmit: e => { e.preventDefault(); go(entered(+box.value)); } }, el("label", { style: "max-width:280px" }, `Your capital, in ${unit()}`, box), el("button", {}, "Update"), saved.capital && button("Clear", () => go(""), true));
}
const pages = {
  overview() {
    const list = ranked(), top = list[0], c = caseOf(top), m = top.metrics, [head, why] = conclusion(list), pilot = c.recommendation === "PILOT", keep = ["PROCEED", "PILOT"].includes(c.recommendation);
    const total = list.reduce((n, i) => n + i.inputs, 0), backed = list.reduce((n, i) => n + i.evidence_inputs, 0), open = data.claims.filter(waiting).length;
    const proved = kind => data.claims.filter(q => (claimKind(q, sources) === "out" ? "out" : q.status === "VERIFIED" ? "fact" : "open") === kind).length;
    return [
      el("section", { className: "lead" }, el("div", {}, el("p", {}, `With ${exact(c.capital)}${c.supplied ? "" : ", an example amount"}`), el("h1", {}, head), el("p", {}, why),
        el("div", { className: "row" }, el("a", { className: "button", href: `#idea/${top.id}/memo` }, "Read the decision memo"), el("a", { className: "button quiet", href: "#compare" }, "Compare the ideas"))),
        el("div", { className: "card no-print" }, capitalForm(), el("p", { className: "muted", style: "margin-top:8px" }, "Gates and recommendations depend on this amount."))),
      el("section", { className: "answers", "aria-label": "The four questions" },
        answer("Where to invest", "text", keep ? top.name : "Nowhere yet", badge(c.recommendation)),
        answer("How much is required", "", fig(m.need), el("p", { className: "muted" }, "of it ", fig(m.setup), " before opening. ", pilot && ["A first test is limited to ", fig(m.pilot), "."]), metricMark(m.need, claims, sources)),
        answer("What it could earn", "", fig(m.cash_5), el("p", { className: "muted" }, "after five years in the base case. IRR ", fig(m.irr), " a year."), metricMark(m.cash_5, claims, sources)),
        answer("What it could lose", "bad", aed(c.at_risk), el("p", { className: "muted" }, "at worst if fully funded. ", fig(m.loss_share), " of simulated futures lose money."), metricMark(m.loss_share, claims, sources))),
      el("section", {}, el("h2", {}, "How far to trust this"), el("div", { className: "card mist grid two" }, el("div", {}, share(`${data.claims.length} claims`, [[proved("fact"), "fact", "verified"], [proved("open"), "open", "partly verified"], [proved("out"), "out", "rejected or out of date"]]), share(`${total} forecast inputs`, [[backed, "fact", "with a source"], [total - backed, "assumption", "assumed"]])), el("ul", {}, el("li", {}, "Most forecast inputs are assumptions, not findings. A rejection is a question to answer, not a final no."), el("li", {}, `${open} claims that could change a decision wait for a person to confirm them. `, el("a", { href: "#evidence" }, "Check them")), el("li", {}, "The simulated losses show how fragile a plan is. They are not real odds."), el("li", {}, "The percentages come from Claude's ratings, weighted as you asked. They are not a chance of success."), el("li", {}, "Claude found the sources and judged what they mean. Code checked the quotes, numbers and dates. Nobody else has reviewed them.")))),
      funnel(list),
      el("section", {}, el("h2", {}, `${list.length} ideas worked out in full`), el("p", { className: "soft" }, "The seven gates come first, then the score. Evidence shows how much of the score rests on usable sources. Select a figure to see its formula and sources."), el("div", { className: "card", style: "margin-top:12px" }, ranking(list))),
      el("section", {}, el("h2", {}, "Return for the risk taken"), el("div", { className: "grid wide" }, el("div", { className: "card" }, chartOf(list)), el("div", { className: "card" }, el("h3", {}, "Why the next five are behind"), el("ul", { style: "margin-top:8px" }, list.slice(1, 6).map(i => el("li", {}, el("a", { href: `#idea/${i.id}/memo` }, i.name), ": ", rich(caseOf(i).recommendation === "PILOT" ? i.place.against : caseOf(i).reasons[0]))))))),
    ];
  },
  ideas() {
    const has = i => words(JSON.stringify([i.name, i.about, i.memo]).replace(/"\w+":/g, " ")).includes(words(filter.text).trimEnd()) && (!filter.customer || i.memo.customer_type === filter.customer) && (!filter.decision || caseOf(i).recommendation === filter.decision);
    const list = ranked().filter(has), by = { need: i => i.metrics.need.value, risk: i => i.metrics.loss_share.value, cash: i => -i.metrics.cash_5.value }[filter.sort]; if (by) list.sort((a, b) => by(a) - by(b));
    const results = el("div", { "aria-live": "polite" }, list.length ? list.map(explorer) : el("p", { className: "loading" }, "No idea matches these filters"));
    if (this?.inner) return results;
    const controls = el("div", { className: "card row", style: "margin:16px 0" }, el("label", {}, "Search", el("input", { type: "search", value: filter.text, oninput: e => { filter.text = e.target.value; redo(); } })),
      choose("customer", "Customers", [["", "All"], ["Businesses", "Businesses"], ["Consumers", "Consumers"]]), choose("decision", "Recommendation", [["", "All"], ...ORDER.map(r => [r, wordFor(r)])]), choose("sort", "Order by", [["decision", "Recommendation and score"], ["need", "Least money needed"], ["risk", "Fewest simulated losses"], ["cash", "Most cash after five years"]]));
    function choose(k, text, options) { return el("label", {}, text, el("select", { onchange: e => { filter[k] = e.target.value; redo(); } }, options.map(([v, t]) => el("option", { value: v, selected: v === filter[k] }, t)))); }
    let current = results; function redo() { const next = pages.ideas.call({ inner: true }); current.replaceWith(next); current = next; }
    return [el("h1", {}, "The ideas worked out in full"), controls, results];
  },
  compare() {
    picked ||= new Set(ranked().slice(0, 5).map(i => i.id));
    const list = ranked().filter(i => picked.has(i.id)), rows = ["tam", "setup", "need", "need_cautious", "cash_5", "roi", "irr", "payback", "break_even", "contribution_margin", "loss_12", "loss_share", "confidence"];
    const toggle = i => el("label", { className: "check" }, el("input", { type: "checkbox", checked: picked.has(i.id), onchange: e => { e.target.checked ? picked.add(i.id) : picked.delete(i.id); say(""); if (picked.size < 2) { picked.add(i.id); say("Choose at least two ideas to compare."); } if (picked.size > 6) { picked.delete(i.id); say("Compare at most six ideas at a time."); } planned = null; draw(); } }), brief(i.name));
    const line = (title, cell) => [title, ...list.map(cell)], best = list[0];
    return [el("h1", {}, "Compare ideas and divide capital"), el("div", { className: "row tight", style: "margin:12px 0" }, ranked().map(toggle)),
      el("div", { className: "card" }, table(["Measure", ...list.map(i => brief(i.name))], [line("Recommendation", i => badge(caseOf(i).recommendation)), ...rows.map(k => line(list[0].metrics[k].label, i => fig(i.metrics[k]))), line("Score", i => scoreOf(i.place, `${i.place.percent}%, rank ${i.place.rank}`)), line("Room to grow", i => i.memo.scalability.split(/[.,]/)[0])])),
      el("section", {}, el("h2", {}, "Return for the risk taken"), el("div", { className: "card" }, chartOf(list))),
      el("section", {}, el("h2", {}, "Why one over another"), el("div", { className: "card" }, el("h3", {}, best.name), el("p", {}, caseOf(best).recommendation === "REJECT" ? "None of the chosen ideas is worth funding as planned. This one loses money in the fewest simulated futures." : "It comes first because of the gates it passes, and then its score."), el("ul", { style: "margin-top:8px" }, list.slice(1).map(i => el("li", {}, el("strong", {}, `${brief(i.name)}: `), rich(caseOf(i).recommendation === "PILOT" ? i.place.against : caseOf(i).reasons.filter(r => !r.startsWith("More money")).join(" "))))), el("p", { className: "soft", style: "margin-top:12px" }, "What argues against it: ", rich(best.memo.breakers[0])))),
      el("section", {}, el("h2", {}, "Divide your capital"), allocation(list))];
  },
  discover() {
    const all = data.opportunities, results = el("div", { "aria-live": "polite" }), sorted = k => [...new Set(all.map(k))].sort();
    const redo = () => { const list = all.filter(o => words(JSON.stringify([o.name, o.sector, o.customer, o.need, o.struggle, o.earns, o.dubai, o.against])).includes(words(hunt.text).trimEnd()) && (!hunt.sector || o.sector === hunt.sector) && (!hunt.class || o.class === hunt.class) && (!hunt.country || o.abroad.country === hunt.country) && (!hunt.only || (hunt.only === "shortlist" ? o.shortlist : o.dossier)));
      results.replaceChildren(el("p", { className: "soft", style: "margin-bottom:12px" }, `Showing ${list.length} of ${all.length}. Select a name to see how its score is made and why it may fail.`), list.length ? el("div", { className: "card" }, table(["Idea", ["Rank", "n"], ["Score", "n"], "Class", "Sector", ["Evidence", "n"], ["Risk", "n"], "Dossier"], list.map(o => [ideaLink(o), String(o.rank), `${o.percent}%`, classPill(o), o.sector, `${whole(o.confidence)}%`, `${whole(o.risk)}%`, o.dossier ? el("a", { href: `#idea/${o.dossier}/memo` }, "Open") : "Not yet"]), { sort: list.map(o => [o.name, o.rank, o.percent, o.percent, o.sector, o.confidence, o.risk, o.dossier ? 0 : 1]) })) : el("p", { className: "loading" }, "No idea matches these filters")); };
    const choose = (k, text, options) => el("label", {}, text, el("select", { onchange: e => { hunt[k] = e.target.value; redo(); } }, options.map(o => Array.isArray(o) ? o : [o, o]).map(([v, t]) => el("option", { value: v, selected: v === hunt[k] }, t))));
    redo();
    return [el("h1", {}, `${all.length} ideas, ranked`), el("p", { className: "soft" }, "The percentage says how well an idea does on eight weighted questions. It is not a chance of success. No idea is ever deleted: it is ranked again when the evidence changes."),
      el("div", { className: "tiles five", style: "margin-top:16px" }, data.classes.map(c => el("button", { type: "button", className: "metric", onclick: () => { Object.assign(hunt, { class: hunt.class === c ? "" : c, only: "" }); draw(); }, "aria-pressed": String(hunt.class === c) }, el("span", { className: "name" }, c), el("span", { className: "value" }, all.filter(o => o.class === c).length)))),
      el("div", { className: "card row", style: "margin:16px 0" }, el("label", {}, "Search", el("input", { type: "search", value: hunt.text, oninput: e => { hunt.text = e.target.value; redo(); } })), choose("only", "Show", [["shortlist", "Shortlist of 20"], ["", `All ${all.length}`], ["dossier", "With a dossier"]]), choose("sector", "Sector", [["", "All"], ...sorted(o => o.sector)]), choose("class", "Class", [["", "All"], ...data.classes]), choose("country", "Model from", [["", "Anywhere"], ...sorted(o => o.abroad.country)])), results,
      el("section", {}, el("h2", {}, "How the percentage is made"), el("div", { className: "grid two" }, el("div", { className: "card" }, table(["Question", ["Weight", "n"]], data.criteria.map(c => [c.label, `${c.weight}%`]))), el("div", { className: "card" }, el("h3", {}, "The rules"), el("ul", { style: "margin-top:8px" }, ["Claude rates each question from 0 to 100.", "Without a usable claim a question gets 50 at most.", "For an idea with a dossier, profit and capital come from its forecast. If that forecast rejects the idea, it gets 54% at most.", "Evidence says how strong the sources are. Risk is the average of six risks.", "The shortlist takes the best 20 ideas whose demand rests on a claim."].map(t => el("li", {}, t))))))];
  },
  findings(part) {
    const f = data.findings, by = id => data.ideas.find(i => i.id === id), ideaOf = id => by(id)?.place || data.opportunities.find(o => o.id === id), dossiers = ranked(), link = i => el("a", { href: `#idea/${i.id}/memo` }, i.name), grid = (keys, heads) => el("div", { className: "card" }, table(["Idea", ...heads.map(h => [h, "n"])], dossiers.map(i => [link(i), ...keys.map(k => fig(i.metrics[k]))]), { sort: dossiers.map(i => [i.name, ...keys.map(k => i.metrics[k].value)]) }));
    const planPrice = p => { const i = by(p.idea), x = i?.metrics.contribution_margin.inputs, n = x?.find(n => n.name === "price") || x?.find(n => n.name === "take_rate"); return n && p.sells !== false && ["The plan ", n.name === "price" ? `charges ${exact(n.value)} a ${i.model === "subscription" ? "month" : "sale"}` : `keeps ${percent(n.value)} of each booking`, n.claim ? [", based on ", claimLink(n.claim), "."] : [". ", mark("assumption")]]; };
    const bodies = {
      prices: () => [el("p", { className: "soft" }, "Prices that sellers publish today, next to the price in this app's plan. Special offers and talks behind closed doors are not visible."), el("div", { className: "grid two", style: "margin-top:16px" }, f.prices.map(p => el("article", { className: "card" }, el("h3", {}, p.service), table(["Seller or source", "Price", "Claim"], p.rows.map(r => [r.who, rich(r.price), claimLink(r.claim)])), el("p", { style: "margin-top:12px" }, ideaLink(ideaOf(p.idea))), planPrice(p) && el("p", {}, planPrice(p)), el("p", {}, rich(p.lesson), " ", mark("view")))))],
      problems: () => [el("p", { className: "soft" }, "What people and companies struggle with, strongest evidence first. The ideas shown are the best ranked ones whose demand rests on the same claims."), el("div", { className: "card", style: "margin-top:16px" }, table(["Problem", ["Who has it", "text"], ["What the evidence says", "text"], ["How strong it is", "text"], ["Ideas that answer it", "text"]], f.problems.map(p => [p.problem, p.who, p.claims.map(c => el("p", {}, claims[c].text, " ", claimLink(c))), p.strength, (l => l.length ? l.map(o => el("p", {}, ideaLink(o))) : "None yet")(data.opportunities.filter(o => o.scores[0].claims.some(c => p.claims.includes(c))).slice(0, 3))])))],
      market: () => [el("p", { className: "soft" }, "A total market counts everybody who could buy. It is a ceiling, not a forecast. Select a figure to see how it was worked out."), el("div", { style: "margin-top:16px" }, grid(["tam", "sam", "som", "growth"], ["Total market", "Could be served", "This plan", "Growth a year"])), el("h2", {}, "Dubai in numbers"), el("div", { className: "card" }, table(["Claim", ["What it says", "text"], "Rests on"], f.market.map(c => [claimLink(c), claims[c].text, mark(claimKind(claims[c], sources))])))],
      costs: () => [el("p", { className: "soft" }, "What it takes to start and to run each idea in the base case. Each dossier has an Excel model with every month."), el("div", { style: "margin-top:16px" }, grid(["setup", "opex", "contribution_margin", "break_even", "full_volume", "need", "need_cautious"], ["Before opening", "Fixed costs a month", "Left from each sale", "Break-even", "When running", "Money needed", "Cautious case"])), el("h2", {}, "What every plan pays"), el("div", { className: "card" }, table(["Cost", "Price", "Claim", "Rests on"], f.shared_costs.map(c => [c.what, rich(c.price), claimLink(c.claim), mark(claimKind(claims[c.claim], sources))])))],
      gaps: () => [el("h2", { style: "margin-top:0" }, "Where sources disagree"), el("div", { className: "card" }, table(["Topic", ["What they say", "text"], ["What is used here", "text"]], f.conflicts.map(c => [c.topic, c.says.map(x => el("p", {}, x.text, " ", x.claim ? claimLink(x.claim) : mark("unseen"))), rich(c.used)]))),
        el("h2", {}, `Assumed in all ${data.ideas.length} dossiers`), el("div", { className: "card" }, el("ul", {}, f.assumptions.map(a => el("li", {}, a.text)), el("li", {}, "That people will buy. No customer was asked and no order was taken")), el("p", { style: "margin-top:12px" }, mark("assumption"))),
        el("h2", {}, "What was read in each sector"), el("div", { className: "card" }, table(["Sector", ["Ideas", "n"], ["With evidence of demand", "n"], ["What was read", "text"], ["What is missing", "text"]], f.coverage.map(c => { const own = data.opportunities.filter(o => o.sector === c.sector); return [c.sector, String(own.length), String(own.filter(o => o.scores[0].trust).length), c.read, c.missing]; })), el("p", { className: "muted", style: "margin-top:12px" }, `The business models from abroad are weaker still: ${data.opportunities.filter(o => o.abroad.basis === "general knowledge").length} of ${data.opportunities.length} come from Claude's general knowledge, ${data.opportunities.filter(o => o.abroad.basis.startsWith("search")).length} from search results and ${data.opportunities.filter(o => o.abroad.basis.startsWith("C-")).length} from a claim. None from Qatar fitted.`)),
        el("h2", {}, "Sources that could not be used"), el("div", { className: "card" }, table(["Source", ["Why not", "text"], ["Used instead", "text"]], f.unavailable.map(u => [u.what, u.why, u.instead])))],
      tests: () => [el("p", { className: "soft" }, "One small test for each of the ten best ideas. A test costs little and answers the question that matters most: will somebody pay?"), el("div", { className: "card", style: "margin-top:16px" }, table(["Idea", ["Rank", "n"], ["What to do", "text"], ["It passes if", "text"], ["Spend at most", "n"]], data.opportunities.filter(o => o.dossier).slice(0, 10).map(o => { const i = by(o.dossier); return [link(i), String(o.rank), rich(i.memo.test.do), rich(i.memo.test.pass), fig(i.metrics.pilot)]; })), el("p", { className: "muted", style: "margin-top:12px" }, "The limit is the cost of setting up and running for three months in the cautious case. Most of these tests can be done for far less, before any licence is bought. Check first whether a test needs a permit."))],
    };
    return [el("h1", {}, "What the research found"), tabs("Findings", TABS, part, "findings/"), bodies[part]()];
  },
  evidence() {
    const kind = c => claimKind(c, sources), list = data.claims.filter(c => !evidenceFor || c.scenarios.includes(evidenceFor)), n = k => list.filter(k).length, visible = list.filter(c => !evidenceKind || (evidenceKind === "waiting" ? waiting(c) : kind(c) === evidenceKind));
    return [el("h1", {}, "Check the evidence"), library("evidence"), el("p", { className: "soft" }, `${n(c => c.status === "VERIFIED")} of ${list.length} claims are verified. ${n(waiting)} wait for you. Select a claim to see its quote and source, then record what you found.`),
      el("div", { className: "row", style: "margin:16px 0" }, el("label", { style: "max-width:420px" }, "Show claims for", el("select", { onchange: e => { evidenceFor = e.target.value; draw(); } }, el("option", { value: "" }, "Everything"), data.ideas.map(i => el("option", { value: i.id, selected: i.id === evidenceFor }, i.name)))), el("label", { style: "max-width:240px" }, "Status", el("select", { onchange: e => { evidenceKind = e.target.value; draw(); } }, [["", "All"], ["waiting", "Waiting for you"], ["fact", "Verified"], ["open", "Partly verified"], ["estimate", "Estimated"], ["opinion", "Opinion or survey"], ["out", "Rejected or out of date"]].map(([v, t]) => el("option", { value: v, selected: v === evidenceKind }, t))))),
      visible.length ? el("div", { className: "card" }, table(["Claim", ["Statement", "text"], "Status", "Source", "Read on"], visible.map(c => [claimLink(c.id), c.text, pill(kind(c), c.status === "OUTDATED" && "Out of date"), publisher(c), el("span", { className: "nowrap" }, c.evidence[0].fetched_on)]), { sort: visible.map(c => [c.id, c.text, kind(c), publisher(c), c.evidence[0].fetched_on]) })) : el("p", { className: "loading" }, "No claim matches these filters"),
      el("section", {}, el("h2", {}, "What the labels mean"), el("div", { className: "card" }, table(["Label", ["Meaning", "text"]], [["fact", "An original source says it, or two independent ones do. Rules and fees also need a person to confirm them."], ["open", "An original source says it, but nobody has confirmed it yet, or a part is missing."], ["estimate", "A newspaper or research firm says it. The original was not opened."], ["opinion", "What people said when asked, or one person's story."], ["unseen", "Seen in a search result only. Used to show that sources disagree, never in a calculation."], ["view", "Claude's own judgement, such as a rating, a need or a risk."], ["assumption", "A number chosen for the forecast, without a source."]].map(([k, t]) => [mark(k), t])))),
      el("section", {}, el("h2", {}, "Move your checks"), el("div", { className: "card" }, el("p", {}, "Your checks are kept in this browser only. Save a copy to use them in another one."), el("div", { className: "row", style: "margin-top:12px" }, button("Save a copy", () => save(new Blob([JSON.stringify(saved, null, 1)], { type: "application/json" }), "my-checks.json"), true),
        el("label", {}, "Load a copy", el("input", { type: "file", accept: "application/json", onchange: e => busy(async () => { let d; try { d = JSON.parse(await e.target.files[0].text()); } catch { d = null; } if (typeof d?.reviews !== "object" || !d.reviews) throw new Error("This file holds no checks."); Object.assign(saved, { reviews: d.reviews, name: d.name, capital: d.capital }); store(); await refresh(); await draw(); say("Your checks were loaded."); }) })))))];
  },
  sources() {
    const group = (title, status) => { const l = data.sources.filter(s => s.status === status); return el("section", {}, el("h2", {}, `${title} (${l.length})`), el("div", { className: "grid two" }, l.map(s => el("div", { className: "card" }, el("h3", {}, s.organisation), s.url && el("p", {}, outside(s.url, s.url)), el("p", { className: "soft" }, s.note))))); };
    return [el("h1", {}, "Where the evidence comes from"), library("sources"), el("p", { className: "soft" }, "Only short quotes and links are kept, never copies of pages. You have not approved these sources yet."), group("Used, or proposed for use", "APPROVE"), group("Not used until their terms are read", "HOLD"), group("Not allowed for this use", "DENY")];
  },
};
const tabs = (label, entries, now, base = "") => el("nav", { className: "sub", "aria-label": label }, Object.entries(entries).map(([k, t]) => el("a", { href: `#${base}${k}`, "aria-current": k === now ? "page" : null }, t)));
const library = now => tabs("Evidence", { evidence: "Claims", sources: "Sources" }, now);
const rateNote = () => `Rupees use the rate you set, 1 AED = ₹${currency.rate}. Claims, quotes and worked formulas stay in the currency of their source.`;
const classPill = o => el("span", { className: `pill ${o.percent >= 55 ? "go" : ""}` }, o.class.split(" – ")[0]);
const ideaLink = o => el("button", { type: "button", className: "link", onclick: () => openIdea(o) }, o.name);
const scoreOf = (o, text) => el("button", { type: "button", className: "figure", onclick: () => openIdea(o), title: "Show how the score is made" }, text || `Score ${o.percent}%, rank ${o.rank}`);
function openIdea(o) {
  const why = s => s.calculated ? "The forecast" : s.capped ? "No evidence, so 50 at most" : s.claims.length ? s.claims.flatMap(c => [claimLink(c), " "]) : "Claude's rating only", label = id => data.criteria.find(c => c.id === id), a = o.abroad;
  drawer(o.name, el("p", { className: "exact" }, `${o.percent}%`), el("p", {}, classPill(o), ` Rank ${o.rank} of ${data.opportunities.length}. With other weights it would be ${o.rank_best === o.rank_worst ? "the same" : `between ${o.rank_best} and ${o.rank_worst}`}.`), o.dossier && el("p", {}, el("a", { href: `#idea/${o.dossier}/memo` }, "Open the full dossier")),
    el("h4", {}, "The idea"), facts([["Customer", rich(o.customer)], ["What they need", rich(o.need)], ["What goes wrong today", rich(o.struggle)], ["How it earns", rich(o.earns)], [`Model from abroad: ${a.country}`, [rich(a.model), " ", el("span", { className: "muted" }, a.basis.startsWith("C-") ? "" : `Basis: ${a.basis}.`)]], ["For Dubai", rich(o.dubai)], ["Why it may fail", rich(o.against)], ["When to look again", rich(o.reopen)]]), el("p", { style: "margin-top:12px" }, mark("view")),
    el("h4", {}, "How the score is made"), table(["Question", ["Weight", "n"], ["Points", "n"], "Rests on"], o.scores.map(s => [label(s.id).label, `${label(s.id).weight}%`, whole(s.points), el("span", {}, why(s))])),
    el("p", { className: "muted" }, `Evidence is ${whole(o.confidence)}% strong. ${o.rejected ? "Its own forecast rejects it, so it cannot pass 54%." : ""}`),
    el("h4", {}, `Risks, ${whole(o.risk)}% together`), table(["Risk", "Level"], Object.entries(o.risks).map(([k, v]) => [RISKS[k], level(v)])));
}
function funnel(list) {
  const go = list.filter(i => caseOf(i).recommendation === "PROCEED").length, step = (n, text, href) => el("a", { href }, el("strong", {}, n), text);
  return el("section", {}, el("h2", {}, "How the list was made"), el("nav", { className: "funnel", "aria-label": "From ideas to a decision" }, step(data.opportunities.length, "ideas found and ranked", "#discover"), step(data.opportunities.filter(o => o.shortlist).length, "on the shortlist", "#discover"), step(list.length, "worked out in full", "#ideas"), step(list.filter(i => caseOf(i).recommendation === "PILOT").length, "worth a small test", "#findings/tests"), step(go, "ready for full investment", "#compare")));
}
const chartOf = list => matrix(list.map(i => ({ id: i.id, name: i.name, short: brief(i.name), x: i.metrics.loss_share.value, y: i.metrics.roi.value, word: wordFor(caseOf(i).recommendation), color: COLOURS[caseOf(i).recommendation] })), id => location.hash = `idea/${id}/memo`);
const publisher = c => sources[c.evidence[0].source_id]?.organisation;
const answer = (title, style, value, ...more) => el("div", { className: "card" }, el("h3", {}, title), el("p", { className: `kpi ${style}` }, value), more);
// How much of a whole is backed. The words carry the meaning, the bar only repeats them.
const share = (title, parts) => el("div", { className: "share" }, el("h3", {}, title), el("div", { className: "bar", "aria-hidden": "true" }, parts.filter(([n]) => n).map(([n, kind]) => el("span", { className: kind, style: `flex:${n} 1 0` }))), el("p", { className: "legend" }, parts.map(([n, kind, text]) => mark(kind, `${n} ${text}`))));
function ranking(list) {
  const keys = ["need", "cash_5", "irr", "payback", "loss_share"];
  return table(["Idea", "Recommendation", ["Evidence", "n"], ["Score", "n"], ["Money needed", "n"], ["Five-year cash", "n"], ["IRR", "n"], ["Money back", "n"], ["Simulated losses", "n"]],
    list.map(i => [el("a", { href: `#idea/${i.id}/memo` }, i.name), badge(caseOf(i).recommendation), `${whole(i.place.confidence)}%`, scoreOf(i.place, `${i.place.percent}%`), ...keys.map(k => fig(i.metrics[k]))]), { sort: list.map(i => [i.name, ORDER.indexOf(caseOf(i).recommendation), i.place.confidence, i.place.percent, ...keys.map(k => i.metrics[k].value)]) });
}
const lasts = m => m === null ? "all five years" : m === 0 ? "does not cover opening" : `runs out in month ${m}`;
const runway = c => `With ${exact(c.capital)}, cash ${["base", "conservative"].map(s => `${c.runway[s] === null ? "lasts " : ""}${lasts(c.runway[s])} in the ${NAMES[s].toLowerCase()} case`).join(" and ")}.`;
function explorer(i) {
  const m = i.memo, c = caseOf(i);
  return el("article", { className: "card idea" }, el("div", { className: "idea-head" }, el("h3", {}, el("a", { href: `#idea/${i.id}/memo` }, i.name)), badge(c.recommendation)), el("p", {}, rich(m.gap)), el("p", {}, mark("view"), " ", scoreOf(i.place)), tiles(i, ["tam", "growth", "need", "opex", "cash_5", "loss_share"]),
    facts([["Customer problem", rich(m.problem)], ["Who would buy", rich(m.segment)]]),
    el("details", {}, el("summary", {}, "Market share, margins and returns"), tiles(i, ["sam", "som", "setup", "revenue_3", "ebitda_3", "profit_month", "payback", "break_even", "gross_margin", "contribution_margin", "roi", "irr"], "more"), el("p", {}, runway(c))), el("details", {}, el("summary", {}, "Competitors, pricing, barriers and exit"), facts([["Competitors", el("ul", {}, m.competitors.map(x => el("li", {}, `${x.name}. `, rich(x.note))))], ["How it earns", rich(m.revenue_model)], ["Demand", rich(m.demand)], ["Room to grow", rich(m.scalability)], ["Protection from rivals", rich(m.defensibility)], ["Rules and licences", rich(m.regulation)], ["Way out", rich(m.exit)], ["Main risk", rich(m.breakers[0])]])), el("a", { href: `#idea/${i.id}/memo` }, "Open the full analysis"));
}
function allocation(list) {
  const cash = capital(); plan ||= { [ranked()[0].id]: Math.min(cash, Math.ceil(ranked()[0].metrics.pilot.value / 1000) * 1000) };
  const used = () => list.reduce((n, i) => n + (plan[i.id] || 0), 0), left = el("p", { "aria-live": "polite" });
  const tell = () => { const rest = cash - used(); left.textContent = rest < -1 ? `This is ${exact(-rest)} more than your capital.` : `${exact(Math.max(0, rest))} stays in cash.`; left.className = rest < -1 ? "bad" : "soft"; };
  const run = () => busy(async () => { const amounts = Object.fromEntries(list.filter(i => plan[i.id] > 0).map(i => [i.id, plan[i.id]])); if (!Object.keys(amounts).length) throw new Error("Enter an amount for at least one idea."); if (used() > cash + 1) throw new Error("The amounts add up to more than your capital."); planned = await call("/api/allocate", { ...mine(), amounts }); await draw(); });
  const preset = (text, make) => button(text, () => { plan = make(); run(); }, true), first = list[0], each = Math.floor(cash / list.length / 1000) * 1000; tell();
  const total = planned && ["conservative", "base", "optimistic"].map(s => Object.values(planned).reduce((n, r) => n + r.ends[s].end, 0) + cash - Object.values(planned).reduce((n, r) => n + r.amount, 0));
  return el("div", { className: "card" }, el("p", {}, `You are dividing ${exact(cash)}${saved.capital ? "" : ", an example amount"}. Money that runs out before an idea pays for itself is counted as fully lost.`),
    el("div", { className: "row tight", style: "margin:12px 0" }, preset("One capped test", () => ({ [first.id]: Math.min(cash, Math.ceil(first.metrics.pilot.value / 1000) * 1000) })), preset("Everything in the first idea", () => ({ [first.id]: cash })), preset("Equal parts", () => Object.fromEntries(list.map(i => [i.id, each])))),
    el("form", { className: "row", onsubmit: e => { e.preventDefault(); run(); } }, list.map(i => el("label", {}, brief(i.name), el("input", { type: "number", min: 0, step: "any", inputMode: "numeric", value: plan[i.id] ? Math.round(shown(plan[i.id])) : "", placeholder: "0", "aria-label": `${brief(i.name)}, ${unit()}`, oninput: e => { plan[i.id] = entered(+e.target.value); tell(); } }))), el("button", {}, "Work out the result")), left,
    planned && el("div", { style: "margin-top:16px" }, table(["Idea", ["Amount", "n"], ["Cautious, after five years", "n"], ["Base", "n"], ["Optimistic", "n"], ["Futures that lose money", "n"]],
      [...Object.entries(planned).map(([id, r]) => [brief(data.ideas.find(i => i.id === id).name), aed(r.amount), ...["conservative", "base", "optimistic"].map(s => r.ends[s].runs_out === null ? aed(r.ends[s].end) : r.ends[s].runs_out ? `Lost in month ${r.ends[s].runs_out}` : "Lost before opening"), percent(r.lost_share)]), ["Total, with cash kept", aed(cash), ...total.map(aed), ""]], { sums: [Object.keys(planned).length] }),
      el("p", { className: "muted", style: "margin-top:8px" }, "A capped test usually shows as lost, because it buys an answer and not a business. Compare its size with what a full launch would lose.")));
}

// --- One idea ---
function ideaPage(id, part) {
  const d = detail, c = caseOf(d), n = Object.keys(changes[id] || {}).length;
  return [el("div", { className: "idea-head" }, el("h1", {}, d.name), badge(c.recommendation)), el("p", { className: "soft" }, `With ${exact(c.capital)}${c.supplied ? "" : ", an example amount"}. `, rich(c.reasons[0])),
    el("p", { className: "legend", style: "margin:8px 0 0" }, mark("fact", `${d.evidence_inputs} of ${d.inputs} forecast inputs have a source`), mark("assumption", `${d.inputs - d.evidence_inputs} assumed`), mark("calc", `Evidence behind the score: ${whole(data.ideas.find(i => i.id === id).place.confidence)}%`)),
    el("div", { className: "row tight no-print", style: "margin-top:12px" }, button("Save memo as PDF", () => { if (part !== "memo") location.hash = `idea/${id}/memo`; setTimeout(print, 300); }, true), button("Download Excel model", () => busy(async () => save(await call("/api/model.xlsx", { ...mine(), scenario: id, changes: changes[id] || {} }, true), `${id}.xlsx`)), true)),
    n > 0 && el("p", { className: "notice", style: "margin-top:16px" }, `You changed ${n} ${n === 1 ? "number" : "numbers"}. Everything on this idea's pages uses your version. `, el("button", { type: "button", className: "link", onclick: () => change(id, null) }, "Reset to base case")),
    tabs("Parts of the analysis", PARTS, part, `idea/${id}/`), parts[part](d, c, id)];
}
const change = (id, next) => busy(async () => { const before = changes[id]; changes[id] = next || {}; try { await loadIdea(id); } catch (e) { changes[id] = before; throw e; } finally { const at = scrollY; await draw(); scrollTo(0, at); } });
const scenarioTable = d => table(["Case", ["Money needed", "n"], ["Cash after five years", "n"], ["Return", "n"], ["Money returned", "n"]], ["conservative", "base", "optimistic"].map(s => [NAMES[s], aed(d.scenarios[s].need), aed(d.scenarios[s].cash_5), percent(d.scenarios[s].roi), d.scenarios[s].payback ? `Month ${d.scenarios[s].payback}` : "Not in 5 years"]));
const parts = {
  memo(d, c) {
    const m = d.memo, x = d.metrics, used = new Set(JSON.stringify(m).match(/C-\d{2,}/g)); d.base_inputs.forEach(i => i.claim && used.add(i.claim)); ["tam", "sam", "growth"].forEach(k => (x[k].claims || []).forEach(q => used.add(q)));
    const list = items => el("ul", {}, items.map(t => el("li", {}, rich(t)))), view = el("p", { style: "margin-top:8px" }, mark("view"));
    const sections = [["Investment thesis in ten questions", el("ol", { className: "ten" }, tenQuestions(d, used).map(([q, ...a]) => el("li", {}, el("h3", {}, q), a))), view], ["Market opportunity", el("p", {}, "Total market ", fig(x.tam), ", reachable by this plan ", fig(x.som), ", growing ", fig(x.growth), " a year. ", rich(x.tam.note))], ["Customer demand", el("p", {}, rich(m.demand))], ["Competitive advantage", el("p", {}, rich(m.advantage)), el("p", {}, `Competition is ${m.intensity.level.toLowerCase()}: `, rich(m.intensity.why))], ["Business model", el("p", {}, rich(m.revenue_model))],
      ["Financial projections", el("p", {}, "Revenue of ", fig(x.revenue_3), " and a result of ", fig(x.ebitda_3), " before tax in year 3. Break-even needs ", fig(x.break_even), ". The five-year return is ", fig(x.roi), " and the IRR ", fig(x.irr), "."), scenarioTable(d), el("p", { className: "muted" }, "Monthly cash flows and their timing are under Financials and in the Excel model.")],
      ["Capital required", el("p", {}, "In total ", fig(x.need), " in the base case: ", fig(x.setup), " before opening and ", fig(x.losses), " for start-up losses and stock."), el("p", {}, runway(c))], ["Risks", table(["Risk", "Likelihood", "Severity", ["What could happen", "text"]], d.risks.filter(r => r.critical).map(r => [cap(r.category), level(r.likelihood), level(r.severity), rich(r.description)]))],
      ["Downside", el("p", {}, "Stopping after a year in the cautious case loses ", fig(x.loss_12), ". One in ten simulated futures ends below ", fig(x.bad_case), ", and ", fig(x.loss_share), " lose money.")],
      ["Assumptions and open questions", el("p", {}, `${d.inputs - d.evidence_inputs} of ${d.inputs} inputs are assumptions. The ones that move the result most are ${d.sensitivity.slice(0, 3).map(s => s.label).join(", ")}.`), list(m.questions)], ["Next steps", list(m.next_steps), el("p", {}, el("strong", {}, "First test. "), rich(m.test.do), " It passes if this happens: ", rich(m.test.pass)), c.recommendation === "PILOT" && el("p", {}, "Spend no more than ", fig(x.pilot), " before deciding again.")],
      ["Recommendation", el("p", { style: "font-size:18px" }, badge(c.recommendation)), el("ul", {}, c.reasons.map(r => el("li", {}, rich(r)))), el("p", { className: "muted" }, "Set by fixed rules: Proceed needs all seven gates. Pilot means a capped test only. Hold means too little capital. Reject means more money would not help.")]];
    return el("div", { className: "memo card" }, currency.rupees && el("p", { className: "print-only", style: "margin-bottom:16px" }, rateNote()), sections.map(([t, ...body], i) => el("section", {}, el("h2", {}, el("span", {}, i + 1), t), body)), el("section", { className: "print-only" }, el("h2", {}, "Sources"), [...used].sort().map(q => claims[q]).filter(Boolean).map(q => el("p", {}, `${q.id}, ${q.status.toLowerCase().replace("_", " ")}: ${q.text} `, q.evidence.map(e => `“${e.excerpt}” ${sources[e.source_id].organisation}, published ${e.published_on || "date not stated"}, read ${e.fetched_on}${e.page ? `, page ${e.page}` : ""}. ${e.url} `)))));
  },
  market(d, c, id) {
    const m = d.memo;
    return [tiles(d, ["tam", "sam", "som", "growth"]), el("p", { className: "muted", style: "margin-top:8px" }, "Select any figure to see its formula and sources."), el("h2", {}, "Customers and demand"), el("div", { className: "card" }, facts([["Customer problem", rich(m.problem)], ["Who would buy", rich(m.segment)], ["Gap in the market", rich(m.gap)], ["Demand", rich(m.demand)]]), view()), el("h2", {}, "Competitors"), el("div", { className: "card" }, el("p", {}, el("strong", {}, `Competition: ${m.intensity.level.toLowerCase()}. `), rich(m.intensity.why)), table(["Name", ["What is known", "text"]], m.competitors.map(x => [x.name, rich(x.note)])), el("p", { className: "muted", style: "margin-top:8px" }, "Market shares are not shown, because no reliable figure was found.")),
      el("h2", {}, "Business"), el("div", { className: "card" }, facts([["How it earns", rich(m.revenue_model)], ["Advantage", rich(m.advantage)], ["Room to grow", rich(m.scalability)], ["Protection from rivals", rich(m.defensibility)], ["Rules and licences", rich(m.regulation)], ["Way out", rich(m.exit)]]), view()),
      el("h2", {}, "Claims behind this idea"), el("div", { className: "card" }, table(["Claim", ["Statement", "text"], "Rests on"], data.claims.filter(q => q.scenarios.includes(id)).map(q => [claimLink(q.id), q.text, mark(claimKind(q, sources))])))];
  },
  financials(d, c, id) {
    const now = changes[id] || {}, drivers = d.base_inputs.filter(i => i.low !== undefined), rest = d.base_inputs.filter(i => i.low === undefined);
    const isCash = i => i.unit.startsWith("AED"), unitOf = i => i.unit.replace("AED", unit());
    const box = i => { const path = `base.${i.name}`, field = el("input", { type: "number", step: "any", value: i.unit === "share" ? +(i.value * 100).toFixed(4) : isCash(i) ? +shown(i.value).toFixed(2) : i.value, "aria-label": `${i.label}, ${i.unit === "share" ? "percent" : unitOf(i)}`, onchange: e => e.target.value !== "" && change(id, { ...now, [path]: i.unit === "share" ? +(e.target.value / 100).toFixed(6) : isCash(i) ? entered(+e.target.value) : +e.target.value }) }); return field; };
    const slider = i => { const wide = (i.high - i.low) / 2, min = Math.max(i.unit === "months" ? 1 : i.low / 4, i.low - wide), max = i.unit === "share" ? Math.min(1, i.high + wide) : i.high + wide, step = i.unit === "months" ? 1 : i.unit === "share" ? .001 : 10 ** Math.floor(Math.log10((max - min) / 100 || 1)), out = el("output", {}, input(i));
      return el("label", {}, el("span", { style: "display:flex;justify-content:space-between;gap:12px" }, cap(i.label), el("strong", { style: "color:var(--ink);white-space:nowrap" }, out)), el("input", { type: "range", min, max, step, value: i.value, "aria-valuetext": input(i), oninput: e => out.textContent = input({ ...i, value: +e.target.value }), onchange: e => change(id, { ...now, [`base.${i.name}`]: +(+e.target.value).toFixed(6) }) }), inputMark(i, claims, sources)); };
    const toggles = ["base", "conservative", "optimistic"].map(s => el("label", { className: "check" }, el("input", { type: "checkbox", checked: curves.has(s), onchange: e => { e.target.checked ? curves.add(s) : curves.delete(s); if (!curves.size) curves.add(s); const at = scrollY; draw().then(() => scrollTo(0, at)); } }), key({ base: "base", conservative: "cautious", optimistic: "optimistic" }[s], NAMES[s])));
    const y = d.yearly[yearsOf], sum = (k, n) => y.slice(0, n).reduce((a, r) => a + r[k], 0), rows = [["Revenue", "revenue"], ["Gross profit", "gross"], ["Contribution after winning customers", "contribution"], ["EBITDA", "ebitda"], ["Operating cash flow, after tax", "operating_cash"], ["Capital expenditure", "capex"], ["Free cash flow", "free_cash"]];
    return [d.warnings.map(w => el("p", { className: "notice", style: "margin-bottom:12px" }, w)), el("div", { className: "grid wide" }, el("div", { className: "card" }, cashCurve(d.series, curves, c.capital, toggles)), el("div", { className: "card mist no-print" }, el("h3", {}, "Change the base case"), el("p", { className: "muted", style: "margin-bottom:12px" }, "Move a slider to run the whole forecast again."), el("div", { className: "grid" }, drivers.map(slider)))),
      el("h2", {}, "Capital and returns"), tiles(d, ["setup", "capex", "losses", "need", "opex", "cash_5", "payback", "irr", "roi", "profit_month", "need_cautious", "loss_12"]), el("p", { className: "soft", style: "margin-top:12px" }, runway(c)),
      el("h2", {}, "Earnings per sale and per customer"), tiles(d, ["gross_margin", "contribution_margin", "cac", "ltv", "ltv_cac", "break_even", "full_volume"]),
      el("h2", {}, "Five-year forecast"), el("div", { className: "card" }, el("label", { style: "max-width:240px;margin-bottom:12px" }, "Case", el("select", { onchange: e => { yearsOf = e.target.value; const at = scrollY; draw().then(() => scrollTo(0, at)); } }, ["conservative", "base", "optimistic"].map(s => el("option", { value: s, selected: s === yearsOf }, NAMES[s])))), table([unit() === "AED" ? "AED" : "Rupees", ...[1, 2, 3, 4, 5].map(n => [`Year ${n}`, "n"]), ["Three years", "n"], ["Five years", "n"]], [...rows.map(([t, k]) => [t, ...y.map(r => plain(r[k])), plain(sum(k, 3)), plain(sum(k, 5))]), ["Running cash total", ...y.map(r => plain(r.cumulative)), plain(y[2].cumulative), plain(y[4].cumulative)]], { scroll: true, sums: [3, 6, 7] }), el("p", { className: "muted", style: "margin-top:8px" }, `Trading years from ${d.start}. Set-up costs fall in year 1. VAT and corporate tax payments are inside operating cash flow.`)),
      el("h2", {}, "What could change the result"), el("div", { className: "grid two" }, el("div", { className: "card" }, tornado(d.sensitivity, d.metrics.cash_5.value, (r, v) => input({ ...d.base_inputs.find(i => i.name === r.name), value: v }))), el("div", { className: "card" }, spread(d.histogram, 500), el("p", { style: "margin-top:12px" }, fig(d.metrics.loss_share), " lose money. The middle result is ", fig(d.metrics.median), "."))),
      el("h2", {}, "All inputs"), el("details", { className: "card" }, el("summary", {}, `${d.base_inputs.length} inputs with their basis. Change any of them`), table(["Input", ["Base value", "n"], "Unit", "Rests on", ["Note", "text"]], [...drivers, ...rest].map(i => [cap(i.label), box(i), i.unit === "share" ? "%" : unitOf(i), el("span", {}, inputMark(i, claims, sources), i.claim && [" ", claimLink(i.claim)]), i.note ? rich(i.note) : ""])), el("p", { className: "muted", style: "margin-top:12px" }, `UAE rules not yet read in full in an official text: ${d.unconfirmed_rules.join(", ")}.`))];
  },
  risks(d, c) {
    return [el("div", { className: "card" }, el("h3", {}, "What would end the case"), el("ul", { style: "margin-top:8px" }, d.memo.breakers.map(b => el("li", {}, rich(b)))), view()),
      el("h2", {}, "Seven gates"), el("div", { className: "card" }, table(["Gate", "Result", ["Reason", "text"]], c.gates.map(g => [g.name.split(":")[0], el("span", { className: `pill ${{ PASS: "good", FAIL: "bad" }[g.outcome] || "wait"}` }, { PASS: "Pass", FAIL: "Fail" }[g.outcome] || "Open"), rich(cap(g.reason))]))),
      el("h2", {}, "Risks"), el("p", { className: "soft", style: "margin-bottom:12px" }, "Severity comes from a stress test: how much a month it costs against fixed costs. Likelihood is Claude's judgement, not a probability."),
      el("div", { className: "grid two" }, d.risks.map(r => el("article", { className: "card" }, el("div", { className: "idea-head" }, el("h3", {}, cap(r.category)), r.critical && el("span", { className: "pill bad" }, "Could end the case")), el("p", {}, rich(r.description)), el("div", { className: "row tight", style: "margin:12px 0 8px" }, "Likelihood", level(r.likelihood), "Severity", level(r.severity)), r.impact !== null && el("p", { style: "margin-bottom:12px" }, `Effect: ${exact(r.impact)} a month (${inWords(r.test.charAt(0).toLowerCase() + r.test.slice(1))})`), facts([["What to do", rich(r.mitigation)], ["What remains", rich(r.residual)], ["Warning sign", rich(r.warning_sign)]])))),
      el("h2", {}, "Stress tests"), el("div", { className: "card" }, table(["One change to the base case", ["Monthly profit when full", "n"], ["Cash after five years", "n"]], d.stress.map(s => [inWords(s.label), exact(s.monthly), exact(s.cash_5)]))), el("p", { className: "soft", style: "margin-top:12px" }, `Risk from single changes: ${c.risk.toLowerCase()}, because ${c.risk_why.replace(/S-\d/g, s => d.stress.find(t => t.id === s)?.label.toLowerCase() || s).replace("BASE", "the base case")}. The cautious case changes several inputs at once and is harder. ${runway(c)}`)];
  },
};
const view = () => el("p", { style: "margin-top:12px" }, mark("view"));
// What an investor asks first. Each answer is short, and the rest of the memo holds the detail.
function tenQuestions(d, used) {
  const m = d.memo, x = d.metrics, seen = [...used].map(q => claims[q]).filter(Boolean), first = seen.filter(q => ["fact", "open"].includes(claimKind(q, sources))).length;
  return [["Why this market?", el("p", {}, rich(m.thesis))], ["Why Dubai?", el("p", {}, rich(m.why_dubai))], ["Why now?", el("p", {}, rich(m.why_now))], ["Why would customers pay?", el("p", {}, rich(m.why_pay))],
    ["Which competitors exist?", el("p", {}, `${m.competitors.map(c => c.name).join(", ")}. `, el("a", { href: `#idea/${d.id}/market` }, "What is known about them"))], ["What is the real gap?", el("p", {}, rich(m.gap))],
    ["How much capital does it need?", el("p", {}, fig(x.need), " in the base case and ", fig(x.need_cautious), " in the cautious case. A first test costs up to ", fig(x.pilot), ".")],
    ["What revenue and profit are realistic?", el("p", {}, "Year 3 brings revenue of ", fig(x.revenue_3), " and a result of ", fig(x.ebitda_3), " in the base case. After five years the cash is ", el("span", { className: "nowrap" }, aed(d.scenarios.conservative.cash_5)), " in the cautious case, ", el("span", { className: "nowrap" }, aed(d.scenarios.base.cash_5)), " in the base case and ", el("span", { className: "nowrap" }, aed(d.scenarios.optimistic.cash_5)), " in the optimistic one.")],
    ["What can go wrong?", el("ul", {}, m.breakers.map(b => el("li", {}, rich(b))))],
    ["What evidence supports this?", el("p", {}, `${seen.length} claims, ${first} of them from original sources. ${seen.filter(waiting).length} wait for a person to confirm them. ${d.evidence_inputs} of ${d.inputs} forecast inputs have a source, the others are assumptions.`)]];
}
function save(blob, name) { const a = el("a", { href: URL.createObjectURL(blob), download: name }); a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); }

// --- Navigation ---
function where() { const [page, id, part] = location.hash.slice(1).split("/"); return page === "idea" && data?.ideas.some(i => i.id === id) ? { page: "idea", id, part: PARTS[part] ? part : "memo" } : page === "findings" ? { page, part: TABS[id] ? id : "prices" } : { page: PAGES[page] ? page : "overview" }; }
async function draw() {
  const at = where();
  if (at.page === "idea" && detail?.id !== at.id) await loadIdea(at.id);
  $(".side nav").replaceChildren(...Object.entries(GROUPS).flatMap(([title, keys]) => [el("span", { className: "group" }, title), ...keys.map(k => el("a", { href: `#${k}`, "aria-current": k === (PARENT[at.page] || at.page) ? "page" : null }, icon(ICONS[k]), PAGES[k]))]));
  $("#search input").value = hunt.text; $("#rate").textContent = currency.rupees ? rateNote() : "";
  document.querySelectorAll("#currency input").forEach(r => r.checked = (r.value === "INR") === currency.rupees);
  $("#view").replaceChildren(...(at.page === "idea" ? ideaPage(at.id, at.part) : pages[at.page].call(null, at.part)).flat(5).filter(Boolean));
  const tab = $(".sub [aria-current=page]"); if (tab) tab.parentElement.scrollLeft = tab.offsetLeft - 40;
  document.title = `${at.page === "idea" ? detail.name : PAGES[at.page]} | Dubai Venture Intelligence`;
}
addEventListener("hashchange", () => { $("#drawer").close(); if (data) busy(async () => { await draw(); scrollTo(0, 0); $("#view").focus({ preventScroll: true }); }); });
$("#drawer").addEventListener("click", e => e.target === e.currentTarget && e.currentTarget.close());
$("#search input").addEventListener("input", e => { Object.assign(hunt, { text: e.target.value, only: "" }); if (data && where().page === "discover") draw(); });
$("#search").addEventListener("submit", e => { e.preventDefault(); if (where().page === "discover") draw(); else location.hash = "discover"; });
$("#currency").addEventListener("change", e => { saved.currency = e.target.value; store(); currency.rupees = saved.currency === "INR"; if (data) { const at = scrollY; draw().then(() => scrollTo(0, at)); } });
async function start() { await refresh(); await draw(); }
busy(start);
