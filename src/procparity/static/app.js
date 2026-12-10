import { affectedObservations } from "./impact.js";

const $ = (id) => document.getElementById(id);
const el = (tag, text, className) => {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = text;
  if (className) node.className = className;
  return node;
};
const append = (parent, ...children) => { parent.append(...children.filter((child) => child !== null && child !== undefined && child !== false)); return parent; };

let config;
let selected = null;
let record = null;
let pollTimer;
let version = 0;
let view = "code";
let sourceMode = "sample";
let caseFilter = "all";
let busy = false;
let diffSource = "";
let diffCase = "";
let targetCase = "";
let mapPick = -1;

const STEPS = [
  ["code", "Code side by side"],
  ["tests", "Tests"],
  ["differences", "Differences"],
  ["attempts", "How it got here"],
  ["decision", "Decision"],
];

// Pipeline stages in order, with plain names. Server stage strings start with these prefixes.
const PROGRESS = [
  ["Preparing PostgreSQL fixture", "Create a fresh database from the tables and starting data"],
  ["Understanding routine", "Read the routine and list its inputs, tables and risks"],
  ["Characterizing Set A", "Record what the SQL returns for each test input"],
  ["Translating and running baseline", "Write the Python, plus a one-shot translation to compare against"],
  ["Verifying Set A", "Run the Python on the same tests and repair any differences"],
  ["Running independent Set B", "Run the tests that were kept back until the end"],
  ["Scoring evidence", "Count branches reached and planted bugs caught"],
];

/* ---------- small helpers ---------- */

function setNotice(message = "") {
  $("notice").textContent = message;
  $("notice").hidden = !message;
}

async function api(path, options = {}) {
  const response = await fetch(path, { ...options, headers: { "Content-Type": "application/json", ...(options.headers || {}) } });
  let data = {};
  try { data = await response.json(); } catch { /* non-JSON error page */ }
  if (!response.ok) {
    const detail = Array.isArray(data.detail)
      ? data.detail.map((item) => `${item.loc.slice(1).join(".")}: ${item.msg}`).join("; ")
      : data.detail;
    throw new Error(detail || `The server returned an error (${response.status}). Try again.`);
  }
  return data;
}

function button(text, click, className = "button") {
  const item = el("button", text, className);
  item.type = "button";
  item.addEventListener("click", click);
  return item;
}

function status(text, kind) { return el("span", text, `status ${kind}`); }
function plural(count, word, many = `${word}s`) { return `${count} ${count === 1 ? word : many}`; }

function when(iso) {
  if (!iso) return "";
  const seconds = (Date.now() - new Date(iso).getTime()) / 1000;
  if (seconds < 60) return "just now";
  if (seconds < 3600) return `${Math.round(seconds / 60)} min ago`;
  if (seconds < 86400) return `${Math.round(seconds / 3600)} h ago`;
  return new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short" });
}

function table(headings, rows, className = "") {
  const head = el("tr");
  for (const heading of headings) { const cell = el("th", heading); cell.scope = "col"; head.append(cell); }
  const body = el("tbody");
  for (const values of rows) {
    const row = el("tr");
    if (values.className) row.className = values.className;
    if (values.id) row.id = values.id;
    for (const value of values.cells || values) row.append(append(el("td"), value instanceof Node ? value : document.createTextNode(value ?? "—")));
    body.append(row);
  }
  return append(el("div", undefined, "table-wrap"), append(el("table", undefined, className), append(el("thead"), head), body));
}

function panel(title, ...children) {
  return append(el("section", undefined, "panel"), title ? el("h2", title) : null, ...children);
}

function json(value) { return el("pre", JSON.stringify(value, null, 2), "json"); }
function disclosure(title, ...children) { return append(el("details"), el("summary", title), ...children); }

/** Plain-language rendering of one observed outcome (what a routine returned or did). */
function outcome(obs) {
  if (!obs) return "—";
  const parts = [];
  if (obs.error) parts.push(`Error ${obs.error}${obs.detail ? `: ${obs.detail}` : ""}`);
  else if (obs.shape === "scalar" || obs.shape === undefined) parts.push(obs.result === null ? "NULL" : String(obs.result));
  else if (obs.shape === "void") parts.push("No return value");
  else {
    const text = isRows(obs.result) ? (obs.result.length ? obs.result.map(rowText).join(" | ") : "No rows") : JSON.stringify(obs.result);
    parts.push(text.length > 120 ? `${text.slice(0, 117)}…` : text);
  }
  const tables = Object.keys(obs.changes || {});
  if (tables.length) parts.push(`changed ${tables.join(", ")}`);
  return parts.join("; ");
}

function args(row) { return row.args.map((value) => (value === null ? "NULL" : JSON.stringify(value))).join(", ") || "no arguments"; }

function whoWrote(origin) {
  if (!origin) return "Python";
  if (/human|edit/i.test(origin)) return "Python, edited by a reviewer";
  if (/gemini/i.test(origin)) return "Python by Gemini";
  return "Python, prepared for the demo";
}

/* ---------- verdict logic (one place, used everywhere) ---------- */

