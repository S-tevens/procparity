import { affectedObservations } from "./impact.js";

const $ = (id) => document.getElementById(id);
const el = (tag, text, className) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
};

let config;
let selected = null;
let record = null;
let pollTimer;
let version = 0;
let view = "Migration";
let sourceMode = "sample";
let caseFilter = "all";
let busy = false;
let impactSource = "";
let impactCase = "";

function setNotice(message = "") {
  $("notice").textContent = message;
  $("notice").hidden = !message;
}

async function api(path, options = {}) {
  const result = await fetch(path, {
    ...options,
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
  });
  const data = await result.json();
  if (!result.ok) {
    const detail = Array.isArray(data.detail)
      ? data.detail.map((item) => `${item.loc.slice(1).join(".")}: ${item.msg}`).join(" · ")
      : data.detail;
    throw new Error(detail || "Request failed");
  }
  return data;
}

function button(text, click, extra = "") {
  const item = el("button", text, `button ${extra}`);
  item.type = "button";
  item.addEventListener("click", click);
  return item;
}

function append(parent, ...children) {
  parent.append(...children);
  return parent;
}

function panel(title, ...children) {
  return append(el("section", undefined, "panel"), el("h2", title), ...children);
}

function mark(text, kind = "") {
  return el("span", text, `badge ${kind}`);
}

function textPair(title, content) {
  return append(el("div"), el("strong", title), el("p", content, "muted"));
}

function json(value) {
  return el("pre", JSON.stringify(value, null, 2), "json");
}

function disclosure(title, ...children) {
  return append(el("details"), el("summary", title), ...children);
}

function table(headings, rows) {
  const tableElement = el("table");
  const headingsRow = el("tr");
  for (const heading of headings) {
    const cell = el("th", heading);
    cell.scope = "col";
    headingsRow.append(cell);
  }
  const body = el("tbody");
  for (const values of rows) {
    const row = el("tr");
    for (const value of values) {
      row.append(append(el("td"), value instanceof Node ? value : document.createTextNode(value ?? "—")));
    }
    body.append(row);
  }
  return append(el("div", undefined, "table-container"),
    append(tableElement, append(el("thead"), headingsRow), body));
}

function setSource(mode) {
  sourceMode = mode;
  const upload = mode === "upload";
  $("upload-field").hidden = !upload;
  $("upload-field").disabled = !upload;
  $("sample-field").hidden = upload;
  $("sample-field").disabled = upload;
  for (const [id, pressed] of [["samples-tab", !upload], ["upload-tab", upload]]) {
    $(id).classList.toggle("is-active", pressed);
    $(id).setAttribute("aria-pressed", String(pressed));
  }
  $("mode").value = upload ? "gemini" : "demo";
  $("mode").options[0].disabled = upload;
  modeHelp();
}

function modeHelp() {
  if (!config) return;
  const demo = $("mode").value === "demo";
  $("mode-help").textContent = demo
    ? "Uses authored Python candidates and executes every comparison on PostgreSQL."
    : config.gemini_available
      ? "SQL, seed data, and failure evidence are sent to the configured Gemini provider."
      : "Configure Gemini on the server to translate with a live model.";
  $("start").disabled = busy || (!demo && !config.gemini_available);
}

function workspacePage(page) {
  for (const id of ["setup", "overview", "run-view"]) $(id).hidden = id !== page;
  for (const [id, active] of [["overview-nav", page === "overview"], ["migration-nav", page === "setup"]]) {
    if (active) $(id).setAttribute("aria-current", "page");
    else $(id).removeAttribute("aria-current");
  }
}

function showOverview(focus = false) {
  clearTimeout(pollTimer);
  version++;
  selected = null;
  record = null;
  workspacePage("overview");
  setNotice();
  if (focus) $("main").focus();
  refreshList().catch((error) => setNotice(error.message));
}

function showSetup(focus = false) {
  clearTimeout(pollTimer);
  version++;
  selected = null;
  record = null;
  workspacePage("setup");
  setNotice();
  if (focus) $("main").focus();
  refreshList().catch((error) => setNotice(error.message));
}