function summarize(result) {
  const tests = result.tests;
  const seen = tests.filter((row) => row.group === "A");
  const unseen = tests.filter((row) => row.group === "B");
  const differing = tests.filter((row) => !row.passed);
  const baselineSame = result.baseline_tests.filter((row) => row.passed).length;
  const decision = result.review.filter((item) => item.revision === result.revision && item.action !== "edit").at(-1);
  let kind; let word; let text;
  if (differing.length) {
    kind = "differ"; word = "Differs";
    text = `${differing.length} of ${tests.length} tests give a different result from the original SQL.`;
  } else if (!unseen.length) {
    kind = "wait"; word = "Not fully checked";
    text = `All ${tests.length} tests match, but no tests were kept back, so the Python could be tailored to exactly these tests.`;
  } else {
    kind = "same"; word = "Matches";
    text = `Same results as the original SQL on all ${plural(tests.length, "test")}, including ${unseen.length} kept back until the Python was finished.`;
  }
  return { tests, seen, unseen, differing, baselineSame, decision, kind, word, text };
}

function runStatus(run) {
  if (run.state === "failed") return ["Run failed", "differ"];
  if (run.state !== "complete") return ["Running", "wait"];
  return ["Finished", "plain"];
}

/* ---------- the test tape ---------- */

function tape(result, { mini = false, onPick } = {}) {
  const wrap = el("div", undefined, `tape${mini ? " mini" : ""}`);
  const groups = [
    ["A", "Tests used while the Python was written"],
    ["B", "Tests kept back until the end"],
  ];
  for (const [group, label] of groups) {
    const rows = result.tests.filter((row) => row.group === group);
    if (!rows.length) continue;
    const cells = el("div", undefined, "tape-cells");
    for (const row of rows) {
      const name = `${row.id}, ${row.purpose}: ${row.passed ? "same result" : "different result"}`;
      const cell = onPick ? button(row.passed ? "" : "×", () => onPick(row), `cell ${row.passed ? "same" : "differ"}`) : el("span", row.passed ? "" : "×", `cell ${row.passed ? "same" : "differ"}`);
      cell.title = name;
      cell.setAttribute("aria-label", name);
      if (!onPick) cell.setAttribute("role", "img");
      cells.append(cell);
    }
    const block = append(el("div", undefined, "tape-group"), mini ? null : el("span", `${label} (${rows.filter((r) => r.passed).length} of ${rows.length} same)`, "tape-label"), cells);
    wrap.append(block);
  }
  return wrap;
}

/* ---------- navigation ---------- */

function workspacePage(page) {
  for (const id of ["setup", "overview", "run-view"]) $(id).hidden = id !== page;
  for (const [id, active] of [["overview-nav", page === "overview"], ["migration-nav", page === "setup"]]) {
    if (active) $(id).setAttribute("aria-current", "page"); else $(id).removeAttribute("aria-current");
  }
}

function leaveRun() { clearTimeout(pollTimer); version++; selected = null; record = null; }

function showOverview(focus = false) {
  leaveRun(); workspacePage("overview"); setNotice();
  history.replaceState(null, "", "/");
  if (focus) $("main").focus();
  refreshList().catch((error) => setNotice(error.message));
}

function showSetup(focus = false) {
  leaveRun(); workspacePage("setup"); setNotice();
  history.replaceState(null, "", "/?new=1");
  if (focus) $("main").focus();
  refreshList().catch((error) => setNotice(error.message));
}

const runDetails = new Map();

async function refreshList() {
  const runs = await api("/api/runs");
  renderRunLinks(runs);
  if (!$("overview").hidden) renderOverview(runs);
}

function renderRunLinks(runs) {
  $("runs").replaceChildren();
  if (!runs.length) $("runs").append(el("p", "No runs yet. Start a check to see it here.", "empty-history"));
  for (const run of runs) {
    const [label] = runStatus(run);
    const detail = runDetails.get(run.id);
    const verdict = detail ? detail.word : label;
    const item = el("button", undefined, "run-link");
    item.type = "button";
    if (run.id === selected) item.setAttribute("aria-current", "true");
    item.addEventListener("click", () => selectRun(run.id));
    append(item, el("strong", run.title), el("small", `${verdict} · ${run.mode === "demo" ? "Prepared" : "Gemini"} · ${when(run.created)}`));
    $("runs").append(item);
  }
}

async function renderOverview(runs) {
  const host = $("overview-grid");
  if (!runs.length) {
    host.replaceChildren(append(el("div", undefined, "empty-state"),
      el("strong", "No runs yet"),
      el("p", "Start with the Half-cent fee sample: its Python looks right but rounds differently from PostgreSQL.", "muted"),
      button("Start a new check", () => showSetup(true), "button primary")));
    return;
  }
  // Fetch details of the most recent completed runs so the table can show the verdict.
  await Promise.all(runs.slice(0, 12).filter((run) => run.state === "complete" && !runDetails.has(run.id)).map(async (run) => {
    try { const full = await api(`/api/runs/${run.id}`); if (full.result) runDetails.set(run.id, { ...summarize(full.result), result: full.result }); } catch { /* shown as Finished */ }
  }));
  if ($("overview").hidden) return;
  renderRunLinks(runs);
  const rows = runs.slice(0, 12).map((run) => {
    const detail = runDetails.get(run.id);
    const open = button(run.title, () => selectRun(run.id), "link-button");
    let result;
    if (detail) result = append(el("div"), status(detail.word, detail.kind), el("div", detail.text, "hint"), tape(detail.result, { mini: true }));
    else { const [label, kind] = runStatus(run); result = append(el("div"), status(label, kind), run.error ? el("div", run.error, "hint") : null); }
    return [open, result, run.mode === "demo" ? "Prepared translation" : "Gemini", when(run.created)];
  });
  host.replaceChildren(table(["Routine", "Result", "Python written by", "Started"], rows, "runs-table"));
}