async function refreshList() {
  const runs = await api("/api/runs");
  $("runs").replaceChildren();
  renderOverview(runs);
  if (!runs.length) {
    $("runs").append(el("p", "No migration runs yet.", "empty-history"));
  }
  for (const run of runs) {
    const item = el("button", undefined, `run-link ${run.id === selected ? "current" : ""}`);
    item.type = "button";
    if (run.id === selected) item.setAttribute("aria-current", "true");
    item.addEventListener("click", () => selectRun(run.id));
    append(item, el("span", undefined, `dot ${run.state}`),
      append(el("span"), el("strong", run.title), el("small", statusName(run))));
    $("runs").append(item);
  }
}

function renderOverview(runs) {
  const complete = runs.filter((run) => run.state === "complete");
  const failed = runs.filter((run) => run.state === "failed");
  const active = runs.length - complete.length - failed.length;
  const rows = [
    { label: "Evidence ready", count: complete.length, color: "blue" },
    { label: "In progress", count: active, color: "green" },
    { label: "Run failed", count: failed.length, color: "pink" },
  ];
  const chart = el("div", undefined, "overview-chart");
  const scale = Math.max(...rows.map((row) => row.count), 1);
  for (const row of rows) {
    const bar = el("div", undefined, `overview-bar ${row.color}`);
    bar.style.height = `${100 * row.count / scale}%`;
    const track = append(el("div", undefined, "overview-track"), bar);
    track.setAttribute("aria-hidden", "true");
    chart.append(append(el("div", undefined, "overview-bar-column"),
      el("strong", row.count), track, el("span", row.label)));
  }
  const activity = el("div", undefined, "overview-activity");
  for (const run of runs.slice(0, 4)) {
    const item = button(run.title, () => selectRun(run.id), "overview-run-link");
    activity.append(append(el("div", undefined, "overview-run"), item, mark(statusName(run),
      run.state === "complete" ? "pass" : run.state === "failed" ? "fail" : "")));
  }
  if (!runs.length) activity.append(el("p", "Create a migration to see its status here.", "muted"));
  const recent = complete[0];
  const evidenceCard = panel("Latest evidence",
    el("strong", recent ? recent.title : "Awaiting a completed run", "overview-feature-title"),
    el("p", recent ? "Review test outcomes and trace observed differences." : "Evidence appears after a migration run finishes.", "subtitle"));
  evidenceCard.classList.add("overview-feature");
  if (recent) evidenceCard.append(button("Inspect impact ↗", () => selectRun(recent.id, "Impact map"), "small"));
  const workflow = panel("Migration workflow", chart);
  workflow.classList.add("overview-workflow");
  const total = panel("Tracked runs", el("strong", runs.length, "overview-number"),
    el("p", "Runs in your workspace", "muted"));
  $("overview-grid").replaceChildren(workflow, total, panel("Recent activity", activity), evidenceCard);
}

function statusName(run) {
  if (run.state === "complete") return "Evidence ready";
  if (run.state === "failed") return "Failed";
  return run.stage;
}

async function selectRun(id, initialView) {
  clearTimeout(pollTimer);
  const token = ++version;
  selected = id;
  record = null;
  view = initialView || (new URLSearchParams(window.location.search).get("view") === "impact" ? "Impact map" : "Migration");
  caseFilter = "all";
  impactSource = "";
  impactCase = "";
  setNotice();
  workspacePage("run-view");
  $("run-view").replaceChildren(el("p", "Loading run…"));
  await refreshRun(id, token);
}

async function refreshRun(id, token) {
  try {
    const next = await api(`/api/runs/${id}`);
    if (token !== version) return;
    record = next;
    renderRun();
    await refreshList();
    if (token === version && ["queued", "running", "editing"].includes(next.state)) {
      pollTimer = setTimeout(() => refreshRun(id, token), 1100);
    }
  } catch (error) {
    if (token === version) setNotice(error.message);
  }
}

function metric(label, value) {
  return append(el("div", undefined, "metric panel"), el("span", label), el("strong", value));
}

function ratio(rows) {
  return `${rows.filter((row) => row.passed).length}/${rows.length}`;
}