async function selectRun(id, initialView) {
  clearTimeout(pollTimer);
  const token = ++version;
  selected = id; record = null;
  view = initialView || (new URLSearchParams(location.search).get("view") === "impact" ? "differences" : "code");
  caseFilter = "all"; diffSource = ""; diffCase = ""; targetCase = ""; mapPick = -1;
  setNotice();
  workspacePage("run-view");
  history.replaceState(null, "", `/?run=${id}`);
  $("run-view").replaceChildren(el("p", "Loading run…", "muted"));
  await refreshRun(id, token);
}

async function refreshRun(id, token) {
  try {
    const next = await api(`/api/runs/${id}`);
    if (token !== version) return;
    record = next;
    if (next.result) runDetails.set(id, { ...summarize(next.result), result: next.result });
    renderRun();
    await refreshList();
    if (token === version && ["queued", "running", "editing"].includes(next.state)) pollTimer = setTimeout(() => refreshRun(id, token), 1100);
  } catch (error) {
    if (token === version) setNotice(error.message);
  }
}

function go(next, focusSelector) {
  view = next;
  renderRun();
  const target = focusSelector ? $("run-view").querySelector(focusSelector) : $("run-view").querySelector(".steps [aria-current=step]");
  target?.focus();
}

/* ---------- run view ---------- */

function renderRun() {
  const container = $("run-view");
  const result = record.result;
  const head = append(el("div", undefined, "run-head"),
    button("← All runs", () => showOverview(true), "link-button back"),
    el("h1", record.title),
    append(el("p", undefined, "run-meta"),
      el("span", record.mode === "demo" ? "Python: prepared translation" : `Python: written by Gemini${result?.candidate?.model ? ` (${result.candidate.model})` : ""}`),
      result ? el("span", `Revision ${result.revision}`) : null,
      el("span", `Started ${when(record.created)}`)));
  container.replaceChildren(head);
  setNotice(record.state === "failed" ? "" : (record.error || ""));

  if (["queued", "running", "editing"].includes(record.state)) { container.append(progressView()); return; }
  if (!result) { container.append(failedView()); return; }

  const s = summarize(result);
  container.append(verdictBlock(result, s), facts(result), stepNav(s), views[view](result, s));
}

function progressView() {
  const stage = record.stage || "";
  const editing = record.state === "editing";
  const steps = editing ? [["Rechecking edited Python", "Run every test again against your edited Python"]] : PROGRESS;
  const now = editing ? 0 : Math.max(0, PROGRESS.findIndex(([prefix]) => stage.startsWith(prefix)));
  const list = el("ol", undefined, "progress");
  steps.forEach(([, label], index) => {
    const item = el("li", index === now && /attempt/.test(stage) ? `${label} (${stage.split("·").pop().trim()})` : label);
    item.className = index < now ? "done" : index === now ? "now" : "";
    if (index === now) item.setAttribute("aria-current", "step");
    list.append(item);
  });
  return append(el("section", undefined, "verdict wait"),
    append(el("div"), el("p", "Running", "verdict-word"), el("p", "Both versions are being run on fresh copies of the database. This page updates by itself.", "verdict-text"), list));
}

function failedView() {
  const box = append(el("section", undefined, "verdict differ"),
    append(el("div"), el("p", "Run failed", "verdict-word"),
      el("p", record.error || "The run stopped before any results were recorded.", "verdict-text"),
      el("p", /HTTP 5\d\d|HTTP 429/.test(record.error || "") ? "Gemini was busy or out of quota. Start the check again in a few minutes." : "Check the routine, tables and starting data, then start the check again.", "hint")),
    append(el("div", undefined, "verdict-next"), button("Start a new check", () => showSetup(true), "button primary")));
  const calls = record.events.filter((event) => event.stage && event.model);
  return append(el("div", undefined, "stack"), box, calls.length ? panel("Gemini calls before it stopped", modelTable(calls)) : null);
}

function verdictBlock(result, s) {
  const box = el("section", undefined, `verdict ${s.kind}`);
  box.setAttribute("aria-label", "Verdict");
  const left = append(el("div"), el("p", s.word, "verdict-word"), el("p", s.text, "verdict-text"));
  const base = result.baseline_tests.length;
  if (base) {
    left.append(append(el("p", undefined, "baseline-line"),
      "For comparison, a one-shot Gemini translation with no tests or repair matched on ",
      el("strong", `${s.baselineSame} of ${base}`), " of the same tests."));
  }
  let next;
  if (s.decision?.action === "accept") next = append(el("div", undefined, "verdict-next"), el("p", `Accepted by ${s.decision.actor || "a reviewer"}`, "decided accept"), button("Download evidence", () => go("decision"), "button"));
  else if (s.decision?.action === "reject") next = append(el("div", undefined, "verdict-next"), el("p", `Rejected by ${s.decision.actor || "a reviewer"}`, "decided reject"), button("Edit the Python", () => go("decision"), "button"));
  else if (s.kind === "differ") next = append(el("div", undefined, "verdict-next"), button("See what differs", () => go("differences"), "button primary"), el("p", "Then edit the Python or reject it.", "hint"));
  else next = append(el("div", undefined, "verdict-next"), button("Review and decide", () => go("decision"), "button primary"), el("p", "Accepting needs a reviewer name.", "hint"));
  const tapeBlock = append(el("div", undefined, "tape-block"),
    tape(result, { onPick: (row) => { targetCase = row.id; caseFilter = "all"; go("tests", `#case-${row.id}`); } }),
    append(el("div", undefined, "tape-legend"),
      append(el("span"), el("i", undefined, "same"), "Same result as the SQL"),
      append(el("span"), el("i", undefined, "differ"), "Different result"),
      el("span", "Select a square to open that test.")));
  return append(box, left, next, tapeBlock);
}

function facts(result) {
  const { coverage, mutation } = result;
  const repairs = Math.max(0, result.attempts.length - 1);
  const items = [
    ["SQL branches reached", coverage.total ? `${coverage.exercised.length} of ${coverage.total}` : "—",
      coverage.total ? "Paths through the SQL that at least one test went down." : "Branch tracking was not available for this routine."],
    ["Planted bugs caught", mutation?.total ? `${mutation.killed} of ${mutation.total}` : "Not run",
      mutation?.total ? "Small bugs put into the Python on purpose. Higher means the tests are sharper." : "Turn on bug checks when starting a run."],
    ["Repair rounds", String(repairs), repairs ? "Times the Python was rewritten after a test differed." : "The first version matched, or no repair was needed."],
    ["Gemini calls", String(result.model_calls.length), result.model_calls.length ? "Every call is listed under How it got here." : "Prepared translation: no model was used."],
  ];
  const list = el("dl", undefined, "facts");
  for (const [term, value, note] of items) list.append(append(el("div", undefined, "fact"), el("dt", term), el("dd", value), el("p", note)));
  return list;
}

function stepNav(s) {
  const nav = el("nav", undefined, "steps");
  nav.setAttribute("aria-label", "Review steps");
  for (const [key, label] of STEPS) {
    const item = button(label, () => go(key));
    if (key === "differences" && s.differing.length) item.append(el("span", String(s.differing.length), "count"));
    if (key === view) item.setAttribute("aria-current", "step");
    nav.append(item);
  }
  return nav;
}

/* ---------- step 1: code ---------- */

function codePanel(kind, title, origin, code) {
  const lines = code.trimEnd().split("\n").map((line, index) => append(el("span", undefined, "code-line"), el("b", index + 1), document.createTextNode(line)));
  const scroll = append(el("pre", undefined, "code-scroll"), ...lines);
  scroll.tabIndex = 0;
  scroll.setAttribute("aria-label", `${title} source`);
  return { node: append(el("section", undefined, `panel code-panel ${kind}`), append(el("div", undefined, "code-head"), el("h3", title), el("span", origin, `who ${kind}`)), scroll), lines, scroll };
}

function codeView(result) {
  const it = result.interpretation;
  const summary = panel("What this routine does", el("p", it.summary));
  const facts = el("dl", undefined, "summary-list");
  const params = result.routine.params.map((param) => `${param.name} (${param.type})`).join(", ");
  for (const [term, value] of [["Inputs", params || "None"], ["Returns", result.routine.returns || "Nothing"], ["Reads tables", it.reads.join(", ") || "Not listed"], ["Writes tables", it.writes.join(", ") || "Not listed"]]) {
    facts.append(el("dt", term), el("dd", value));
  }
  summary.append(facts);
  if (it.risks?.length) summary.append(el("h3", "Things that often go wrong when translating it"), append(el("ul", undefined, "risk-list"), ...it.risks.map((risk) => el("li", risk))));
  summary.append(el("p", `Summary source: ${result.interpretation_origin}. Treat it as a guide; the test results are the evidence.`, "hint"));

  const sql = codePanel("sql", "Original", "PL/pgSQL", result.fixture.source);
  const python = codePanel("py", "Migrated", whoWrote(result.candidate.origin), result.candidate.code);
  const content = append(el("div", undefined, "stack"), summary);

  if (result.candidate.line_map.length) {
    const list = el("div", undefined, "map-list");
    result.candidate.line_map.forEach((item, index) => {
      const pick = button("", () => { mapPick = index; highlight(); }, "map-item");
      append(pick, append(el("span", undefined, "ranges"),
        el("span", `SQL ${item.sql_start}–${item.sql_end}`, "who sql"), el("span", `Python ${item.python_start}–${item.python_end}`, "who py")),
        el("span", item.explanation));
      pick.setAttribute("aria-pressed", String(index === mapPick));
      list.append(pick);
    });
    const highlight = () => {
      const item = result.candidate.line_map[mapPick];
      [...list.children].forEach((node, index) => node.setAttribute("aria-pressed", String(index === mapPick)));
      for (const [side, start, end] of [[sql, item.sql_start, item.sql_end], [python, item.python_start, item.python_end]]) {
        side.lines.forEach((line, index) => line.classList.toggle("marked", index + 1 >= start && index + 1 <= end));
        const first = side.lines[start - 1];
        if (first) side.scroll.scrollTop = first.offsetTop - side.scroll.offsetTop - 12;
      }
    };
    content.append(append(el("div", undefined, "two"), sql.node, python.node),
      panel("Which lines match up", el("p", "Select a pair to highlight the SQL lines and the Python lines that do the same job.", "hint"), list));
    if (mapPick >= 0) queueMicrotask(highlight);
  } else {
    content.append(append(el("div", undefined, "two"), sql.node, python.node));
  }
  return content;
}