function renderRun() {
  const container = $("run-view");
  const result = record.result;
  const state = statusName(record);
  const title = append(el("div", undefined, "run-title"), el("h1", record.title),
    append(el("div", undefined, "metadata"), mark(record.mode === "demo" ? "Authored demo" : "Gemini"),
      result ? `Revision ${result.revision}` : state));
  container.replaceChildren(title);
  setNotice(record.error || "");
  if (["queued", "running", "editing"].includes(record.state)) {
    container.append(append(el("div", undefined, "panel pending"),
      el("span", undefined, "spinner"), el("p", record.stage)));
    return;
  }
  if (!result) {
    container.append(panel("Run failed", record.events.length
      ? modelTable(record.events) : el("p", "Review the error and create another run.", "subtitle")));
    return;
  }
  const {coverage, mutation, tests} = result;
  container.append(append(el("div", undefined, "metrics"),
    metric("Characterization · A", ratio(tests.filter((row) => row.group === "A"))),
    metric("Held out · B", ratio(tests.filter((row) => row.group === "B"))),
    metric("Baseline parity", ratio(result.baseline_tests)),
    metric("Branches reached", coverage.rate === null ? "—" : `${Math.round(coverage.rate * 100)}%`),
    metric("Mutants killed", mutation?.total ? `${mutation.killed}/${mutation.total}` : "—")));
  const tabs = el("nav", undefined, "tabs");
  tabs.setAttribute("aria-label", "Run views");
  for (const tab of ["Migration", "Impact map", "Test evidence", "Attempts", "Review & export"]) {
    const item = button(tab, () => { view = tab; renderRun(); }, tab === view ? "is-active" : "");
    item.setAttribute("aria-pressed", String(tab === view));
    tabs.append(item);
  }
  const views = { Migration: migration, "Impact map": impactMap, "Test evidence": evidence, Attempts: attempts, "Review & export": review };
  container.append(tabs, views[view](result));
}

function codePanel(title, code, provenance) {
  const lines = code.trimEnd().split("\n").map((line, index) =>
    append(el("span", undefined, "code-line"), el("b", index + 1), document.createTextNode(line)));
  const block = append(el("pre", undefined, "code-scroll"), ...lines);
  return {
    node: append(el("section", undefined, "panel code-panel"),
      append(el("div", undefined, "code-header"), el("h3", title), mark(provenance)), block),
    lines,
  };
}

function migration(result) {
  const sql = codePanel("Original PL/pgSQL", result.fixture.source, "Original");
  const python = codePanel("Python candidate", result.candidate.code, result.candidate.origin);
  const overview = panel("Routine summary", el("p", result.interpretation.summary, "subtitle"));
  const inputs = result.routine.params.map((param) => `${param.name} · ${param.type}`).join(", ");
  overview.append(el("p", inputs || "No input parameters", "subtitle"));
  if (result.interpretation.reads.length || result.interpretation.writes.length) {
    overview.append(el("p", `Reads: ${result.interpretation.reads.join(", ") || "—"} · Writes: ${result.interpretation.writes.join(", ") || "—"}`, "subtitle"));
  }
  if (result.candidate.model) overview.append(el("p", `Model: ${result.candidate.model}`, "subtitle"));
  const content = append(el("div", undefined, "stack"), overview, append(el("div", undefined, "two"), sql.node, python.node));
  if (result.candidate.line_map.length) {
    const mappings = el("div", undefined, "mapping");
    const label = el("p", "Select a range to highlight corresponding lines.", "subtitle");
    for (const item of result.candidate.line_map) {
      const control = button(`SQL ${item.sql_start}–${item.sql_end} ↔ Python ${item.python_start}–${item.python_end}`, () => {
        for (const [side, start, end] of [[sql, item.sql_start, item.sql_end], [python, item.python_start, item.python_end]]) {
          side.lines.forEach((line, index) => line.classList.toggle("marked", index + 1 >= start && index + 1 <= end));
          const first = side.lines[start - 1];
          if (first) first.parentElement.scrollTop = first.offsetTop - first.parentElement.offsetTop;
        }
        label.textContent = item.explanation;
      }, "small");
      mappings.append(control);
    }
    content.append(panel("Source line map", label, mappings));
  }
  return content;
}