/* ---------- step 2: tests ---------- */

function testsView(result) {
  const filters = [["all", "All tests"], ["A", "Used while writing"], ["B", "Kept back until the end"], ["failed", "Different only"], ["baseline", "One-shot translation"]];
  const bar = el("div", undefined, "filter");
  bar.setAttribute("role", "group");
  bar.setAttribute("aria-label", "Show tests");
  for (const [value, label] of filters) {
    const item = button(label, () => { caseFilter = value; targetCase = ""; go("tests", `.filter [aria-pressed=true]`); });
    item.setAttribute("aria-pressed", String(caseFilter === value));
    bar.append(item);
  }
  const source = caseFilter === "baseline" ? result.baseline_tests : result.tests;
  const rows = source.filter((row) => (caseFilter === "failed" ? !row.passed : caseFilter === "A" || caseFilter === "B" ? row.group === caseFilter : true));
  const groupName = { A: "Used while writing", B: "Kept back" };
  const body = rows.length ? table(["Test", "What it checks", "Input", "Original SQL gave", "Python gave", "Result"], rows.map((row) => ({
    id: `case-${row.id}`,
    className: row.id === targetCase ? "is-target" : "",
    cells: [
      append(el("div"), el("strong", row.id), el("div", groupName[row.group] || "", "hint")),
      row.purpose,
      el("code", args(row)),
      el("span", outcome(row.expected), "value sql"),
      el("span", outcome(row.actual), "value py"),
      append(el("div"), status(row.passed ? "Same" : "Different", row.passed ? "same" : "differ"),
        disclosure("Full record", json({ input: row.args, original: row.expected, python: row.actual, ...(row.passed ? {} : { differences: row.diff }) }))),
    ],
  }))) : el("p", caseFilter === "failed" ? "No differences. Every test gave the same result as the original SQL." : "No tests in this group.", "muted");
  const heading = caseFilter === "baseline"
    ? el("p", "These are the same tests run against a one-shot Gemini translation that had no tests and no repair. It shows what you would get without ProcParity.", "hint")
    : el("p", "Each test ran the original SQL and the Python on a fresh copy of the same database.", "hint");

  const coverage = result.coverage;
  const coveragePanel = panel("SQL branches reached",
    el("p", coverage.total ? `${coverage.exercised.length} of ${coverage.total} paths through the SQL were taken by at least one test.` : "Branch tracking was not available for this routine.", "hint"));
  if (coverage.total) {
    coveragePanel.append(append(el("dl", undefined, "summary-list"),
      el("dt", "Reached"), el("dd", coverage.exercised.join(", ") || "None"),
      el("dt", "Not reached"), el("dd", coverage.uncovered.join(", ") || "None")));
  }
  coveragePanel.append(el("p", `Method: ${coverage.method}.`, "hint"));
  const mutation = result.mutation;
  const mutationPanel = panel("Planted bugs caught",
    el("p", mutation?.total ? `${mutation.killed} of ${mutation.total} small bugs put into the Python were caught by the tests. A bug that survives is a gap in the tests.` : "Bug planting was not run for this revision.", "hint"));
  if (mutation?.total) mutationPanel.append(table(["Python line", "Bug planted", "Caught?"], mutation.mutants.map((item) => [
    String(item.line), el("code", item.change), item.killed_by ? status(`Caught by ${item.killed_by}`, "same") : status("Not caught", "differ"),
  ])));
  const out = append(el("div", undefined, "stack"),
    append(el("section", undefined, "panel"), append(el("div", undefined, "panel-head"), el("h2", "Every test that ran"), bar), heading, body),
    append(el("div", undefined, "two"), coveragePanel, mutationPanel));
  if (targetCase) queueMicrotask(() => document.getElementById(`case-${targetCase}`)?.scrollIntoView({ block: "center" }));
  return out;
}

/* ---------- step 3: differences ---------- */