function impactMap(result) {
  const sources = [
    { key: "current", label: "Current revision", rows: result.tests, code: result.candidate.code },
    { key: "baseline", label: "Baseline", rows: result.baseline_tests, code: result.baseline.code },
    ...result.attempts.map((attempt) => ({
      key: `attempt-${attempt.number}`, label: `Attempt ${attempt.number}`,
      rows: attempt.failures, code: attempt.code,
    })),
  ];
  const hasFailure = (source) => source.rows.some((row) => !row.passed);
  const source = sources.find((item) => item.key === impactSource)
    || sources.find(hasFailure) || sources[0];
  const failures = source.rows.filter((row) => !row.passed);
  const selected = failures.find((row) => row.id === impactCase) || failures[0];
  const selector = el("select");
  selector.setAttribute("aria-label", "Candidate to inspect");
  for (const item of sources) {
    const option = el("option", item.label);
    option.value = item.key;
    selector.append(option);
  }
  selector.value = source.key;
  const display = el("div", undefined, "impact-layout");
  const section = append(el("section", undefined, "impact-panel"),
    append(el("div", undefined, "toolbar"), el("h2", "Observed failure impact"), selector),
    display);
  selector.addEventListener("change", () => {
    impactSource = selector.value;
    impactCase = "";
    section.replaceWith(impactMap(result));
    $("run-view").querySelector(".impact-panel select").focus();
  });
  const cases = el("div", undefined, "impact-column impact-cases");
  cases.append(el("h3", "Failing cases"));
  for (const row of failures) {
    const item = button(`${row.id} · ${row.purpose}`, () => {
      impactSource = source.key;
      impactCase = row.id;
      section.replaceWith(impactMap(result));
      $("run-view").querySelector(".impact-cases [aria-pressed=true]").focus();
    }, "impact-node");
    item.setAttribute("aria-pressed", String(row.id === selected.id));
    cases.append(item);
  }
  const observed = selected ? affectedObservations(selected.diff) : [];
  const effects = append(el("div", undefined, "impact-column impact-effects"), el("h3", "Observed differences"));
  for (const item of observed) effects.append(el("div", item.label, "impact-node impact-alert"));
  const graph = append(el("div", undefined, "impact-graph"),
    el("div", undefined, "impact-scan"),
    append(el("div", undefined, "impact-column impact-root"),
      el("h3", "Routine"), el("div", result.routine.name, "impact-node impact-origin")),
    cases, effects);
  const why = selected
    ? append(el("aside", undefined, "impact-detail stack"), el("h3", selected.purpose),
      textPair("Executed input", JSON.stringify(selected.args)),
      ...observed.map((item) => disclosure(item.label,
        append(el("div", undefined, "two impact-compare"),
          append(el("div"), el("strong", "Expected"), json(item.expected === undefined ? "No table change" : item.expected)),
          append(el("div"), el("strong", "Actual"), json(item.actual === undefined ? "No table change" : item.actual))))),
      disclosure(`${source.label} Python`, el("pre", source.code, "json")))
    : el("p", "No mismatches were recorded for this candidate.", "impact-empty");
  if (selected) {
    why.querySelector("details")?.setAttribute("open", "");
    display.append(graph, why);
  } else {
    display.append(why);
  }
  section.append(el("p", "The map follows differences observed in fixture runs. Production service dependencies are outside this view.", "impact-caption"));
  return section;
}

function evidence(result) {
  const settings = el("select");
  settings.setAttribute("aria-label", "Filter tests");
  for (const [value, label] of [["all", "All tests"], ["A", "Set A · characterization"], ["B", "Set B · held out"], ["failed", "Failures"], ["baseline", "Baseline"]]) {
    const item = el("option", label);
    item.value = value;
    settings.append(item);
  }
  settings.value = caseFilter;
  settings.addEventListener("change", () => { caseFilter = settings.value; renderRun(); $("run-view").querySelector("select")?.focus(); });
  const rows = (caseFilter === "baseline" ? result.baseline_tests : result.tests).filter((row) => {
    if (caseFilter === "failed") return !row.passed;
    if (caseFilter === "A" || caseFilter === "B") return row.group === caseFilter;
    return true;
  });
  const tablePanel = append(el("section", undefined, "panel"),
    append(el("div", undefined, "toolbar"), el("h2", "Executed cases"), settings),
    rows.length ? table(["Case", "Purpose", "Result", "Observation"], rows.map((row) => [
      row.id, row.purpose, mark(row.passed ? "Pass" : "Fail", row.passed ? "pass" : "fail"),
      disclosure(row.passed ? "Inspect" : "View differences", json({
        input: row.args, expected: row.expected, actual: row.actual, ...(row.passed ? {} : { differences: row.diff }),
      })),
    ])) : el("p", "No cases match this filter.", "muted"));
  const coverage = result.coverage;
  const coveragePanel = panel("Branch coverage", el("p", coverage.method, "subtitle"));
  if (coverage.total !== null) {
    coveragePanel.append(textPair("Reached markers", coverage.exercised.join(", ") || "None"),
      textPair("Uncovered markers", coverage.uncovered.join(", ") || "None"));
  }
  if (coverage.test_purposes?.length) coveragePanel.append(textPair("Generated branch labels", coverage.test_purposes.join(", ")));
  const mutation = result.mutation;
  const mutationPanel = panel("Mutation checks", el("p", mutation?.method || "No mutation results for this revision.", "subtitle"));
  if (mutation?.total) mutationPanel.append(table(["Line", "Change", "Result"], mutation.mutants.map((item) => [
    item.line, item.change, item.killed_by ? `Killed by ${item.killed_by}` : "Survived",
  ])));
  return append(el("div", undefined, "stack"), tablePanel, append(el("div", undefined, "two"), coveragePanel, mutationPanel));
}