function differencesView(result) {
  const sources = [
    { key: "current", label: "Current Python", rows: result.tests, code: result.candidate.code },
    { key: "baseline", label: "One-shot translation", rows: result.baseline_tests, code: result.baseline.code },
    ...result.attempts.map((attempt) => ({ key: `attempt-${attempt.number}`, label: `Attempt ${attempt.number}`, rows: attempt.failures, code: attempt.code })),
  ];
  const hasDiff = (item) => item.rows.some((row) => !row.passed);
  const source = sources.find((item) => item.key === diffSource) || (hasDiff(sources[0]) ? sources[0] : sources.find(hasDiff)) || sources[0];
  const fellBack = !diffSource && source.key !== "current";
  const failures = source.rows.filter((row) => !row.passed);
  const pick = failures.find((row) => row.id === diffCase) || failures[0];

  const chooser = el("select");
  chooser.id = "diff-source";
  for (const item of sources) {
    const count = item.rows.filter((row) => !row.passed).length;
    const option = el("option", `${item.label}: ${count ? plural(count, "difference") : "no differences"}`);
    option.value = item.key;
    chooser.append(option);
  }
  chooser.value = source.key;
  chooser.addEventListener("change", () => { diffSource = chooser.value; diffCase = ""; go("differences", "#diff-source"); });
  const head = append(el("div", undefined, "panel-head"), el("h2", "Where the Python and the SQL disagree"),
    append(el("label", undefined, "field"), "Show differences for", chooser));

  if (!pick) {
    return append(el("section", undefined, "panel"), head,
      el("p", source.key === "current" ? "No differences. Every test gave the same result as the original SQL." : `No differences were recorded for the ${source.label.toLowerCase()}.`, "muted"));
  }
  const list = el("div", undefined, "diff-cases");
  list.setAttribute("role", "group");
  list.setAttribute("aria-label", "Tests that differ");
  for (const row of failures) {
    const item = button("", () => { diffSource = source.key; diffCase = row.id; go("differences", ".diff-case[aria-pressed=true]"); }, "diff-case");
    append(item, el("strong", `${row.id}: ${row.purpose}`), el("small", `Input: ${args(row)}`));
    item.setAttribute("aria-pressed", String(row.id === pick.id));
    list.append(item);
  }
  const observed = affectedObservations(pick.diff);
  const detail = append(el("div"), el("h3", `${pick.id}: ${pick.purpose}`), append(el("p", undefined, "hint"), "Input: ", el("code", args(pick))));
  for (const item of observed) {
    detail.append(append(el("div", undefined, "observation"), el("h3", item.label),
      append(el("div", undefined, "compare"),
        append(el("div", undefined, "sql"), el("h4", "Original SQL"), el("pre", show(item.expected, item.table))),
        append(el("div", undefined, "py"), el("h4", source.label), el("pre", show(item.actual, item.table))))));
    if (item.table) detail.lastChild.append(el("p", "+ row added, − row removed, compared with the starting data.", "hint"));
  }
  detail.append(disclosure(`${source.label} code`, el("pre", source.code, "json")));
  return append(el("section", undefined, "panel"), head,
    el("p", fellBack
      ? `The current Python has no differences. Showing the ${source.label.toLowerCase()} instead, so you can see what was caught and fixed.`
      : "Only differences actually seen when running both versions are shown.", "hint"),
    append(el("div", undefined, "diff-layout"), list, detail));
}

const cellText = (value) => (value === null ? "NULL" : typeof value === "object" ? JSON.stringify(value) : String(value));
const rowText = (row) => (Array.isArray(row) ? row.map(cellText).join(", ") : cellText(row));
const isRows = (value) => Array.isArray(value) && value.every(Array.isArray);

/** Turn an observed value into short readable lines. Table changes show only rows added (+) or removed (−). */
function show(value, isTable) {
  if (isTable) {
    if (!value) return "No rows added, changed or removed";
    const before = (value.before || []).map(JSON.stringify);
    const after = (value.after || []).map(JSON.stringify);
    const left = [...before];
    const added = [];
    for (const row of after) { const at = left.indexOf(row); if (at >= 0) left.splice(at, 1); else added.push(row); }
    const lines = [...added.map((row) => `+ ${rowText(JSON.parse(row))}`), ...left.map((row) => `− ${rowText(JSON.parse(row))}`)];
    return lines.length ? lines.join("\n") : "No net change";
  }
  if (value === undefined) return "Nothing";
  if (isRows(value)) return value.length ? value.map(rowText).join("\n") : "No rows";
  return cellText(value);
}

/* ---------- step 4: how it got here ---------- */

function modelTable(calls) {
  return table(["Step", "Model", "Try", "Outcome", "Tokens in / out", "Time"], calls.map((call) => [
    call.stage, call.model, String(call.attempt),
    call.status === "ok" ? status("OK", "same") : append(el("div"), status("Failed", "differ"), el("div", call.error || "", "hint")),
    `${call.input_tokens ?? "—"} / ${call.output_tokens ?? "—"}`, call.elapsed_ms ? `${(call.elapsed_ms / 1000).toFixed(1)} s` : "—",
  ]));
}

function attemptsView(result) {
  const timeline = el("ol", undefined, "timeline");
  for (const item of result.attempts) {
    const ok = item.parity.passed === item.parity.total;
    timeline.append(append(el("li"),
      el("span", String(item.number), `dot ${ok ? "same" : "differ"}`),
      append(el("div"),
        append(el("h3"), item.number === 1 ? "First translation" : `Repair ${item.number - 1}`, status(`${item.parity.passed} of ${item.parity.total} same`, ok ? "same" : "differ")),
        el("p", item.origin, "hint"),
        item.changes?.length ? append(el("ul", undefined, "risk-list"), ...item.changes.map((change) => el("li", change))) : null,
        item.repair_error ? el("p", `Repair failed: ${item.repair_error}`, "hint") : null,
        disclosure("Show this version's Python", el("pre", item.code, "json")))));
  }
  return append(el("div", undefined, "stack"),
    panel("How the Python got here", el("p", "Each round ran the tests used while writing. When a result differed, the failing tests went back to Gemini for a fix.", "hint"), timeline),
    panel("One-shot translation for comparison", el("p", `${result.baseline.origin}. Written in one go with no tests and no repair.`, "hint"), disclosure("Show its Python", el("pre", result.baseline.code, "json"))),
    panel("Gemini calls", result.model_calls.length ? modelTable(result.model_calls) : el("p", "None. This run used the prepared translation.", "muted")));
}

/* ---------- step 5: decision ---------- */

function decisionView(result, s) {
  const required = result.flags.filter((flag) => flag.required);
  const checks = [];
  const flagList = el("div");
  for (const flag of result.flags) {
    const box = append(el("div", undefined, "flag"), el("small", flag.source));
    if (flag.required) {
      const input = el("input");
      input.type = "checkbox"; input.value = flag.id;
      input.checked = !!s.decision?.acknowledgments.includes(flag.id);
      box.append(append(el("label", undefined, "check"), input, el("span", `I have read this: ${flag.text}`)));
      checks.push(input);
    } else box.append(el("p", flag.text));
    flagList.append(box);
  }

  const reviewer = el("input"); reviewer.maxLength = 120; reviewer.id = "reviewer"; reviewer.autocomplete = "name";
  const note = el("textarea"); note.rows = 2; note.maxLength = 1000; note.id = "decision-note";

  const gate = el("ul", undefined, "gate");
  const conditions = () => [
    [s.differing.length === 0, s.differing.length ? `${plural(s.differing.length, "test")} still ${s.differing.length === 1 ? "differs" : "differ"} from the SQL` : "Every test gives the same result as the SQL"],
    [s.unseen.length > 0, s.unseen.length ? `${plural(s.unseen.length, "test")} kept back until the end also ran` : "No tests were kept back until the end"],
    [checks.every((item) => item.checked), required.length ? `${plural(required.length, "warning")} below ${checks.every((item) => item.checked) ? "acknowledged" : "must be acknowledged"}` : "No warnings need acknowledging"],
    [reviewer.value.trim().length > 0, reviewer.value.trim() ? "Reviewer named" : "Enter your name as the reviewer"],
  ];
  const accept = button("Accept this Python", () => send("accept"), "button primary");
  const reject = button("Reject", () => send("reject"), "button reject");
  const update = () => {
    const list = conditions();
    gate.replaceChildren(...list.map(([ok, text]) => append(el("li", undefined, ok ? "ok" : "no"), el("span", ok ? "✓" : "✕", "mark"), el("span", text))));
    accept.disabled = !list.every(([ok]) => ok);
    reject.disabled = !reviewer.value.trim();
  };
  for (const input of checks) input.addEventListener("change", update);
  reviewer.addEventListener("input", update);
  update();

  const send = (action) => sendReview({
    action, revision: result.revision, note: note.value, actor: reviewer.value,
    acknowledgments: checks.filter((item) => item.checked).map((item) => item.value),
    ...(action === "edit" ? { code: editor.value } : {}),
  });

  const decide = panel("Decision");
  if (s.decision) {
    decide.append(el("p", `${s.decision.action === "accept" ? "Accepted" : "Rejected"} by ${s.decision.actor || "a reviewer"} on ${new Date(s.decision.time).toLocaleString()}.${s.decision.note ? ` Note: ${s.decision.note}` : ""}`, `decided ${s.decision.action}`));
  }
  if (s.decision?.action === "accept") {
    decide.append(el("p", "Download the evidence: the SQL, the accepted Python, every test and its results. Anyone can replay it.", "hint"),
      append(el("div", undefined, "actions"),
        ...[["md", "Download evidence (Markdown)"], ["pdf", "Download evidence (PDF)"]].map(([format, label]) => {
          const link = el("a", label, "button"); link.href = `/api/runs/${record.id}/export?format=${format}`; return link;
        })));
  } else {
    decide.append(el("p", "Accept is available when all of these are true:", "hint"), gate);
    if (result.flags.length) decide.append(el("h3", "Warnings"), flagList);
    if (result.review_notes.length) decide.append(disclosure("Gemini's notes for the reviewer", ...result.review_notes.map((item) => el("p", item))));
    if (result.review_notes_error) decide.append(el("p", result.review_notes_error, "hint"));
    if (result.fixture.release) decide.append(el("p", `Ticket ${result.fixture.release.ticket}, migration owner ${result.fixture.release.owner}.`, "hint"));
    decide.append(append(el("div", undefined, "decision-form"),
      append(el("label", undefined, "field"), "Your name", reviewer),
      append(el("label", undefined, "field"), append(el("span"), "Note ", el("span", "(optional, saved with the decision)", "hint")), note),
      append(el("div", undefined, "actions"), accept, reject)));
  }

  const editor = el("textarea"); editor.rows = 16; editor.spellcheck = false; editor.value = result.candidate.code; editor.id = "editor";
  const edit = panel("Edit the Python",
    el("p", "Change the Python and every test runs again on fresh databases. The edit is saved as a new revision.", "hint"),
    disclosure("Open the editor", append(el("label", undefined, "field"), "Python", editor),
      append(el("div", undefined, "actions"), button("Save and rerun all tests", () => send("edit"), "button primary"))));

  const historyPanel = panel("Decision history", result.review.length
    ? table(["When", "Revision", "Decision", "Reviewer", "Note"], result.review.map((item) => [
      new Date(item.time).toLocaleString(), String(item.revision), { accept: "Accepted", reject: "Rejected", edit: "Edited" }[item.action] || item.action, item.actor || "—", item.note || "—"]))
    : el("p", "No decisions yet.", "muted"));
  return append(el("div", undefined, "stack"), decide, edit, historyPanel);
}

const views = { code: codeView, tests: testsView, differences: differencesView, attempts: attemptsView, decision: decisionView };