function modelTable(calls) {
  return table(["Feature", "Model", "Attempt", "Status", "Tokens in / out", "Time"], calls.map((call) => [
    call.stage, call.model, call.attempt, call.error || call.status,
    `${call.input_tokens ?? "—"} / ${call.output_tokens ?? "—"}`, `${call.elapsed_ms} ms`,
  ]));
}

function attempts(result) {
  return append(el("div", undefined, "stack"),
    panel("Translation and repair", table(["Attempt", "Origin", "Set A", "Details"], result.attempts.map((item) => [
      item.number, item.origin, `${item.parity.passed}/${item.parity.total}`,
      disclosure("Inspect attempt", json({ changes: item.changes, failures: item.failures, repair_error: item.repair_error }),
        el("pre", item.code, "json")),
    ]))),
    panel("Baseline", el("p", result.baseline.origin, "subtitle"),
      disclosure("Inspect baseline Python", el("pre", result.baseline.code, "json"))),
    panel("Gemini activity", result.model_calls.length ? modelTable(result.model_calls)
      : el("p", "No Gemini calls were made for this authored demo.", "subtitle")));
}

function review(result) {
  const decisions = result.review.filter((item) => item.revision === result.revision);
  const decision = decisions.filter((item) => item.action !== "edit").at(-1);
  const accepted = decision?.action === "accept";
  const flags = el("div");
  const requiredChecks = [];
  for (const flag of result.flags) {
    const label = append(el("div", undefined, "flag"), el("small", flag.source));
    if (flag.required) {
      const check = el("input");
      check.type = "checkbox";
      check.value = flag.id;
      check.checked = !!decision?.acknowledgments.includes(flag.id);
      label.append(append(el("label", undefined, "check"), check, `Acknowledge: ${flag.text}`));
      requiredChecks.push(check);
    } else {
      label.append(el("p", flag.text));
    }
    flags.append(label);
  }
  if (!result.flags.length) flags.append(el("p", "No risk flags for this revision.", "subtitle"));
  const actor = el("input");
  actor.maxLength = 120;
  actor.placeholder = "Reviewer name";
  const note = el("textarea");
  note.rows = 2;
  note.maxLength = 1000;
  const code = el("textarea");
  code.rows = 14;
  code.spellcheck = false;
  code.value = result.candidate.code;
  const send = (action) => sendReview({
    action, revision: result.revision, note: note.value, actor: actor.value,
    acknowledgments: requiredChecks.filter((item) => item.checked).map((item) => item.value),
    ...(action === "edit" ? { code: code.value } : {}),
  });
  const accept = button("Accept revision", () => send("accept"), "primary");
  const updateAccept = () => {
    accept.disabled = !result.tests.some((item) => item.group === "B")
      || !result.tests.every((item) => item.passed) || !requiredChecks.every((item) => item.checked);
  };
  for (const check of requiredChecks) check.addEventListener("change", updateAccept);
  updateAccept();
  const current = panel("Review decision",
    el("p", decision ? (accepted ? "Current revision accepted." : "Current revision rejected.") : "Awaiting review.", "subtitle"),
    flags);
  if (result.review_notes.length) current.append(disclosure("Gemini reviewer notes", ...result.review_notes.map((item) => el("p", item))));
  if (result.review_notes_error) current.append(el("p", result.review_notes_error, "subtitle"));
  if (result.fixture.release) {
    const {owner, ticket} = result.fixture.release;
    current.append(el("p", `${ticket} · Migration owner: ${owner}`, "subtitle"));
  }
  current.append(append(el("label"), "Reviewer", actor), append(el("label"), "Decision note", note),
    append(el("div", undefined, "actions"), accept, button("Reject revision", () => send("reject"), "danger")));
  if (accepted) {
    const exports = el("div", undefined, "actions");
    for (const [format, label] of [["md", "Download Markdown bundle"], ["pdf", "Download PDF bundle"]]) {
      const link = el("a", label, "button");
      link.href = `/api/runs/${record.id}/export?format=${format}`;
      exports.append(link);
    }
    current.append(exports);
  }
  const history = result.review.length ? table(["Time", "Revision", "Decision", "Reviewer", "Note"], result.review.map((item) => [
    new Date(item.time).toLocaleString(), item.revision, item.action, item.actor || "—", item.note || "—",
  ])) : el("p", "No decisions recorded.", "subtitle");
  return append(el("div", undefined, "stack"), current,
    panel("Edit Python", disclosure("Open editor", append(el("label"), "Candidate Python", code),
      append(el("div", undefined, "actions"), button("Save and rerun tests", () => send("edit"), "primary")))),
    panel("Review history", history));
}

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
      renderRun();
      if (next.state === "editing") pollTimer = setTimeout(() => refreshRun(id, token), 900);
    }
  } catch (error) {
    if (token === version) setNotice(error.message);
  } finally {
    busy = false;
  }
}