async function sendReview(payload) {
  if (busy) return;
  const id = record.id;
  const token = version;
  busy = true;
  setNotice();
  try {
    const next = await api(`/api/runs/${id}/review`, { method: "POST", body: JSON.stringify(payload) });
    if (token === version) {
      record = next;
      if (next.result) runDetails.set(id, { ...summarize(next.result), result: next.result });
      renderRun();
      if (next.state === "editing") pollTimer = setTimeout(() => refreshRun(id, token), 900);
      refreshList().catch(() => {});
    }
  } catch (error) {
    if (token === version) setNotice(error.message);
  } finally {
    busy = false;
  }
}

/* ---------- setup form ---------- */

function mode() { return document.querySelector('input[name="mode"]:checked')?.value || "demo"; }

function setSource(next) {
  sourceMode = next;
  const upload = next === "upload";
  $("upload-field").hidden = !upload;
  $("sample-field").hidden = upload;
  for (const field of ["title", "source"]) $(field).required = upload;
  $("samples-tab").setAttribute("aria-pressed", String(!upload));
  $("upload-tab").setAttribute("aria-pressed", String(upload));
  $("mode-demo").disabled = upload;
  if (upload) $("mode-gemini").checked = true;
  modeHelp();
}

function modeHelp() {
  if (!config) return;
  const gemini = mode() === "gemini";
  $("mode-gemini").disabled = !config.gemini_available;
  if (!config.gemini_available) {
    $("gemini-note").textContent = "Not available: the server has no Gemini key. Add GEMINI_API_KEY and GEMINI_MODEL to .env and restart.";
    if (gemini) $("mode-demo").checked = true;
  }
  const help = sourceMode === "upload" && !config.gemini_available
    ? "Uploaded routines need Gemini to write their Python, and Gemini is not set up on this server."
    : mode() === "gemini"
      ? "Takes about a minute. Your SQL, tables and starting data are sent to Gemini."
      : "Takes a few seconds. Nothing leaves this machine.";
  $("mode-help").textContent = help;
  $("start").disabled = busy || (sourceMode === "upload" && !config.gemini_available);
  $("start").textContent = busy ? "Starting…" : "Run check";
}

for (const id of ["new", "migration-nav", "overview-new"]) $(id).addEventListener("click", () => showSetup(true));
$("overview-nav").addEventListener("click", () => showOverview(true));
$("samples-tab").addEventListener("click", () => setSource("sample"));
$("upload-tab").addEventListener("click", () => setSource("upload"));
for (const radio of document.querySelectorAll('input[name="mode"]')) radio.addEventListener("change", modeHelp);
for (const target of ["source", "schema", "seed"]) {
  $(`${target}-file`).addEventListener("change", async (event) => {
    const file = event.target.files[0];
    if (!file) return;
    try {
      if (file.size > 120000) throw new Error(`${file.name} is larger than 120 KB. Use a smaller file.`);
      $(target).value = await file.text();
      setNotice();
    } catch (error) { setNotice(error.message); }
  });
}

$("create").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (busy) return;
  busy = true; modeHelp(); setNotice();
  try {
    const payload = { mode: mode(), mutations: $("mutations").checked, owner: $("owner").value, change_ticket: $("change-ticket").value };
    const extra = $("inputs").value.trim();
    if (extra) {
      try { payload.tests = JSON.parse(extra); } catch { throw new Error("Your test inputs are not valid JSON. Check brackets and quotes."); }
      if (!Array.isArray(payload.tests)) throw new Error("Test inputs must be a list, starting with [ and ending with ].");
    }
    if (sourceMode === "sample") payload.sample_id = document.querySelector('input[name="sample"]:checked')?.value;
    else Object.assign(payload, { title: $("title").value, source: $("source").value, schema_sql: $("schema").value, seed: $("seed").value, ordered: $("ordered").checked });
    const created = await api("/api/runs", { method: "POST", body: JSON.stringify(payload) });
    busy = false;
    await selectRun(created.id);
    $("main").focus();
  } catch (error) {
    setNotice(error.message);
  } finally {
    busy = false; modeHelp();
  }
});

async function initialize() {
  config = await api("/api/config");
  const tiers = { easy: "Easy", medium: "Medium", hard: "Hard" };
  const grouped = {};
  for (const sample of config.samples) (grouped[sample.tier] ||= []).push(sample);
  let first = true;
  for (const tier of Object.keys(tiers).concat(Object.keys(grouped).filter((key) => !tiers[key]))) {
    if (!grouped[tier]) continue;
    const grid = el("div", undefined, "choice-grid");
    for (const sample of grouped[tier]) {
      const radio = el("input"); radio.type = "radio"; radio.name = "sample"; radio.value = sample.id; radio.checked = first; first = false;
      grid.append(append(el("label", undefined, "choice"), radio, el("strong", sample.name), el("p", sample.description)));
    }
    $("sample-grid").append(append(el("div", undefined, "tier"), el("h3", tiers[tier] || tier), grid));
  }
  modeHelp();
  const params = new URLSearchParams(location.search);
  const run = params.get("run");
  if (run && /^[0-9a-f]{32}$/.test(run)) await selectRun(run);
  else if (params.get("new")) {
    showSetup();
    if (params.get("new") === "gemini" && config.gemini_available) { $("mode-gemini").checked = true; modeHelp(); }
  } else showOverview();
}

initialize().catch((error) => setNotice(`Could not reach the ProcParity server: ${error.message}`));