for (const id of ["new", "migration-nav", "overview-new"]) {
  $(id).addEventListener("click", () => showSetup(true));
}
$("overview-nav").addEventListener("click", () => showOverview(true));
$("samples-tab").addEventListener("click", () => setSource("sample"));
$("upload-tab").addEventListener("click", () => setSource("upload"));
$("mode").addEventListener("change", modeHelp);
for (const target of ["source", "schema", "seed"]) {
  $(`${target}-file`).addEventListener("change", async (event) => {
    const file = event.target.files[0];
    if (!file) return;
    try {
      if (file.size > 120000) throw new Error("The SQL file exceeds 120 KB.");
      $(target).value = await file.text();
      setNotice();
    } catch (error) {
      setNotice(error.message);
    }
  });
}

$("create").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (busy) return;
  busy = true;
  modeHelp();
  setNotice();
  try {
    const payload = { mode: $("mode").value, mutations: $("mutations").checked,
      owner: $("owner").value, change_ticket: $("change-ticket").value };
    const extra = $("inputs").value.trim();
    if (extra) {
      payload.tests = JSON.parse(extra);
      if (!Array.isArray(payload.tests)) throw new Error("Test inputs must be a JSON array.");
    }
    if (sourceMode === "sample") {
      payload.sample_id = document.querySelector('input[name="sample"]:checked')?.value;
    } else {
      Object.assign(payload, {
        title: $("title").value, source: $("source").value, schema_sql: $("schema").value,
        seed: $("seed").value, ordered: $("ordered").checked,
      });
    }
    const created = await api("/api/runs", { method: "POST", body: JSON.stringify(payload) });
    await selectRun(created.id);
    $("main").focus();
  } catch (error) {
    setNotice(error.message);
  } finally {
    busy = false;
    modeHelp();
  }
});

async function initialize() {
  config = await api("/api/config");
  for (const [index, sample] of config.samples.entries()) {
    const radio = el("input");
    radio.type = "radio";
    radio.name = "sample";
    radio.value = sample.id;
    radio.checked = index === 0;
    $("sample-grid").append(append(el("label", undefined, "sample"), radio,
      append(el("span", undefined, "sample-title"), sample.name, mark(sample.tier)),
      el("p", sample.description)));
  }
  modeHelp();
  const params = new URLSearchParams(window.location.search);
  const run = params.get("run");
  if (run && /^[0-9a-f]{32}$/.test(run)) {
    await selectRun(run);
  } else if (params.get("new") === "gemini") {
    showSetup();
    $("mode").value = "gemini";
    modeHelp();
  } else {
    showOverview();
  }
}

initialize().catch((error) => setNotice(error.message));
