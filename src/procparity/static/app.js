import { affectedObservations } from "./impact.js";

const $ = (id) => document.getElementById(id);
const el = (tag, text, className) => {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = text;
  if (className) node.className = className;
  return node;
};
const append = (parent, ...children) => { parent.append(...children.filter((child) => child !== null && child !== undefined && child !== false)); return parent; };

/* ---------- icons (simple 24px strokes) ---------- */
const ICONS = {
  list: "M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01",
  plus: "M12 5v14M5 12h14",
  play: "M7 4.5v15l12-7.5z",
  book: "M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2zM4 5v16M8 7h7",
  search: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM20 20l-4-4",
  filter: "M4 5h16l-6 7.5V19l-4 1.5v-8z",
  refresh: "M20 11a8 8 0 1 0-2.3 5.7M20 4v7h-7",
  repo: "M6 3h11a1 1 0 0 1 1 1v14H7a2 2 0 0 0-2 2V4a1 1 0 0 1 1-1zM5 20a2 2 0 0 0 2 2h11v-4M9 7h5",
  info: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 11v5.5M12 7.5h.01",
  check: "M5 12.5l4.5 4.5L19 7.5",
  checkCircle: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM8 12.5l3 3 5-6",
  xCircle: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM9 9l6 6M15 9l-6 6",
  alert: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7.5v5.5M12 16.5h.01",
  clock: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3 2",
  circle: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z",
  chevron: "M9 6l6 6-6 6",
  close: "M6 6l12 12M18 6L6 18",
  code: "M8 8l-4 4 4 4M16 8l4 4-4 4M13.5 5l-3 14",
  flask: "M9 3h6M10 3v6L5 19a1.5 1.5 0 0 0 1.3 2h11.4A1.5 1.5 0 0 0 19 19l-5-10V3",
  diff: "M6 3v12M6 15a3 3 0 1 0 0 6 3 3 0 0 0 0-6zM18 21V9M18 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
  history: "M3 12a9 9 0 1 0 3-6.7L3 8M3 3v5h5M12 7v5l3 2",
  gavel: "M14 4l6 6M11 7l6 6M8 10l5 5-8 8-5-5zM13 3l8 8",
  sparkle: "M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z",
  download: "M12 4v12M6 11l6 6 6-6M5 20h14",
  database: "M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3zM4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3",
  layers: "M12 3l9 5-9 5-9-5zM3 13l9 5 9-5",
  arrowIn: "M4 12h12M11 7l5 5-5 5M20 5v14",
  copy: "M9 9h10v10H9zM5 15V5h10",
  dockLeft: "M3 4h18v16H3zM9 4v16",
  chart: "M4 20V11M10 20V5M16 20v-6M21 20H3",
  sun: "M12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4",
  moon: "M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z",
  dockRight: "M3 4h18v16H3zM15 4v16",
  user: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21a8 8 0 0 1 16 0",
  shield: "M12 3l8 3v6c0 4.5-3.4 8.2-8 9-4.6-.8-8-4.5-8-9V6zM8.5 12l2.5 2.5 4.5-5",
  bug: "M8 9h8v6a4 4 0 0 1-8 0zM12 9V5M9 5l1.5 2M15 5l-1.5 2M4 12h4M16 12h4M5 18l3-2M19 18l-3-2",
};
/* Solid marks drawn in their own grid; the GitHub mark is GitHub's own logo, used to point at GitHub. */
const FILLED_ICONS = { github: { box: "0 0 16 16", d: "M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z" } };

function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const filled = FILLED_ICONS[name];
  svg.setAttribute("viewBox", filled ? filled.box : "0 0 24 24");
  svg.setAttribute("class", filled ? "icon filled" : "icon");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  path.setAttribute("d", filled ? filled.d : ICONS[name] || ICONS.circle);
  svg.append(path);
  return svg;
}
const STATE_ICON = { same: "checkCircle", differ: "xCircle", wait: "alert", plain: "clock" };

/* ---------- state ---------- */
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
let compareKey = "";
let onlyChanges = true;
let runs = [];
let page = "overview";
let runFilter = "all";
let restoring = false;
const runDetails = new Map();
const lastState = new Map();

const STEPS = [
  ["code", "Code", "code"],
  ["tests", "Tests", "flask"],
  ["differences", "Differences", "diff"],
  ["attempts", "How it got here", "history"],
  ["decision", "Decision", "gavel"],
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
  const box = $("notice");
  box.replaceChildren();
  if (message) box.append(icon("alert"), el("span", message));
  box.hidden = !message;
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

function button(text, click, className = "button", iconName) {
  const item = el("button", undefined, className);
  item.type = "button";
  if (iconName) item.append(icon(iconName));
  if (text) item.append(text);
  item.addEventListener("click", click);
  return item;
}

function chip(text, kind, iconName = STATE_ICON[kind]) { return append(el("span", undefined, `chip ${kind}`), iconName ? icon(iconName) : null, text); }
function state(text, kind) { return append(el("span", undefined, `state ${kind}`), icon(STATE_ICON[kind]), text); }
function plural(count, word, many = `${word}s`) { return `${count} ${count === 1 ? word : many}`; }
function spaced(node, top = 12) { node.style.marginTop = `${top}px`; return node; }

function when(iso) {
  if (!iso) return "";
  const seconds = (Date.now() - new Date(iso).getTime()) / 1000;
  if (seconds < 60) return "just now";
  if (seconds < 3600) return `${Math.round(seconds / 60)} min ago`;
  if (seconds < 86400) return `${Math.round(seconds / 3600)} h ago`;
  return new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short" });
}

// Relative time with the exact time on hover, kept fresh by the minute tick below.
function stamp(iso) {
  const node = el("time", when(iso));
  if (!iso) return node;
  node.dateTime = iso;
  node.dataset.rel = "";
  node.title = new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
  return node;
}

function table(headings, rows, className = "") {
  const head = el("tr");
  for (const heading of headings) { const cell = heading instanceof Node ? append(el("th"), heading) : el("th", heading); cell.scope = "col"; head.append(cell); }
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

/* ---------- syntax colouring (one line at a time, built from DOM nodes) ---------- */

const KEYWORDS = {
  sql: new Set(("select from where insert into values update set delete create or replace function procedure returns return table as begin end if then else elsif loop "
    + "for foreach while exit continue declare language plpgsql and not null is in exists case when join left right inner outer on group by order having limit offset "
    + "raise exception notice perform strict numeric integer int bigint smallint text varchar char boolean date timestamp interval serial default primary key references "
    + "constraint check unique true false distinct union all returning found new old record setof void cascade").split(" ")),
  py: new Set(("def return if elif else for while in not and or is None True False import from as with try except finally raise class pass break continue lambda yield "
    + "global nonlocal assert del async await").split(" ")),
};
const TOKENS = {
  sql: /(--.*$)|('(?:[^']|'')*'?)|(\b\d+(?:\.\d+)?\b)|([A-Za-z_][A-Za-z0-9_$]*)/g,
  py: /(#.*$)|("(?:[^"\\]|\\.)*"?|'(?:[^'\\]|\\.)*'?)|(\b\d+(?:\.\d+)?\b)|([A-Za-z_][A-Za-z0-9_]*)/g,
};

function highlight(line, lang) {
  const out = document.createDocumentFragment();
  const pattern = TOKENS[lang];
  if (!pattern) { out.append(line); return out; }
  pattern.lastIndex = 0;
  let at = 0;
  for (let match = pattern.exec(line); match; match = pattern.exec(line)) {
    const [text, comment, string, number, word] = match;
    let kind = comment ? "c" : string ? "s" : number ? "n" : "";
    if (word) {
      if (KEYWORDS[lang].has(lang === "sql" ? word.toLowerCase() : word)) kind = "k";
      else if (/^\s*\(/.test(line.slice(match.index + text.length))) kind = "f";
    }
    if (!kind) continue;
    if (match.index > at) out.append(line.slice(at, match.index));
    out.append(el("span", text, `tok-${kind}`));
    at = match.index + text.length;
  }
  if (at < line.length) out.append(line.slice(at));
  return out;
}

/* ---------- side-by-side line diff ---------- */

function lineDiff(before, after) {
  const a = before.trimEnd().split("\n").map((line) => line.trimEnd());
  const b = after.trimEnd().split("\n").map((line) => line.trimEnd());
  const n = a.length; const m = b.length;
  const lcs = Array.from({ length: n + 1 }, () => new Uint32Array(m + 1));
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) lcs[i][j] = a[i] === b[j] ? lcs[i + 1][j + 1] + 1 : Math.max(lcs[i + 1][j], lcs[i][j + 1]);
  // Rows pair removed lines with added lines, as in a side-by-side review.
  const rows = []; let dels = []; let adds = [];
  const flush = () => {
    for (let k = 0; k < Math.max(dels.length, adds.length); k++) rows.push({ changed: true, left: dels[k] ?? null, right: adds[k] ?? null });
    dels = []; adds = [];
  };
  let i = 0; let j = 0;
  while (i < n || j < m) {
    if (i < n && j < m && a[i] === b[j]) { flush(); rows.push({ changed: false, left: i++, right: j++ }); }
    else if (j >= m || (i < n && lcs[i + 1][j] >= lcs[i][j + 1])) dels.push(i++);
    else adds.push(j++);
  }
  flush();
  return { a, b, rows, added: rows.filter((row) => row.changed && row.right !== null).length, removed: rows.filter((row) => row.changed && row.left !== null).length };
}

function diffView(before, after, labels, onlyChanges, filename = "routine.py") {
  const { a, b, rows, added, removed } = lineDiff(before, after);
  const context = 3;
  const near = rows.map(() => !onlyChanges);
  if (onlyChanges) rows.forEach((row, index) => { if (row.changed) for (let k = Math.max(0, index - context); k <= Math.min(rows.length - 1, index + context); k++) near[k] = true; });

  const grid = el("div", undefined, "sxs");
  grid.setAttribute("role", "table");
  grid.setAttribute("aria-label", `${labels[0]} compared with ${labels[1]}`);
  const side = (index, lines, sign, kind) => {
    if (index === null) return [el("span", "", "ln blank"), el("span", "", "mk blank"), el("span", "", "cd blank")];
    const code = el("span", undefined, `cd ${kind}`);
    code.append(highlight(lines[index], "py"));
    return [el("span", String(index + 1), `ln ${kind}`), el("span", kind ? sign : "", `mk ${kind}`), code];
  };
  let hidden = 0;
  const gap = () => { if (hidden) grid.append(el("div", `${plural(hidden, "unchanged line")} hidden`, "sxs-gap")); hidden = 0; };
  rows.forEach((row, index) => {
    if (!near[index]) { hidden++; return; }
    if (onlyChanges && (index === 0 || !near[index - 1])) {
      gap();
      // Hunk header in the familiar @@ -start,count +start,count @@ form.
      let end = index; while (end + 1 < rows.length && near[end + 1]) end++;
      const span = rows.slice(index, end + 1);
      const lefts = span.map((r) => r.left).filter((v) => v !== null);
      const rights = span.map((r) => r.right).filter((v) => v !== null);
      grid.append(el("div", `@@ -${(lefts[0] ?? 0) + 1},${lefts.length} +${(rights[0] ?? 0) + 1},${rights.length} @@`, "sxs-hunk"));
    }
    const line = el("div", undefined, "sxs-row");
    line.setAttribute("role", "row");
    line.append(...side(row.left, a, "−", row.changed ? "del" : ""), ...side(row.right, b, "+", row.changed ? "add" : ""));
    grid.append(line);
  });
  gap();
  const copy = button("Copy", async () => {
    try { await navigator.clipboard.writeText(after); notify({ kind: "same", title: "Copied", text: `${labels[1]} is on your clipboard.` }); }
    catch { notify({ kind: "differ", title: "Could not copy", text: "Your browser blocked clipboard access. Select the code and copy it instead." }); }
  }, "button small");
  copy.prepend(icon("copy"));
  const summary = append(el("div", undefined, "file-bar"),
    append(el("span", undefined, "file-name"), el("span", "py", "lang"), el("code", filename)),
    append(el("span", undefined, "sxs-count"), el("span", `−${removed}`, "minus"), el("span", `+${added}`, "plus")),
    added || removed ? null : el("span", "No lines changed", "hint"), copy);
  const head = append(el("div", undefined, "sxs-head"), el("span", labels[0]), el("span", labels[1]));
  return append(el("div", undefined, "sxs-wrap"), summary, append(el("div", undefined, "sxs-scroll"), head, grid));
}

function toggle(label, on, change) {
  const item = button("", () => change(!on), "switch");
  item.setAttribute("role", "switch");
  item.setAttribute("aria-checked", String(on));
  return append(item, el("span", undefined, "switch-track"), label);
}

/** A pre block whose "+ " and "− " lines are tinted green and red. */
function changeLines(text) {
  const pre = el("pre");
  for (const line of text.split("\n")) pre.append(el("span", line, line.startsWith("+ ") ? "line-add" : line.startsWith("− ") ? "line-del" : ""), "\n");
  return pre;
}

const cellText = (value) => (value === null ? "NULL" : typeof value === "object" ? JSON.stringify(value) : String(value));
const rowText = (row) => (Array.isArray(row) ? row.map(cellText).join(", ") : cellText(row));
const isRows = (value) => Array.isArray(value) && value.every(Array.isArray);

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
  if (/human|edit/i.test(origin)) return "Edited by a reviewer";
  if (/gemini/i.test(origin)) return "Written by Gemini";
  return "Prepared for the demo";
}

/* ---------- notifications ---------- */

function notify({ kind = "info", title, text, where, actionLabel, action, sticky = false }) {
  const glyphs = { same: "check", differ: "close", wait: "alert", info: "sparkle" };
  const toast = el("div", undefined, `toast ${kind}`);
  toast.setAttribute("role", kind === "differ" ? "alert" : "status");
  const close = () => toast.remove();
  const actions = el("div", undefined, "toast-actions");
  const go = action ? button(actionLabel || "Open", () => { close(); action(); }, "button small") : null;
  const dismiss = button("", close, "round quiet", "close");
  dismiss.setAttribute("aria-label", "Dismiss notification");
  dismiss.title = "Dismiss";
  actions.append(dismiss);
  const body = append(el("div"), el("strong", title), text ? el("p", text) : null);
  if (where) body.append(append(el("p", undefined, "where"), el("span", "Fix it in: "), el("b", where)));
  if (go) body.append(go);
  append(toast, append(el("span", undefined, "glyph"), icon(glyphs[kind] || "sparkle")), body, actions);
  $("toasts").append(toast);
  while ($("toasts").children.length > 3) $("toasts").firstElementChild.remove();
  if (!sticky) setTimeout(close, 7000);
}

/** Bring a control into view, open any folded section around it, focus it and mark it until it changes. */
function focusField(field) {
  for (let node = field.closest("details"); node; node = node.parentElement?.closest("details")) node.open = true;
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  field.scrollIntoView({ block: "center", behavior: reduce ? "auto" : "smooth" });
  field.focus({ preventScroll: true });
  field.classList.add("needs");
  const clear = () => field.classList.remove("needs");
  field.addEventListener("input", clear, { once: true });
  field.addEventListener("change", clear, { once: true });
}

/** An error that says what went wrong, where to fix it, and a button that goes there. */
function fixIt({ title, text, field, where, actionLabel = "Take me there", action }) {
  setNotice();
  notify({ kind: "differ", title, text, where, sticky: true,
    ...(field || action ? { actionLabel, action: action || (() => focusField(field)) } : {}) });
}

const REVIEWER_KEY = "procparity.reviewer";
const rememberedName = () => { try { return localStorage.getItem(REVIEWER_KEY) || ""; } catch { return ""; } };
const rememberName = (name) => { try { if (name.trim()) localStorage.setItem(REVIEWER_KEY, name.trim()); } catch { /* private mode */ } };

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
  const detail = runDetails.get(run.id);
  if (detail) {
    if (detail.decision?.action === "accept") return ["Accepted", "same"];
    if (detail.decision?.action === "reject") return ["Rejected", "differ"];
    return [detail.word, detail.kind];
  }
  if (run.state === "failed") return ["Run failed", "differ"];
  if (run.state !== "complete") return ["Running", "wait"];
  const known = { accepted: ["Accepted", "same"], rejected: ["Rejected", "differ"], differs: ["Differs", "differ"], undecided: ["Matches", "same"] }[run.status];
  return known || ["Finished", "plain"];
}

/* ---------- the test strip ---------- */

function tape(result, { mini = false, onPick } = {}) {
  const wrap = el("div", undefined, `tape${mini ? " mini" : ""}`);
  for (const [group, label] of [["A", "Used while the Python was written"], ["B", "Kept back until the end"]]) {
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
    wrap.append(append(el("div", undefined, "tape-group"), mini ? null : el("span", `${label}: ${rows.filter((r) => r.passed).length} of ${rows.length} same`, "tape-label"), cells));
  }
  return wrap;
}

/* ---------- navigation ---------- */

function crumbs(...items) {
  const nav = $("crumbs");
  nav.replaceChildren();
  items.forEach((item, index) => {
    if (index) nav.append(icon("chevron"));
    if (typeof item === "string") { const span = el("span", item); if (index === items.length - 1) span.setAttribute("aria-current", "page"); nav.append(span); }
    else nav.append(button(item[0], item[1], ""));
  });
}

function workspacePage(next) {
  page = next;
  if (next !== "repos") leaveRepo();
  for (const id of ["setup", "overview", "run-view", "insights", "repos"]) $(id).hidden = id !== next;
  for (const [id, active] of [["overview-nav", next === "overview"], ["migration-nav", next === "setup"], ["insights-nav", next === "insights"], ["repos-nav", next === "repos"]]) {
    if (active) $(id).setAttribute("aria-current", "page"); else $(id).removeAttribute("aria-current");
  }
}

const TITLE = "ProcParity";
function stepFrom(value) { return value === "impact" ? "differences" : STEPS.some(([key]) => key === value) ? value : undefined; }

// Push a history entry so Back and Forward move between pages, runs and steps.
function route(url) {
  if (restoring || location.pathname + location.search === url) return;
  history.pushState(null, "", url);
}

function leaveRun() { clearTimeout(pollTimer); version++; selected = null; record = null; }

function showOverview(focus = false) {
  leaveRun(); workspacePage("overview"); setNotice();
  crumbs("All runs");
  document.title = `All runs · ${TITLE}`;
  route("/");
  if (focus) $("main").focus();
  refreshList().catch((error) => setNotice(error.message));
}

function showSetup(focus = false) {
  leaveRun(); workspacePage("setup"); setNotice();
  crumbs(["All runs", () => showOverview(true)], "New check");
  document.title = `New check · ${TITLE}`;
  route(location.search.startsWith("?new=") ? location.pathname + location.search : "/?new=1");
  if (focus) $("main").focus();
  refreshList().catch((error) => setNotice(error.message));
}

async function refreshList() {
  runs = await api("/api/runs");
  $("run-count").textContent = runs.length || "";
  renderRunLinks();
  if (page === "overview") renderOverview();
}

const RUN_FILTERS = [
  ["all", "All", "Every run"],
  ["same", "Matches", "Python matched the SQL, or the change was accepted"],
  ["differ", "Problems", "Differences, failed runs and rejected changes"],
  ["wait", "Running", "Runs still in progress"],
];

function renderRunFilter() {
  const counts = { all: runs.length, same: 0, differ: 0, wait: 0 };
  for (const run of runs) { const kind = runStatus(run)[1]; if (kind in counts) counts[kind] += 1; }
  if (runFilter !== "all" && !counts[runFilter]) runFilter = "all";
  $("run-filter").replaceChildren(...RUN_FILTERS.map(([key, label, hint]) => {
    const item = button(label, () => { runFilter = key; renderRunLinks(); }, `filter-chip ${key}`);
    item.title = hint;
    item.setAttribute("aria-pressed", String(runFilter === key));
    item.append(el("span", String(counts[key]), "filter-count"));
    if (key !== "all" && !counts[key]) item.disabled = true;
    return item;
  }));
}

/* GitHub-style search: free text plus qualifiers such as reviewer:rohith or is:accepted. */
const QUALIFIERS = {
  owner: ["owner", "owner"], assignee: ["owner", "owner"], reviewer: ["reviewer", "reviewer"], ticket: ["ticket", "ticket"],
  "decided-by": ["decider", "decided by"], repo: ["repo", "repository"], is: ["status", "status"], mode: ["mode", "mode"], assigned: ["assigned", "assigned to"], id: ["ref", "ID"],
};
const STATUS_WORDS = { accepted: ["accepted"], rejected: ["rejected"], undecided: ["undecided", "differs"], differs: ["differs"], failed: ["failed"], running: ["running"] };

function parseQuery(text) {
  const terms = [], filters = [];
  for (const match of text.matchAll(/([a-z-]+):(?:"([^"]*)"|(\S+))|"([^"]*)"|(\S+)/gi)) {
    const [, key, quoted, bare, phrase, word] = match;
    if (key && QUALIFIERS[key.toLowerCase()]) filters.push([QUALIFIERS[key.toLowerCase()][0], (quoted ?? bare).toLowerCase(), key.toLowerCase()]);
    else terms.push((phrase ?? word ?? match[0]).replace(/^#/, "").toLowerCase());
  }
  return { terms, filters };
}

const runFields = (run) => ({
  title: run.title, ref: run.ref || run.id.slice(0, 7), owner: run.owner || "", ticket: run.ticket || "", reviewer: run.reviewer || "",
  decider: run.decision?.actor || runDetails.get(run.id)?.decision?.actor || "", mode: run.mode === "demo" ? "prepared demo" : "gemini",
  repo: run.repo || "",
  status: runStatus(run)[0] === "Accepted" ? "accepted" : runStatus(run)[0] === "Rejected" ? "rejected" : run.status || "",
});

function runMatches(run, { terms, filters }) {
  const fields = runFields(run);
  const hay = Object.values(fields).join(" ").toLowerCase();
  if (!terms.every((term) => hay.includes(term))) return false;
  return filters.every(([field, value]) => {
    if (field === "status") return (STATUS_WORDS[value] || [value]).includes(fields.status);
    if (field === "assigned") { const me = value === "me" ? rememberedName().toLowerCase() : value; return !!me && fields.reviewer.toLowerCase() === me; }
    if (field === "ref") return fields.ref.startsWith(value.replace(/^#/, ""));
    return fields[field].toLowerCase().includes(value);
  });
}

function describeQuery({ terms, filters }) {
  const parts = filters.map(([field, value, key]) => `${QUALIFIERS[key][1]} is ${value === "me" && field === "assigned" ? "you" : `“${value}”`}`);
  if (terms.length) parts.push(`matching “${terms.join(" ")}”`);
  return parts.join(", ");
}

/** Put one qualifier in the search box (replacing any earlier value for it), or remove it when value is empty. */
function setQualifier(key, value) {
  const box = $("run-search");
  const kept = box.value.replace(new RegExp(`(^|\\s)${key}:(?:"[^"]*"|\\S+)`, "gi"), " ").replace(/\s+/g, " ").trim();
  const token = value ? `${key}:${/\s/.test(value) ? `"${value}"` : value}` : "";
  box.value = [kept, token].filter(Boolean).join(" ");
  renderRunLinks();
}

function distinct(field) {
  return [...new Map(runs.map((run) => runFields(run)[field]).filter(Boolean).map((value) => [value.toLowerCase(), value])).values()].sort((a, b) => a.localeCompare(b));
}

function renderPeopleFilters() {
  const query = parseQuery($("run-search").value);
  const current = (key) => query.filters.find(([, , name]) => name === key)?.[1] || "";
  const mine = rememberedName();
  const assigned = mine ? runs.filter((run) => (run.reviewer || "").toLowerCase() === mine.toLowerCase() && ["undecided", "differs"].includes(runFields(run).status)).length : 0;
  const meChip = button("Assigned to me", () => {
    if (!rememberedName()) {
      fixIt({ title: "Add your name first", text: "ProcParity finds your queue by the name you use when you review. Enter it on any run's Decision tab, or type assigned:<your name> in search.",
        field: $("run-search"), where: "Your runs › Find a run" });
      return;
    }
    setQualifier("assigned", current("assigned") ? "" : "me");
  }, "filter-chip mine");
  meChip.title = mine ? `Runs waiting for ${mine} to accept or reject` : "Runs assigned to you for review";
  meChip.setAttribute("aria-pressed", String(!!current("assigned")));
  meChip.append(el("span", String(assigned), "filter-count"));

  const panel = el("details", undefined, "people-filter");
  const active = ["owner", "reviewer", "ticket", "decided-by"].filter((key) => current(key)).length;
  append(panel, append(el("summary", undefined, "filter-chip"), icon("filter"), "Filters", active ? el("span", String(active), "filter-count") : null));
  const body = el("div", undefined, "people-body");
  for (const [key, field, label] of [["owner", "owner", "Owner"], ["reviewer", "reviewer", "Reviewer"], ["decided-by", "decider", "Decided by"], ["ticket", "ticket", "Ticket"]]) {
    const select = el("select"); select.setAttribute("aria-label", label);
    select.append(Object.assign(el("option", `Any ${label.toLowerCase()}`), { value: "" }));
    for (const value of distinct(field)) select.append(Object.assign(el("option", value), { value }));
    const value = current(key);
    select.value = [...select.options].find((option) => option.value.toLowerCase() === value)?.value || "";
    select.addEventListener("change", () => setQualifier(key, select.value));
    body.append(append(el("label", undefined, "field compact"), label, select));
  }
  body.append(el("p", "Or type in search: reviewer:rohith is:accepted ticket:MIG-247 mode:gemini, or a run ID.", "hint"),
    button("Clear search and filters", () => { $("run-search").value = ""; runFilter = "all"; renderRunLinks(); }, "link-button"));
  panel.append(body);
  panel.open = openPeople;
  panel.addEventListener("toggle", () => { openPeople = panel.open; });
  return [meChip, panel];
}
let openPeople = false;

function renderRunLinks() {
  renderRunFilter();
  $("run-filter").append(...renderPeopleFilters());
  const raw = $("run-search").value.trim();
  const query = parseQuery(raw);
  const shown = runs.filter((run) => runMatches(run, query) && (runFilter === "all" || runStatus(run)[1] === runFilter));
  const filterName = RUN_FILTERS.find(([key]) => key === runFilter)[1].toLowerCase();
  $("runs").replaceChildren();
  if (!runs.length) $("runs").append(el("p", "No runs yet. Start a check to see it here.", "empty-history"));
  else if (!shown.length) $("runs").append(el("p", raw ? `No ${runFilter === "all" ? "" : `${filterName} `}runs where ${describeQuery(query)}.` : `No ${filterName} runs.`, "empty-history"));
  for (const run of shown) {
    const [label, kind] = runStatus(run);
    const item = el("button", undefined, "run-link");
    item.type = "button";
    if (run.id === selected) item.setAttribute("aria-current", "true");
    item.addEventListener("click", () => selectRun(run.id));
    const who = run.reviewer ? ` · Review: ${run.reviewer}` : "";
    append(item, el("span", undefined, `dot ${kind}`), append(el("strong"), run.title, " ", refTag(run)),
      append(el("small"), `${label} · ${run.mode === "demo" ? "Prepared" : "Gemini"}${who} · `, stamp(run.created)));
    $("runs").append(item);
  }
}

/** The short run ID, shown like a commit hash. */
function refTag(run) {
  const ref = run.ref || run.id.slice(0, 7);
  const tag = el("code", ref, "run-ref");
  tag.title = `Run ID ${ref}. Search for it, or open /?run=${ref}`;
  return tag;
}

async function renderOverview() {
  const host = $("overview-grid");
  if (!runs.length) {
    host.replaceChildren(append(el("div", undefined, "empty-state"),
      el("strong", "No runs yet"),
      el("p", "Start with the Half-cent fee sample: its Python looks right but rounds differently from PostgreSQL.", "muted"),
      button("Start a new check", () => showSetup(true), "button primary", "plus")));
    return;
  }
  await Promise.all(runs.slice(0, 24).filter((run) => run.state === "complete" && !runDetails.has(run.id)).map(async (run) => {
    try { const full = await api(`/api/runs/${run.id}`); if (full.result) runDetails.set(run.id, { ...summarize(full.result), result: full.result }); } catch { /* shown as Finished */ }
  }));
  if (page !== "overview") return;
  renderRunLinks();
  host.replaceChildren(...[resultsGrid(runs.slice(0, 8)), board(runs.slice(0, 24))].filter(Boolean));
}

/** One row of squares per run, like a posture map: every test, same or different. */
function resultsGrid(list) {
  const rows = list.filter((run) => runDetails.has(run.id));
  if (!rows.length) return null;
  const grid = el("div", undefined, "posture");
  for (const run of rows) {
    const detail = runDetails.get(run.id);
    const same = detail.tests.filter((row) => row.passed).length;
    const name = button(run.title, () => selectRun(run.id), "posture-name");
    grid.append(name, tape(detail.result, { mini: true, onPick: (row) => { targetCase = row.id; selectRun(run.id, "tests"); } }),
      el("span", `${same}/${detail.tests.length}`, `posture-score ${detail.kind}`));
  }
  const legend = append(el("div", undefined, "tape-legend"), append(el("span"), el("i", undefined, "same"), "Same as the SQL"), append(el("span"), el("i", undefined, "differ"), "Different"), el("span", "Dashed line: tests kept back until the end"));
  legend.style.marginTop = "0";
  return append(el("section", undefined, "panel"), append(el("div", undefined, "panel-head"), el("h2", "Test results by run"), legend), grid);
}

const COLUMNS = [
  { key: "fix", title: "Needs a fix", note: "The Python gives a different result, or the run failed" },
  { key: "decide", title: "Ready to decide", note: "Results are in and nobody has decided yet" },
  { key: "running", title: "Running", note: "Checks still in progress" },
  { key: "done", title: "Decided", note: "Accepted or rejected by a reviewer" },
];

function columnFor(run) {
  const detail = runDetails.get(run.id);
  if (run.state === "failed") return "fix";
  if (!detail) return run.state === "complete" ? "decide" : "running";
  if (detail.decision) return "done";
  return detail.kind === "differ" ? "fix" : "decide";
}

function runCard(run) {
  const detail = runDetails.get(run.id);
  const [label, kind] = runStatus(run);
  const card = button("", () => selectRun(run.id), `run-card ${kind}`);
  const tags = el("div", undefined, "tags");
  tags.append(el("span", run.mode === "demo" ? "Prepared translation" : "Gemini", "tag"));
  if (detail) {
    const result = detail.result;
    const repairs = Math.max(0, result.attempts.length - 1);
    tags.append(el("span", repairs ? plural(repairs, "repair") : "No repairs", "tag"));
    tags.append(el("span", detail.unseen.length ? `${detail.unseen.length} kept back` : "None kept back", "tag"));
    if (result.coverage.total) tags.append(el("span", `Branches ${result.coverage.exercised.length}/${result.coverage.total}`, "tag"));
    if (result.mutation?.total) tags.append(el("span", `Bugs caught ${result.mutation.killed}/${result.mutation.total}`, "tag"));
  }
  const reason = detail ? (detail.decision ? `${label} by ${detail.decision.actor || "a reviewer"}. ${detail.text}` : detail.text)
    : run.state === "failed" ? (run.error || "The run stopped before results were recorded.") : "Running both versions on fresh databases.";
  return append(card,
    append(el("span", undefined, `pill ${kind}`), el("span", undefined, `dot ${kind}`), label),
    el("strong", run.title, "card-title"),
    el("span", reason, `reason ${kind}`),
    tags,
    append(el("span", undefined, "card-foot"), icon(run.mode === "demo" ? "code" : "sparkle"), refTag(run), run.reviewer ? el("span", `Review: ${run.reviewer}`, "card-who") : null, el("span", when(run.created), "faint")));
}

function board(list) {
  const wrap = el("div", undefined, "board");
  for (const column of COLUMNS) {
    const cards = list.filter((run) => columnFor(run) === column.key);
    if (column.key === "running" && !cards.length) continue;
    wrap.append(append(el("section", undefined, "column"),
      append(el("header"), append(el("div"), el("h2", column.title), el("p", column.note, "hint")), el("span", String(cards.length), "count")),
      cards.length ? append(el("div", undefined, "cards"), ...cards.map(runCard)) : el("p", "Nothing here.", "empty-column")));
  }
  return wrap;
}

async function selectRun(id, initialView) {
  clearTimeout(pollTimer);
  const token = ++version;
  selected = id; record = null;
  const params = new URLSearchParams(location.search);
  view = initialView || (params.get("run") === id && stepFrom(params.get("view"))) || "code";
  caseFilter = "all"; diffSource = ""; diffCase = ""; targetCase = ""; mapPick = -1; compareKey = "";
  setNotice();
  workspacePage("run-view");
  route(`/?run=${id}${view === "code" ? "" : `&view=${view}`}`);
  renderRunLinks();
  $("run-view").replaceChildren(el("p", "Loading run…", "muted"));
  await refreshRun(id, token);
}

async function refreshRun(id, token) {
  try {
    const next = await api(`/api/runs/${id}`);
    if (token !== version) return;
    const before = lastState.get(id);
    lastState.set(id, next.state);
    record = next;
    if (next.result) runDetails.set(id, { ...summarize(next.result), result: next.result });
    if (before && before !== next.state && ["complete", "failed"].includes(next.state)) announce(next);
    renderRun();
    await refreshList();
    if (token === version && ["queued", "running", "editing"].includes(next.state)) pollTimer = setTimeout(() => refreshRun(id, token), 1100);
  } catch (error) {
    if (token === version) setNotice(error.message);
  }
}

function announce(run) {
  if (run.state === "failed") { notify({ kind: "differ", title: `${run.title}: run failed`, text: run.error || "The run stopped before results were recorded.", sticky: true }); return; }
  const s = runDetails.get(run.id);
  if (!s) return;
  notify({
    kind: s.kind, title: `${run.title}: ${s.word}`, text: s.text,
    actionLabel: s.kind === "differ" ? "See what differs" : "Review and decide",
    action: () => go(s.kind === "differ" ? "differences" : "decision"),
  });
}

function go(next, focusSelector) {
  view = next;
  if (selected) route(`/?run=${selected}${next === "code" ? "" : `&view=${next}`}`);
  renderRun();
  const target = focusSelector ? $("run-view").querySelector(focusSelector) : $("run-view").querySelector(".steps [aria-current=step]");
  target?.focus();
}

/* ---------- insights: risk dashboard and audit log (ref: GitLab security dashboard, observability, audit events) ---------- */

let insightTab = "dashboard";
let insightRange = "all";
let insightData = null;
let auditAction = "all";
let auditQuery = "";
let auditPerson = "";
let auditTicket = "";

async function showInsights(tab = insightTab, focus = false) {
  leaveRun(); workspacePage("insights"); setNotice();
  insightTab = tab;
  const name = tab === "audit" ? "Audit log" : "Dashboard";
  crumbs(["All runs", () => showOverview(true)], "Insights", name);
  document.title = `${tab === "audit" ? "Audit log" : "Insights"} · ${TITLE}`;
  route(`/?page=insights${tab === "audit" ? "&tab=audit" : ""}`);
  if (!insightData) $("insights").replaceChildren(el("p", "Loading insights…", "muted"));
  try { insightData = await api("/api/insights"); }
  catch (error) { notify({ kind: "differ", title: "Could not load insights", text: error.message, where: "Insights", actionLabel: "Try again", action: () => showInsights(tab) }); return; }
  if (page !== "insights") return;
  renderInsights();
  if (focus) $("main").focus();
  refreshList().catch(() => {});
}

function hoursText(hours) {
  if (hours === null || hours === undefined) return "—";
  if (hours < 1 / 60) return "under a minute";
  if (hours < 1) return `${Math.round(hours * 60)} min`;
  if (hours < 48) return `${hours.toFixed(1)} h`;
  return `${Math.round(hours / 24)} days`;
}

function renderInsights() {
  const host = $("insights");
  const tabs = el("nav", undefined, "segmented insight-tabs");
  tabs.setAttribute("aria-label", "Insights views");
  for (const [key, label, iconName] of [["dashboard", "Dashboard", "chart"], ["audit", "Audit log", "history"]]) {
    const item = button(label, () => showInsights(key), "", iconName);
    if (key === insightTab) item.setAttribute("aria-current", "page");
    if (key === "audit") item.append(el("span", String(insightData.audit.length), "badge"));
    tabs.append(item);
  }
  const title = el("h1", "Insights"); title.id = "insights-title";
  host.replaceChildren(append(el("div", undefined, "insights-head"), title,
    el("p", `Across the ${plural(insightData.runs.length, "most recent run")}. Every number comes from what the runs recorded.`, "muted")), tabs,
    insightTab === "audit" ? auditView() : dashboardView());
}

function counterCard(kind, label, value, sub, hint) {
  const card = append(el("div", undefined, `counter ${kind}`), append(el("div", undefined, "counter-label"), el("span", undefined, `dot ${kind}`), label),
    el("strong", String(value)), el("small", sub));
  card.title = hint;
  return card;
}

function dashboardView() {
  const { counters: c, risk, routines } = insightData;
  const cards = append(el("div", undefined, "counters"),
    counterCard("same", "Caught before shipping", c.caught.items, `in ${plural(c.caught.runs, "run")}`, "Differences a one-shot translation would have shipped, which ProcParity's tests and repair loop caught"),
    counterCard("differ", "Open differences", c.differences.items, c.differences.runs ? `in ${plural(c.differences.runs, "run")}` : "none in the current revisions", "Tests where the current Python still gives a different result from the SQL"),
    counterCard("wait", "Warnings to confirm", c.warnings.items, `in ${plural(c.warnings.runs, "undecided run")}`, "Required warnings a reviewer must tick before accepting"),
    counterCard("wait", "Branches not reached", c.uncovered.items, `in ${plural(c.uncovered.runs, "run")}`, "SQL branches no test exercised"),
    counterCard("differ", "Planted bugs not caught", c.survived.items, `in ${plural(c.survived.runs, "run")}`, "Deliberate bugs that every test still passed: a sign the tests are too weak"),
    counterCard("plain", "Awaiting a decision", c.undecided.runs, `Median age: ${hoursText(c.undecided.median_hours)}`, "Runs with results that nobody has accepted or rejected yet"));
  return append(el("div", undefined, "stack"), cards,
    append(el("div", undefined, "insight-grid"), riskPanel(risk), parityPanel()),
    append(el("div", undefined, "insight-grid queue-grid"), readinessPanel(routines), queuePanel(insightData.reviewers || [])));
}

/** Undecided runs grouped by the person they are waiting for. */
function queuePanel(reviewers) {
  const rows = reviewers.map((item) => {
    const who = item.reviewer ? button(item.reviewer, () => { setQualifier("reviewer", item.reviewer); showOverview(true); }, "link-button") : el("span", "Not assigned", "faint");
    if (item.reviewer) who.title = `Show the runs waiting for ${item.reviewer}`;
    const oldest = button(hoursText(item.oldest_hours), () => selectRun(item.ids[0], "decision"), "link-button");
    oldest.title = "Open the oldest run in this queue";
    return [who, String(item.runs), oldest];
  });
  return append(el("section", undefined, "panel"), append(el("div", undefined, "panel-head"), el("h2", "Waiting for review"), el("span", "Undecided runs by reviewer", "hint")),
    rows.length ? table(["Reviewer", "Runs", "Oldest"], rows, "queue-table") : el("p", "Nobody has a run waiting. Every finished run has a decision.", "muted"));
}

function svgNode(tag, attrs = {}, text) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  if (text !== undefined) node.textContent = text;
  return node;
}

function riskPanel(risk) {
  const svg = svgNode("svg", { viewBox: "0 0 220 130", class: "gauge", role: "img", "aria-label": `Release risk ${risk.score} out of 100` });
  const r = 88; const cx = 110; const cy = 112; const length = Math.PI * r;
  const arc = `M${cx - r},${cy} A${r},${r} 0 0 1 ${cx + r},${cy}`;
  svg.append(svgNode("path", { d: arc, class: "gauge-track" }));
  let offset = 0;
  for (const [kind, count] of [["same", risk.ready], ["wait", risk.review], ["differ", risk.blocked]]) {
    if (!count || !risk.routines) continue;
    const part = length * count / risk.routines;
    svg.append(svgNode("path", { d: arc, class: `gauge-seg ${kind}`, "stroke-dasharray": `${Math.max(0, part - 3)} ${length}`, "stroke-dashoffset": String(-offset) }));
    offset += part;
  }
  const level = risk.score >= 67 ? "differ" : risk.score >= 34 ? "wait" : "same";
  svg.append(svgNode("text", { x: cx, y: cy - 18, class: `gauge-score ${level}` }, String(risk.score)));
  svg.append(svgNode("text", { x: cx, y: cy + 2, class: "gauge-label" }, risk.score >= 67 ? "High release risk" : risk.score >= 34 ? "Medium release risk" : "Low release risk"));
  const legend = append(el("ul", undefined, "gauge-legend"),
    append(el("li"), el("span", undefined, "dot same"), `${risk.ready} ready to ship`),
    append(el("li"), el("span", undefined, "dot wait"), `${risk.review} waiting for review`),
    append(el("li"), el("span", undefined, "dot differ"), `${risk.blocked} blocked`));
  return append(el("section", undefined, "panel"), el("h2", "Release risk"),
    el("p", `Latest run of each of the ${plural(risk.routines, "routine")}. Blocked counts fully, waiting for review counts half.`, "hint"), svg, legend);
}

function parityPanel() {
  const ranges = [["1d", "Last 24 hours", 24], ["7d", "Last 7 days", 168], ["30d", "Last 30 days", 720], ["all", "All time", Infinity]];
  const hours = ranges.find(([key]) => key === insightRange)[2];
  const cutoff = Date.now() - hours * 3600e3;
  const runsShown = insightData.runs.filter((run) => run.tests && new Date(run.created).getTime() >= cutoff).sort((a, b) => a.created.localeCompare(b.created));
  const chooser = el("select"); chooser.setAttribute("aria-label", "Time range"); chooser.style.width = "auto";
  for (const [key, label] of ranges) { const option = el("option", label); option.value = key; chooser.append(option); }
  chooser.value = insightRange;
  chooser.addEventListener("change", () => { insightRange = chooser.value; renderInsights(); });
  const head = append(el("div", undefined, "panel-head"), el("h2", "Parity over time"), chooser);
  if (!runsShown.length) return append(el("section", undefined, "panel"), head, el("p", "No finished runs in this time range. Pick a longer range.", "muted"));

  const W = 640; const H = 230; const L = 40; const R = 12; const T = 12; const B = 34;
  const times = runsShown.map((run) => new Date(run.created).getTime());
  const t0 = Math.min(...times); const t1 = Math.max(...times); const span = Math.max(t1 - t0, 3600e3);
  const x = (t) => L + (W - L - R) * (t - t0) / span;
  const y = (pct) => T + (H - T - B) * (1 - pct / 100);
  const svg = svgNode("svg", { viewBox: `0 0 ${W} ${H}`, class: "trend-chart", role: "img", "aria-label": "Share of tests matching the SQL for each run, ProcParity against a one-shot translation" });
  for (const pct of [0, 25, 50, 75, 100]) {
    svg.append(svgNode("line", { x1: L, x2: W - R, y1: y(pct), y2: y(pct), class: "grid" }));
    svg.append(svgNode("text", { x: L - 6, y: y(pct) + 4, class: "axis end" }, `${pct}%`));
  }
  for (let i = 0; i <= 4; i += 1) {
    const t = t0 + span * i / 4;
    svg.append(svgNode("text", { x: x(t), y: H - 12, class: `axis ${i === 0 ? "start" : i === 4 ? "end" : "mid"}` },
      new Date(t).toLocaleString(undefined, span > 72 * 3600e3 ? { day: "numeric", month: "short" } : { hour: "2-digit", minute: "2-digit" })));
  }
  for (const run of insightData.runs) {
    if (!run.decision?.time) continue;
    const t = new Date(run.decision.time).getTime();
    if (t < t0 || t > t0 + span) continue;
    const marker = svgNode("line", { x1: x(t), x2: x(t), y1: T, y2: H - B, class: `marker ${run.decision.action === "accept" ? "same" : "differ"}` });
    marker.append(svgNode("title", {}, `${run.decision.action === "accept" ? "Accepted" : "Rejected"} by ${run.decision.actor}: ${run.title}`));
    svg.append(marker);
  }
  const series = [["oneshot", (run) => 100 * run.baseline_same / run.baseline_total, "One-shot translation"], ["procparity", (run) => 100 * run.same / run.tests, "ProcParity"]];
  for (const [kind, value, label] of series) {
    const points = runsShown.filter((run) => (kind === "oneshot" ? run.baseline_total : run.tests));
    svg.append(svgNode("polyline", { points: points.map((run) => `${x(new Date(run.created).getTime())},${y(value(run))}`).join(" "), class: `series ${kind}` }));
    for (const run of points) {
      const dot = svgNode("circle", { cx: x(new Date(run.created).getTime()), cy: y(value(run)), r: kind === "procparity" ? 3.5 : 2.5, class: `point ${kind}` });
      dot.append(svgNode("title", {}, `${run.title}: ${label} ${Math.round(value(run))}% of tests the same`));
      svg.append(dot);
    }
  }
  const legend = append(el("p", undefined, "chart-legend hint"),
    el("span", undefined, "key procparity"), "ProcParity", el("span", undefined, "key oneshot"), "One-shot translation",
    el("span", undefined, "key accept"), "Accepted", el("span", undefined, "key reject"), "Rejected");
  return append(el("section", undefined, "panel"), head, svg, legend);
}

function sparkline(values) {
  const svg = svgNode("svg", { viewBox: "0 0 80 20", class: "spark", "aria-hidden": "true" });
  if (!values.length) return svg;
  const step = values.length > 1 ? 76 / (values.length - 1) : 0;
  const pts = values.map((v, i) => `${2 + i * step},${18 - 16 * v / 100}`);
  svg.append(svgNode("polyline", { points: pts.join(" "), class: "spark-line" }));
  const last = pts.at(-1).split(",");
  svg.append(svgNode("circle", { cx: last[0], cy: last[1], r: 2, class: values.at(-1) === 100 ? "spark-dot same" : "spark-dot differ" }));
  return svg;
}

function readinessPanel(routines) {
  const READY = { ready: ["Ready to ship", "same"], review: ["Waiting for review", "wait"], blocked: ["Blocked", "differ"] };
  const rows = routines.map((item) => {
    const [label, kind] = READY[item.readiness];
    const name = append(el("span", undefined, "audit-run"), button(item.title, () => selectRun(item.latest), "link-button"), " ", refTag({ id: item.latest }));
    name.title = `Open the latest ${item.title} run`;
    return [name, chip(label, kind), `${item.same}/${item.tests}`, sparkline(item.trend),
      item.decision ? append(el("span"), `${item.decision.action === "accept" ? "Accepted" : "Rejected"} by ${item.decision.actor} `, stamp(item.decision.time)) : el("span", "No decision yet", "faint"),
      String(item.runs)];
  });
  return append(el("section", undefined, "panel"), append(el("div", undefined, "panel-head"), el("h2", "Routine readiness"), el("span", "Latest run of each routine", "hint")),
    table(["Routine", "Readiness", "Tests same", "Parity trend", "Last decision", "Runs"], rows, "readiness-table"));
}

const AUDIT_ACTIONS = { started: ["Started", "plain"], assigned: ["Assigned", "plain"], model: ["Gemini calls", "plain"], checked: ["Checked", "same"], edited: ["Edited", "wait"], accepted: ["Accepted", "same"], rejected: ["Rejected", "differ"], failed: ["Failed", "differ"] };

function auditView() {
  const lower = (value) => String(value || "").toLowerCase();
  const matches = (entry) => (auditAction === "all" || entry.action === auditAction)
    && (!auditPerson || [entry.actor, entry.owner, entry.reviewer].some((name) => lower(name) === lower(auditPerson)))
    && (!auditTicket || lower(entry.ticket) === lower(auditTicket))
    && (!auditQuery || lower(`${entry.title} ${entry.ref} ${entry.ticket} ${entry.actor} ${entry.owner} ${entry.reviewer} ${entry.detail}`).includes(lower(auditQuery).replace(/^#/, "")));
  const shown = insightData.audit.filter(matches);
  const search = el("input"); search.type = "search"; search.placeholder = "Filter by run, person or note"; search.value = auditQuery;
  search.setAttribute("aria-label", "Filter audit events");
  const chooser = el("select"); chooser.setAttribute("aria-label", "Action"); chooser.style.width = "auto";
  for (const [key, label] of [["all", "All actions"], ...Object.entries(AUDIT_ACTIONS).map(([k, [l]]) => [k, l])]) { const option = el("option", label); option.value = key; chooser.append(option); }
  chooser.value = auditAction;
  const pick = (label, values, current, set) => {
    const select = el("select"); select.setAttribute("aria-label", label); select.style.width = "auto";
    select.append(Object.assign(el("option", `Any ${label.toLowerCase()}`), { value: "" }));
    for (const value of values) select.append(Object.assign(el("option", value), { value }));
    select.value = current; select.addEventListener("change", () => { set(select.value); draw(); });
    return select;
  };
  const uniq = (values) => [...new Map(values.filter(Boolean).map((value) => [value.toLowerCase(), value])).values()].sort((a, b) => a.localeCompare(b));
  const personPick = pick("Person", uniq(insightData.audit.flatMap((e) => [e.actor, e.owner, e.reviewer]).filter((name) => !["ProcParity", "Gemini", "Prepared translation"].includes(name))), auditPerson, (v) => { auditPerson = v; });
  const ticketPick = pick("Ticket", uniq(insightData.audit.map((e) => e.ticket)), auditTicket, (v) => { auditTicket = v; });
  const body = el("div");
  const draw = () => {
    const rows = insightData.audit.filter(matches);
    const limited = rows.slice(0, 300);
    body.replaceChildren(el("p", `${plural(rows.length, "event")}${rows.length > limited.length ? `, showing the newest ${limited.length}` : ""}`, "hint"),
      rows.length ? table(["Time", "Who", "Action", "Run", "Ticket", "Details"], limited.map((entry) => {
        const [label, kind] = AUDIT_ACTIONS[entry.action];
        const open = button(entry.title, () => selectRun(entry.run, entry.action === "edited" || entry.action === "accepted" || entry.action === "rejected" ? "decision" : undefined), "link-button");
        return [stamp(entry.time), entry.actor, chip(label, kind), append(el("span", undefined, "audit-run"), open, " ", refTag({ id: entry.run, ref: entry.ref })), entry.ticket || "—", entry.detail || "—"];
      }), "audit-table") : el("p", "No events match. Clear the filter or pick All actions.", "muted"));
  };
  search.addEventListener("input", () => { auditQuery = search.value; draw(); });
  chooser.addEventListener("change", () => { auditAction = chooser.value; draw(); });
  const csv = button("Download CSV", () => {
    const quote = (value) => `"${String(value ?? "").replaceAll('"', '""')}"`;
    const lines = [["time", "who", "action", "run", "run_ref", "run_id", "ticket", "owner", "reviewer", "details"].join(",")]
      .concat(insightData.audit.filter(matches).map((e) => [e.time, e.actor, e.action, e.title, e.ref, e.run, e.ticket, e.owner, e.reviewer, e.detail].map(quote).join(",")));
    const link = el("a"); link.href = URL.createObjectURL(new Blob([lines.join("\n")], { type: "text/csv" }));
    link.download = `procparity-audit-${new Date().toISOString().slice(0, 10)}.csv`; link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  }, "button", "download");
  draw();
  return append(el("section", undefined, "panel"),
    append(el("div", undefined, "panel-head"), el("h2", "Audit log"), csv),
    el("p", "Who started, checked, edited, accepted or rejected each run, newest first. Decisions keep the reviewer's name and note.", "hint"),
    append(el("div", undefined, "audit-tools"), append(el("label", undefined, "search"), icon("search"), search), chooser, personPick, ticketPick), body);
}

/* ---------- repositories: import a GitHub repo, migrate its routines, hand back a patch ---------- */

let repoData = null;
let repoChanges = null;
let repoFilter = "all";
let repoFile = "";
let repoTimer = 0;
const repoSelected = new Set();
const REPO_STATUS = {
  accepted: ["Accepted", "same"], undecided: ["Waiting for a decision", "wait"], differs: ["Differs", "differ"], running: ["Running", "wait"],
  failed: ["Run failed", "differ"], rejected: ["Rejected", "differ"], "not started": ["Not started", "plain"], blocked: ["Can't run yet", "differ"],
};
const READINESS = { ready: ["Ready", "same"], review: ["Ready, needs review", "wait"], blocked: ["Blocked", "differ"] };

function copyText(text, what) {
  navigator.clipboard.writeText(text).then(
    () => notify({ kind: "same", title: `${what} copied`, text: "Paste it into your local clone." }),
    () => notify({ kind: "differ", title: `Could not copy ${what.toLowerCase()}`, text: "Your browser blocked clipboard access. Use the Download button instead.", where: "Repositories › Changes" }));
}

function downloadText(text, filename, type = "text/plain") {
  const link = el("a"); link.href = URL.createObjectURL(new Blob([text], { type })); link.download = filename; link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

async function showRepos(focus = false) {
  leaveRun(); leaveRepo(); workspacePage("repos"); setNotice();
  crumbs(["All runs", () => showOverview(true)], "Repositories");
  document.title = `Repositories · ${TITLE}`;
  route("/?page=repos");
  refreshList().catch(() => {});
  const host = $("repos");
  const field = el("input"); field.id = "repo-url"; field.type = "url"; field.placeholder = "https://github.com/owner/repo";
  field.setAttribute("aria-label", "GitHub repository link"); field.autocomplete = "off";
  const scanButton = button("Scan repository", undefined, "button primary", "github"); scanButton.type = "submit";
  const form = append(el("form", undefined, "repo-import"), append(el("label", undefined, "field"), "Public GitHub repository", field), scanButton);
  form.addEventListener("submit", (event) => { event.preventDefault(); importRepo(field, scanButton); });
  const tryOurs = button("github.com/S-tevens/procparity", () => { field.value = "https://github.com/S-tevens/procparity"; importRepo(field, scanButton); }, "link-button");
  const list = el("div"); list.append(el("p", "Loading imported repositories…", "muted"));
  host.replaceChildren(append(el("div", undefined, "page-head"), el("h1", "Repositories"),
      el("p", "Import a public GitHub repository. ProcParity finds its PostgreSQL routines, checks which can run, migrates the ones you pick, and gives you the new files and a patch to open a pull request from your own clone.", "lede")),
    append(el("section", undefined, "panel"), form, append(el("p", undefined, "hint"), "Nothing from the repository runs outside ProcParity's sandbox, and only its .sql files are read. To try it, scan ", tryOurs, ": its 13 sample routines run without Gemini.")),
    list);
  if (focus) field.focus();
  try {
    const repos = await api("/api/repos");
    if (page !== "repos") return;
    list.replaceChildren(repos.length ? append(el("section", undefined, "panel"), el("h2", "Imported"),
      table(["Repository", "Routines", "Commit", "Scanned"], repos.map((repo) => [
        button(`${repo.owner}/${repo.name}`, () => showRepo(repo.ref, true), "link-button", "github"), String(repo.routines),
        el("code", (repo.sha || "HEAD").slice(0, 7), "run-ref"), stamp(repo.created)]), "repo-list")) : el("p", "No repositories imported yet.", "muted"));
  } catch (error) { list.replaceChildren(el("p", error.message, "muted")); }
}

async function importRepo(field, scanButton) {
  if (!field.value.trim()) { fixIt({ title: "Paste a repository link", text: "Use a public github.com link, like https://github.com/owner/repo.", field, where: "Repositories › Public GitHub repository" }); return; }
  scanButton.disabled = true; scanButton.lastChild.textContent = "Scanning…";
  try {
    const repo = await api("/api/repos", { method: "POST", body: JSON.stringify({ url: field.value }) });
    notify({ kind: "same", title: `Scanned ${repo.owner}/${repo.name}`, text: `${plural(repo.routines.length, "routine")} found in ${plural(repo.files, "SQL file")}.` });
    showRepo(repo.ref, true, repo);
  } catch (error) {
    fixIt({ title: "Could not scan the repository", text: error.message, field, where: "Repositories › Public GitHub repository" });
  } finally { scanButton.disabled = false; scanButton.lastChild.textContent = "Scan repository"; }
}

function leaveRepo() { clearTimeout(repoTimer); }

async function showRepo(ref, focus = false, preloaded = null) {
  leaveRun(); leaveRepo(); workspacePage("repos"); setNotice();
  if (!preloaded && repoData?.ref !== ref) $("repos").replaceChildren(el("p", "Loading the repository…", "muted"));
  if (repoData?.ref !== ref) { repoSelected.clear(); repoFilter = "all"; repoFile = ""; }
  route(`/?repo=${ref}`);
  if (!runs.length) refreshList().catch(() => {});
  try {
    repoData = preloaded || await api(`/api/repos/${ref}`);
    repoChanges = await api(`/api/repos/${ref}/changes`);
  } catch (error) {
    notify({ kind: "differ", title: "Could not open the repository", text: error.message, where: "Repositories", actionLabel: "Open Repositories", action: () => showRepos(true) });
    return;
  }
  if (page !== "repos") return;
  crumbs(["All runs", () => showOverview(true)], ["Repositories", () => showRepos(true)], `${repoData.owner}/${repoData.name}`);
  document.title = `${repoData.owner}/${repoData.name} · ${TITLE}`;
  renderRepo();
  if (focus) $("main").focus();
  if (repoData.routines.some((row) => row.status === "running")) repoTimer = setTimeout(() => showRepo(ref), 2500);
}

function renderRepo() {
  const repo = repoData;
  const github = el("a", `${repo.owner}/${repo.name}`); github.href = repo.sha ? `${repo.url}/tree/${repo.sha}` : repo.url; github.target = "_blank"; github.rel = "noopener";
  const rescan = button("Scan again", () => { const field = el("input"); field.value = repo.url; importRepo(field, rescan); }, "button", "refresh");
  const head = append(el("div", undefined, "run-head"),
    append(el("div"), append(el("h1"), repo.name),
      append(el("div", undefined, "meta"), append(el("span", undefined, "github-link"), icon("github"), append(el("b"), github)),
        append(el("span"), "Commit ", el("code", (repo.sha || "HEAD").slice(0, 7), "run-ref")),
        append(el("span"), plural(repo.files, "SQL file"), ", ", plural(repo.tables.length, "table")),
        append(el("span"), "Scanned ", append(el("b"), stamp(repo.created))))),
    append(el("div", undefined, "run-actions"), rescan));
  $("repos").replaceChildren(head, repoProgress(), repoTable(), repoChangesPanel(), repoPullRequest());
}

function repoProgress() {
  const total = repo => repo.routines.length;
  const order = ["accepted", "undecided", "running", "differs", "rejected", "failed", "not started", "blocked"];
  const bar = el("div", undefined, "repo-bar");
  const legend = el("div", undefined, "repo-legend");
  for (const key of order) {
    const count = repoData.counts[key] || 0;
    if (!count) continue;
    const [label, kind] = REPO_STATUS[key];
    const part = el("span", undefined, `seg ${kind} ${key.replace(" ", "-")}`); part.style.flexGrow = count; part.title = `${label}: ${count}`;
    bar.append(part);
    const pick = button("", () => { repoFilter = repoFilter === key ? "all" : key; renderRepo(); }, "filter-chip");
    pick.setAttribute("aria-pressed", String(repoFilter === key));
    append(pick, el("span", undefined, `dot ${kind}`), label, el("span", String(count), "filter-count"));
    legend.append(pick);
  }
  const accepted = repoData.counts.accepted || 0;
  return append(el("section", undefined, "panel"),
    append(el("div", undefined, "panel-head"), el("h2", "Migration progress"), el("span", `${accepted} of ${plural(total(repoData), "routine")} accepted`, "hint")),
    bar, legend);
}

function repoTable() {
  const rows = repoData.routines.filter((row) => repoFilter === "all" || row.status === repoFilter);
  const runnable = (row) => row.readiness !== "blocked" && row.status !== "running";
  const boxes = [];
  const body = rows.map((row) => {
    const box = el("input"); box.type = "checkbox"; box.disabled = !runnable(row); box.checked = repoSelected.has(row.key);
    box.setAttribute("aria-label", `Select ${row.name}`);
    box.addEventListener("change", () => { box.checked ? repoSelected.add(row.key) : repoSelected.delete(row.key); updateMigrate(); });
    if (runnable(row)) boxes.push([box, row]);
    const [readyLabel, readyKind] = READINESS[row.readiness];
    const readiness = append(el("div", undefined, "repo-ready"), chip(readyLabel, readyKind),
      row.phase ? el("span", row.phase, "pill wait") : null, row.reason ? el("small", row.reason, "hint") : null);
    const [statusLabel, statusKind] = REPO_STATUS[row.status] || [row.status, "plain"];
    const latest = row.run ? append(el("span", undefined, "audit-run"), button(statusLabel, () => selectRun(row.run, row.status === "undecided" ? "decision" : undefined), "link-button"), " ", refTag({ id: row.run, ref: row.run_ref }))
      : el("span", statusLabel, "faint");
    if (row.run) latest.prepend(el("span", undefined, `dot ${statusKind}`));
    return [box, append(el("div", undefined, "repo-name"), el("strong", row.name), el("small", `${row.path}:${row.line}`, "faint"), row.sample ? el("span", "Prepared translation available", "tag") : null),
      row.tables.length ? row.tables.join(", ") : el("span", "none", "faint"), readiness, latest];
  });
  const all = el("input"); all.type = "checkbox"; all.setAttribute("aria-label", "Select every routine that can run");
  all.checked = boxes.length > 0 && boxes.every(([box]) => box.checked);
  all.addEventListener("change", () => { for (const [box, row] of boxes) { box.checked = all.checked; all.checked ? repoSelected.add(row.key) : repoSelected.delete(row.key); } updateMigrate(); });

  const owner = Object.assign(el("input"), { id: "repo-owner", maxLength: 120, placeholder: "Migration owner" });
  const ticket = Object.assign(el("input"), { id: "repo-ticket", maxLength: 80, placeholder: "Change ticket" });
  const reviewer = Object.assign(el("input"), { id: "repo-reviewer", maxLength: 120, placeholder: "Reviewer" });
  const password = Object.assign(el("input"), { id: "repo-password", type: "password", placeholder: "Gemini password", autocomplete: "current-password" });
  try { password.value = sessionStorage.getItem(PASSWORD_KEY) || ""; } catch { /* private mode */ }
  const modeSelect = el("select"); modeSelect.id = "repo-mode"; modeSelect.setAttribute("aria-label", "Who writes the Python");
  modeSelect.append(Object.assign(el("option", "Prepared translation (samples only)"), { value: "demo" }));
  if (config.gemini_available) modeSelect.append(Object.assign(el("option", "Gemini writes the Python"), { value: "gemini" }));
  const go = button("Migrate selected", () => migrateRepo({ owner, ticket, reviewer, password, modeSelect, go }), "button primary", "play");
  const summary = el("span", undefined, "hint");
  const passwordField = append(el("label", undefined, "field compact"), "Gemini password", password);
  function updateMigrate() {
    const chosen = repoData.routines.filter((row) => repoSelected.has(row.key));
    const allPrepared = chosen.length && chosen.every((row) => row.sample);
    if (!allPrepared && modeSelect.value === "demo" && config.gemini_available) modeSelect.value = "gemini";
    modeSelect.options[0].disabled = !allPrepared && chosen.length > 0;
    passwordField.hidden = !(modeSelect.value === "gemini" && config.gemini_password);
    go.disabled = !chosen.length;
    summary.textContent = chosen.length ? `${plural(chosen.length, "routine")} selected${modeSelect.value === "gemini" ? ", owner, ticket and reviewer required" : ""}` : "Select routines to migrate";
    all.checked = boxes.length > 0 && boxes.every(([box]) => box.checked);
  }
  modeSelect.addEventListener("change", updateMigrate);
  const form = append(el("div", undefined, "repo-migrate"),
    append(el("label", undefined, "field compact"), "Who writes the Python", modeSelect),
    append(el("label", undefined, "field compact"), "Migration owner", owner), append(el("label", undefined, "field compact"), "Change ticket", ticket),
    append(el("label", undefined, "field compact"), "Reviewer", reviewer), passwordField,
    append(el("div", undefined, "actions"), go, summary));
  setTimeout(updateMigrate, 0);
  const hidden = repoData.routines.length - rows.length;
  return append(el("section", undefined, "panel"),
    append(el("div", undefined, "panel-head"), el("h2", "Routines found"), el("span", hidden ? `${rows.length} shown, ${hidden} hidden by the filter` : "Readiness is checked before anything runs", "hint")),
    rows.length ? table([all, "Routine", "Tables", "Readiness", "Latest run"], body, "repo-table") : el("p", "No routines match this filter.", "muted"),
    repoData.skipped.length ? disclosure(`${plural(repoData.skipped.length, "file")} skipped`, ...repoData.skipped.map((item) => el("p", `${item.path}: ${item.reason}`, "hint"))) : null,
    form);
}

async function migrateRepo({ owner, ticket, reviewer, password, modeSelect, go }) {
  const mode = modeSelect.value;
  const where = (name) => `Repositories › ${repoData.name} › Routines found › ${name}`;
  if (mode === "gemini") {
    if (config.gemini_password && !password.value) { fixIt({ title: "Enter the Gemini password", text: "Gemini mode on this server is protected so nobody else can spend its quota.", field: password, where: where("Gemini password") }); return; }
    for (const [input, label] of [[owner, "Migration owner"], [ticket, "Change ticket"], [reviewer, "Reviewer"]]) {
      if (!input.value.trim()) { fixIt({ title: `Add the ${label.toLowerCase()}`, text: "Gemini runs are recorded against an owner, a change ticket and a reviewer.", field: input, where: where(label) }); return; }
    }
  }
  if (reviewer.value.trim() && reviewer.value.trim().toLowerCase() === owner.value.trim().toLowerCase()) {
    fixIt({ title: "Pick a different reviewer", text: "The migration owner can't approve their own change.", field: reviewer, where: where("Reviewer") }); return;
  }
  go.disabled = true;
  try {
    const headers = mode === "gemini" && config.gemini_password ? { "X-Gemini-Password": password.value } : {};
    const started = await api(`/api/repos/${repoData.ref}/runs`, { method: "POST", headers, body: JSON.stringify({
      keys: [...repoSelected], mode, owner: owner.value, change_ticket: ticket.value, reviewer: reviewer.value }) });
    if (mode === "gemini") { try { sessionStorage.setItem(PASSWORD_KEY, password.value); } catch { /* private mode */ } }
    repoSelected.clear();
    notify({ kind: "info", title: `Started ${plural(started.runs.length, "run")}`, text: "Progress updates here as each finishes. Review each run, then accept it to add it to the patch." });
    repoData = started.repo; renderRepo(); refreshList().catch(() => {});
    repoTimer = setTimeout(() => showRepo(repoData.ref), 2500);
  } catch (error) {
    const fields = [[/password/i, password, "Gemini password"], [/reviewer/i, reviewer, "Reviewer"], [/owner|ticket/i, owner.value.trim() ? ticket : owner, "Migration owner and Change ticket"]];
    const match = fields.find(([pattern]) => pattern.test(error.message));
    fixIt({ title: "Could not start the runs", text: error.message, ...(match ? { field: match[1], where: where(match[2]) } : { where: where("Migrate selected") }) });
    go.disabled = false;
  }
}

function repoChangesPanel() {
  const files = repoChanges.files;
  const paths = Object.keys(files);
  const panel = append(el("section", undefined, "panel"), append(el("div", undefined, "panel-head"), el("h2", "Changes"),
    el("span", paths.length ? `${plural(paths.length, "new file")} from accepted routines` : "Empty until a routine is accepted", "hint")));
  if (!paths.length) {
    const waiting = repoData.routines.find((row) => row.status === "undecided");
    panel.append(el("p", "Accept at least one routine to build the files and the patch. Only accepted routines go into the pull request.", "muted"),
      waiting ? button(`Review ${waiting.name}`, () => selectRun(waiting.run, "decision"), "button", "check") : null);
    return panel;
  }
  if (!files[repoFile]) repoFile = paths.find((path) => path.endsWith("_migrated.py")) || paths[0];
  const tree = el("nav", undefined, "repo-tree"); tree.setAttribute("aria-label", "New files");
  let folder = "";
  for (const path of paths) {
    const dir = path.slice(0, path.lastIndexOf("/"));
    if (dir !== folder) { folder = dir; tree.append(el("span", `${dir}/`, "tree-dir")); }
    const item = button(path.slice(path.lastIndexOf("/") + 1), () => { repoFile = path; renderRepo(); document.querySelector(".repo-file")?.scrollIntoView({ block: "nearest" }); }, "tree-file");
    if (path === repoFile) item.setAttribute("aria-current", "true");
    tree.append(item);
  }
  const content = files[repoFile];
  const lang = repoFile.endsWith(".py") ? "py" : repoFile.endsWith(".sql") ? "sql" : "";
  const viewer = codePanel(lang || "plain", repoFile, `${content.split("\n").length} lines`, content).node;
  viewer.classList.add("repo-file");
  viewer.querySelector(".code-head").append(append(el("div", undefined, "actions"),
    button("Copy", () => copyText(content, "File"), "button", "copy"),
    button("Download", () => downloadText(content, repoFile.split("/").pop()), "button", "download")));
  const patchLink = append(el("a", undefined, "button"), icon("download"), "Download all (.zip)"); patchLink.href = `/api/repos/${repoData.ref}/changes.zip`;
  panel.append(append(el("div", undefined, "actions"),
      button("Copy all as a patch", async () => copyText(await fetch(`/api/repos/${repoData.ref}/patch`).then((r) => r.text()), "Patch"), "button", "copy"), patchLink),
    append(el("div", undefined, "repo-files"), tree, viewer));
  return panel;
}

function repoPullRequest() {
  const ready = Object.keys(repoChanges.files).length > 0;
  const steps = el("ol", undefined, "pr-steps");
  const patch = append(el("a", undefined, "button primary"), icon("download"), "Download procparity.patch"); patch.href = `/api/repos/${repoData.ref}/patch`;
  const body = append(el("a", undefined, "button"), icon("download"), "Download procparity-pr.md"); body.href = `/api/repos/${repoData.ref}/pr.md`;
  repoData.commands.forEach(([label, command], index) => {
    steps.append(append(el("li"), el("strong", label), append(el("div", undefined, "command"), el("code", command), button("Copy", () => copyText(command, "Command"), "button", "copy"))));
    if (index === 0) steps.append(append(el("li"), el("strong", "Save these two files in that folder"), append(el("div", undefined, "actions"), patch, body)));
  });
  const compare = el("a", "open the compare page on GitHub"); compare.target = "_blank"; compare.rel = "noopener";
  compare.prepend(icon("github"));
  compare.href = `${repoData.url}/compare/${repoData.branch ? `${encodeURIComponent(repoData.branch)}...` : ""}${repoData.branch_name}?expand=1`;
  steps.append(append(el("li"), el("strong", "No GitHub CLI?"), append(el("p", undefined, "hint"), "After pushing, ", compare, " and paste procparity-pr.md as the description.")));
  const preview = disclosure("Preview the pull request description", append(el("pre", undefined, "pr-preview"), repoChanges.pr));
  return append(el("section", undefined, "panel"),
    append(el("div", undefined, "panel-head"), append(el("h2", undefined, "with-icon"), icon("github"), "Open the pull request on GitHub"), el("span", `Branch ${repoData.branch_name}`, "hint")),
    ready ? append(el("div"), el("p", "Run these in a clone of the repository. ProcParity never pushes to GitHub for you.", "hint"), steps, preview)
      : el("p", "The steps appear once a routine is accepted.", "muted"));
}

/* ---------- run view ---------- */

const runOwner = () => record.owner || record.result?.fixture?.release?.owner || "";

/** Owner, ticket and assigned reviewer, with an inline reassign form. */
function peopleLine() {
  const line = el("div", undefined, "meta people");
  const owner = runOwner(), ticket = record.ticket || record.result?.fixture?.release?.ticket;
  const filterBy = (key, value) => { const link = button(value, () => { setQualifier(key, value); $("run-search").focus(); }, "link-button"); link.title = `Show every run where ${key} is ${value}`; return link; };
  if (record.repo_id) {
    const from = button(record.repo_key.split("#")[0], () => showRepo(record.repo_id.slice(0, 7), true), "link-button");
    from.title = "Open the repository this routine came from";
    line.append(append(el("span"), "From ", from));
  }
  if (owner) line.append(append(el("span"), "Owner ", filterBy("owner", owner)));
  if (ticket) line.append(append(el("span"), "Ticket ", filterBy("ticket", ticket)));
  line.append(append(el("span"), "Reviewer ", record.reviewer ? filterBy("reviewer", record.reviewer) : el("b", "Anyone")));
  const decided = record.result && summarize(record.result).decision;
  if (!decided && record.state !== "failed") {
    const open = button(record.reviewer ? "Reassign" : "Assign a reviewer", () => line.replaceChildren(assignForm()), "link-button");
    line.append(open);
  }
  return line;
}

function assignForm(prefill = "") {
  const name = el("input"); name.maxLength = 120; name.id = "assign-name"; name.placeholder = "Reviewer's name"; name.value = prefill;
  name.setAttribute("aria-label", "Reviewer's name");
  const form = append(el("form", undefined, "assign-form"), name,
    button("Assign", undefined, "button primary"), button("Cancel", () => renderRun(), "button"));
  form.querySelector(".primary").type = "submit";
  form.addEventListener("submit", (event) => { event.preventDefault(); assignTo(name.value, name); });
  setTimeout(() => name.focus(), 0);
  return form;
}

async function assignTo(reviewer, field) {
  if (!reviewer.trim()) { fixIt({ title: "Enter the reviewer's name", text: "Name the person who will accept or reject this run.", field, where: "Run header › Reviewer" }); return; }
  try {
    record = await api(`/api/runs/${record.id}/assign`, { method: "POST", body: JSON.stringify({ reviewer, actor: rememberedName() }) });
    renderRun();
    notify({ kind: "same", title: `Assigned to ${record.reviewer}`, text: "Only they can accept or reject this run now. The change is in the audit log." });
    refreshList().catch(() => {});
  } catch (error) {
    fixIt({ title: "Could not assign the reviewer", text: /owner/i.test(error.message) ? `${error.message} The owner (${runOwner()}) can't approve their own change.` : error.message,
      ...(field ? { field, where: "Run header › Reviewer" } : {}) });
  }
}

function renderRun() {
  const container = $("run-view");
  const result = record.result;
  const stepName = STEPS.find(([key]) => key === view)?.[1];
  crumbs(["All runs", () => showOverview(true)], record.title, ...(result ? [stepName] : []));
  document.title = `${record.title} ${record.ref || record.id.slice(0, 7)}${result ? ` · ${stepName}` : ""} · ${TITLE}`;
  const s = result ? summarize(result) : null;
  const chips = el("div", undefined, "meta");
  if (s) { const [label, kind] = runStatus(record); chips.append(chip(label, kind)); }
  else chips.append(chip(record.state === "failed" ? "Run failed" : "Running", record.state === "failed" ? "differ" : "wait"));
  append(chips,
    append(el("span"), "Python ", el("b", record.mode === "demo" ? "Prepared translation" : `Gemini${result?.candidate?.model ? ` (${result.candidate.model})` : ""}`)),
    result ? append(el("span"), "Revision ", el("b", String(result.revision))) : null,
    append(el("span"), "Started ", append(el("b"), stamp(record.created))));
  const idButton = button("", async () => {
    try { await navigator.clipboard.writeText(record.ref || record.id.slice(0, 7)); notify({ kind: "same", title: "Run ID copied", text: "Paste it in search, or open /?run=<ID> to come back to this run." }); }
    catch { notify({ kind: "differ", title: "Could not copy the run ID", text: `Your browser blocked clipboard access. The ID is ${record.ref}.`, where: "Run header" }); }
  }, "run-ref-button");
  idButton.append(refTag(record)); idButton.title = "Copy the run ID";
  chips.prepend(idButton);
  const people = peopleLine();
  const copyLink = button("Copy link", async () => {
    try { await navigator.clipboard.writeText(location.href); notify({ kind: "same", title: "Link copied", text: "Anyone on this server can open this run and step with it." }); }
    catch { notify({ kind: "differ", title: "Could not copy the link", text: "Your browser blocked clipboard access. Copy the address bar instead.", where: "Browser address bar" }); }
  }, "button", "copy");
  const head = append(el("div", undefined, "run-head"), append(el("div"), el("h1", record.title), chips, people),
    append(el("div", undefined, "run-actions"), copyLink, button("New check", () => showSetup(true), "button", "plus")));
  container.replaceChildren(head);
  setNotice(record.state === "failed" ? "" : (record.error || ""));

  if (["queued", "running", "editing"].includes(record.state)) { container.append(progressView()); return; }
  if (!result) { container.append(failedView()); return; }

  const mainColumn = append(el("div", undefined, "stack"), verdictBlock(result, s), statCards(result, s),
    append(el("div", undefined, "view-head"), stepNav(s)), views[view](result, s));
  container.append(append(el("div", undefined, "run-grid"), mainColumn, sideColumn(result, s)));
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
  return append(el("section", undefined, "panel verdict wait"),
    append(el("div"), append(el("p", undefined, "verdict-word"), icon("clock"), "Running"),
      el("p", "Both versions are being run on fresh copies of the database. This page updates by itself, and a notification appears when it finishes.", "verdict-text"), list));
}

function failedView() {
  const box = append(el("section", undefined, "panel verdict differ"),
    append(el("div"), append(el("p", undefined, "verdict-word"), icon("xCircle"), "Run failed"),
      el("p", record.error || "The run stopped before any results were recorded.", "verdict-text"),
      el("p", /HTTP 5\d\d|HTTP 429/.test(record.error || "") ? "Gemini was busy or out of quota. Start the check again in a few minutes." : "Check the routine, tables and starting data, then start the check again.", "baseline-line")),
    append(el("div", undefined, "verdict-next"), button("Start a new check", () => showSetup(true), "button primary", "plus")));
  const calls = record.events.filter((event) => event.stage && event.model);
  return append(el("div", undefined, "stack"), box, calls.length ? panel("Gemini calls before it stopped", modelTable(calls)) : null);
}

function verdictBlock(result, s) {
  const box = el("section", undefined, `panel verdict ${s.kind}`);
  box.setAttribute("aria-label", "Verdict");
  const left = append(el("div"), append(el("p", undefined, "verdict-word"), icon(STATE_ICON[s.kind]), s.word), el("p", s.text, "verdict-text"));
  const base = result.baseline_tests.length;
  if (base) {
    left.append(append(el("p", undefined, "baseline-line"),
      "For comparison, a one-shot Gemini translation with no tests or repair matched on ",
      el("strong", `${s.baselineSame} of ${base}`), " of the same tests."));
  }
  let next;
  if (s.decision?.action === "accept") next = append(el("div", undefined, "verdict-next"), append(el("p", undefined, "decided accept"), icon("checkCircle"), `Accepted by ${s.decision.actor || "a reviewer"}`), button("Download evidence", () => go("decision"), "button", "download"));
  else if (s.decision?.action === "reject") next = append(el("div", undefined, "verdict-next"), append(el("p", undefined, "decided reject"), icon("xCircle"), `Rejected by ${s.decision.actor || "a reviewer"}`), button("Edit the Python", () => go("decision"), "button"));
  else if (s.kind === "differ") next = append(el("div", undefined, "verdict-next"), button("See what differs", () => go("differences"), "button primary", "diff"), el("p", "Then edit the Python or reject it.", "hint"));
  else next = append(el("div", undefined, "verdict-next"), button("Review and decide", () => go("decision"), "button primary", "gavel"), el("p", "Accepting needs a reviewer name.", "hint"));
  const tapeBlock = append(el("div", undefined, "tape-block"),
    tape(result, { onPick: (row) => { targetCase = row.id; caseFilter = "all"; go("tests", `#case-${row.id}`); } }),
    append(el("div", undefined, "tape-legend"),
      append(el("span"), el("i", undefined, "same"), "Same result as the SQL"),
      append(el("span"), el("i", undefined, "differ"), "Different result"),
      el("span", "Select a square to open that test.")));
  return append(box, left, next, tapeBlock);
}

function sideColumn(result, s) {
  const { coverage, mutation } = result;
  const repairs = Math.max(0, result.attempts.length - 1);
  const params = result.routine.params.map((param) => `${param.name} (${param.type})`).join(", ");
  const facts = el("dl", undefined, "facts");
  for (const [term, value] of [
    ["Routine", result.routine.name],
    ["Inputs", params || "None"],
    ["Returns", result.routine.returns || "Nothing"],
    ["Python", whoWrote(result.candidate.origin)],
    ["Model", result.candidate.model || "None"],
    ["Repair rounds", String(repairs)],
    ["Gemini calls", String(result.model_calls.length)],
    ...(result.fixture.release ? [["Owner", result.fixture.release.owner], ["Ticket", result.fixture.release.ticket]] : []),
  ]) facts.append(el("dt", term), el("dd", value));

  const required = result.flags.filter((flag) => flag.required);
  const acknowledged = required.every((flag) => s.decision?.acknowledgments.includes(flag.id));
  const items = [
    ["flask", "Same results", s.differing.length ? state(`${s.differing.length} differ`, "differ") : state(`${s.tests.length} of ${s.tests.length}`, "same")],
    ["layers", "Kept-back tests", s.unseen.length ? state(`${s.unseen.filter((r) => r.passed).length} of ${s.unseen.length}`, s.unseen.every((r) => r.passed) ? "same" : "differ") : state("None", "wait")],
    ["code", "SQL branches reached", coverage.total ? state(`${coverage.exercised.length} of ${coverage.total}`, coverage.uncovered.length ? "wait" : "same") : state("Not tracked", "plain")],
    ["bug", "Planted bugs caught", mutation?.total ? state(`${mutation.killed} of ${mutation.total}`, mutation.killed === mutation.total ? "same" : "wait") : state("Not run", "plain")],
    ["alert", "Warnings", required.length ? state(acknowledged ? "Acknowledged" : `${required.length} to read`, acknowledged ? "same" : "wait") : state("None", "same")],
    ["gavel", "Decision", s.decision ? state(s.decision.action === "accept" ? "Accepted" : "Rejected", s.decision.action === "accept" ? "same" : "differ") : state("Not started", "plain")],
  ];
  const list = el("ul", undefined, "checklist");
  for (const [iconName, label, value] of items) list.append(append(el("li"), icon(iconName), el("span", label), value));
  return append(el("aside", undefined, "run-side"), panel("Run facts", facts), panel("Checks", list));
}

function stepNav(s) {
  const nav = el("nav", undefined, "segmented steps");
  nav.setAttribute("aria-label", "Review steps");
  for (const [key, label, iconName] of STEPS) {
    const item = button(label, () => go(key), "", iconName);
    if (key === "differences" && s.differing.length) item.append(el("span", String(s.differing.length), "badge differ"));
    if (key === "tests") item.append(el("span", String(s.tests.length), "badge"));
    if (key === view) item.setAttribute("aria-current", "step");
    nav.append(item);
  }
  return nav;
}

/* ---------- step: code ---------- */

function codePanel(kind, title, origin, code) {
  const lines = code.trimEnd().split("\n").map((line, index) => append(el("span", undefined, "code-line"), el("b", index + 1), highlight(line, kind)));
  const scroll = append(el("pre", undefined, "code-scroll"), ...lines);
  scroll.tabIndex = 0;
  scroll.setAttribute("aria-label", `${title} source`);
  return { node: append(el("section", undefined, `panel code-panel ${kind}`), append(el("div", undefined, "code-head"), append(el("h3"), icon(kind === "sql" ? "database" : "code"), title), el("span", origin, `who ${kind}`)), scroll), lines, scroll };
}

/* ---------- stat cards (ref: overview counters with segmented bars) ---------- */

function statCard(title, big, unit, segments, caption) {
  const bar = el("div", undefined, "segbar");
  bar.setAttribute("aria-hidden", "true");
  for (const [kind, weight] of segments.filter(([, w]) => w > 0)) { const seg = el("span", undefined, kind); seg.style.flexGrow = String(weight); bar.append(seg); }
  return append(el("section", undefined, "stat"), el("h3", title),
    append(el("div", undefined, "stat-box"), append(el("p", undefined, "stat-big"), el("strong", String(big)), el("span", unit)), bar, caption));
}

function statCards(result, s) {
  const tests = statCard("Tests", `${s.tests.length - s.differing.length}/${s.tests.length}`, "same as the SQL",
    s.tests.map((row) => [row.passed ? "same" : "differ", 1]),
    el("p", `${s.seen.length} used while writing, ${s.unseen.length} kept back`, "stat-note"));
  const journey = lineDiff(result.baseline.code, result.candidate.code);
  const changes = statCard("Python changes", result.attempts.length, result.attempts.length === 1 ? "version" : "versions",
    journey.added || journey.removed ? [["add", journey.added], ["del", journey.removed]] : [["plain", 1]],
    append(el("p", undefined, "stat-note"), el("span", `+${journey.added}`, "plus"), " ", el("span", `−${journey.removed}`, "minus"), " lines since the one-shot translation"));
  const required = result.flags.filter((flag) => flag.required).length;
  const uncovered = result.coverage.total ? result.coverage.uncovered.length : 0;
  const surviving = result.mutation?.total ? result.mutation.total - result.mutation.killed : 0;
  const review = required + uncovered + surviving;
  const findings = statCard("Findings", s.differing.length + review, s.differing.length + review === 1 ? "finding" : "findings",
    s.differing.length + review ? [["differ", s.differing.length], ["wait", review]] : [["same", 1]],
    s.differing.length + review
      ? append(el("p", undefined, "stat-note"), s.differing.length ? el("span", `${s.differing.length} must fix `, "minus") : null, review ? el("span", `${review} to review`, "warn") : null)
      : el("p", "Nothing to fix or review", "stat-note"));
  findings.title = `${required} warnings, ${uncovered} SQL branches not reached, ${surviving} planted bugs not caught`;
  return append(el("div", undefined, "stats"), tests, changes, findings);
}

/* ---------- what the routine touches (ref: architecture impact map) ---------- */

const PARAM_MODES = { o: ", returned as output", out: ", returned as output", b: ", input and output", inout: ", input and output" };

function touchMap(result) {
  const it = result.interpretation;
  const fromSchema = [...(result.fixture.schema || "").matchAll(/create\s+table\s+(?:if\s+not\s+exists\s+)?([\w."]+)/gi)].map((match) => match[1].replace(/"/g, "").split(".").pop());
  const changed = new Set();
  for (const row of result.tests) for (const name of Object.keys(row.expected?.changes || {})) changed.add(name.split(".").pop());
  const tables = [...new Set([...fromSchema, ...it.reads, ...it.writes, ...changed])];
  const node = (iconName, title, sub, ...extra) => append(el("div", undefined, "node"), append(el("div", undefined, "node-head"), icon(iconName), el("strong", title)), sub ? el("p", sub) : null, ...extra);
  const badge = (text, kind) => append(el("span", undefined, `node-badge ${kind}`), el("span", undefined, `dot ${kind}`), text);
  const edge = (label) => append(el("div", undefined, "edge"), el("span", label), el("i"));

  const inputs = append(el("div", undefined, "lane"), el("h4", "Inputs"),
    ...(result.routine.params.length ? result.routine.params.map((param) => node("arrowIn", param.name, `${param.type}${PARAM_MODES[String(param.mode || "").toLowerCase()] || ""}`))
      : [node("arrowIn", "No arguments", "Called with nothing")]));
  const routine = append(el("div", undefined, "lane"), el("h4", "Routine"),
    node("database", result.routine.name, `Returns ${result.routine.returns || "nothing"}`, append(el("div", undefined, "node-foot"), el("span", "PL/pgSQL", "who sql"), el("span", "→"), el("span", "Python", "who py"))));
  const tableNodes = tables.length ? tables.map((name) => {
    const roles = [it.reads.includes(name) ? "reads" : "", it.writes.includes(name) ? "writes" : ""].filter(Boolean).join(" and ");
    return node("layers", name, roles ? `The routine ${roles} it` : "Defined in the starting tables",
      append(el("div", undefined, "node-foot"), changed.has(name) ? badge("Changed by the tests", "wait") : badge("Not changed", "plain")));
  }) : [node("layers", "No tables", "The routine only computes a value")];
  const map = append(el("div", undefined, "touch"), inputs, edge("called with"), routine, edge(changed.size ? "reads and changes" : "reads"), append(el("div", undefined, "lane"), el("h4", "Tables"), ...tableNodes));
  return append(el("div", undefined, "touch-wrap"), append(el("div", undefined, "touch-head"), el("h3", "What it touches"),
    append(el("div", undefined, "touch-legend"), badge("Changed by the tests", "wait"), badge("Not changed", "plain"))), map);
}

function codeView(result) {
  const it = result.interpretation;
  const summary = panel("What this routine does", el("p", it.summary));
  summary.append(spaced(touchMap(result), 14));
  if (it.risks?.length) summary.append(spaced(el("h3", "Things that often go wrong when translating it")), spaced(append(el("ul", undefined, "risk-list"), ...it.risks.map((risk) => el("li", risk))), 6));
  summary.append(spaced(el("p", `Summary source: ${result.interpretation_origin}. Treat it as a guide; the test results are the evidence.`, "hint")));

  const sql = codePanel("sql", "Original SQL", "PL/pgSQL", result.fixture.source);
  const python = codePanel("py", "Migrated Python", whoWrote(result.candidate.origin), result.candidate.code);
  const content = append(el("div", undefined, "stack"), summary, append(el("div", undefined, "two"), sql.node, python.node));

  if (result.candidate.line_map.length) {
    const list = spaced(el("div", undefined, "map-list"), 10);
    const highlight = () => {
      const item = result.candidate.line_map[mapPick];
      [...list.children].forEach((node, index) => node.setAttribute("aria-pressed", String(index === mapPick)));
      for (const [side, start, end] of [[sql, item.sql_start, item.sql_end], [python, item.python_start, item.python_end]]) {
        side.lines.forEach((line, index) => line.classList.toggle("marked", index + 1 >= start && index + 1 <= end));
        const first = side.lines[start - 1];
        if (first) side.scroll.scrollTop = first.offsetTop - side.scroll.offsetTop - 12;
      }
    };
    result.candidate.line_map.forEach((item, index) => {
      const pick = button("", () => { mapPick = index; highlight(); }, "map-item");
      append(pick, append(el("span", undefined, "ranges"),
        el("span", `SQL ${item.sql_start}–${item.sql_end}`, "who sql"), el("span", `Python ${item.python_start}–${item.python_end}`, "who py")),
        el("span", item.explanation));
      pick.setAttribute("aria-pressed", String(index === mapPick));
      list.append(pick);
    });
    content.append(panel("Which lines match up", el("p", "Select a pair to highlight the SQL lines and the Python lines that do the same job.", "hint"), list));
    if (mapPick >= 0) queueMicrotask(highlight);
  }
  return content;
}

/* ---------- step: tests ---------- */

/** "Full record" opens a row under the test that spans the whole table, with each record side by side. */
function recordToggle(row) {
  const toggle = append(el("details", undefined, "record-toggle"), el("summary", "Full record"));
  toggle.addEventListener("toggle", () => {
    const line = toggle.closest("tr");
    const next = line?.nextElementSibling;
    if (!toggle.open) { if (next?.classList.contains("record-row")) next.remove(); return; }
    if (next?.classList.contains("record-row")) return;
    const block = (title, value, kind) => append(el("section", undefined, `record-block ${kind}`), el("h4", title), json(value));
    const cell = el("td");
    cell.colSpan = line.children.length;
    cell.append(append(el("div", undefined, "record-grid"),
      block("Input", row.args, ""),
      block("Original SQL gave", row.expected, "sql"),
      block("Python gave", row.actual, "py"),
      row.passed ? null : block("Differences", row.diff, "differ")));
    const extra = append(el("tr", undefined, "record-row"), cell);
    line.after(extra);
  });
  return toggle;
}

function testsView(result) {
  const filters = [["all", "All"], ["A", "Used while writing"], ["B", "Kept back"], ["failed", "Different only"], ["baseline", "One-shot translation"]];
  const bar = el("div", undefined, "segmented filter");
  bar.setAttribute("role", "group");
  bar.setAttribute("aria-label", "Show tests");
  for (const [value, label] of filters) {
    const item = button(label, () => { caseFilter = value; targetCase = ""; go("tests", `.filter [aria-pressed=true]`); }, "");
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
      append(el("div"), chip(row.passed ? "Same" : "Different", row.passed ? "same" : "differ"),
        spaced(recordToggle(row), 6)),
    ],
  }))) : el("p", caseFilter === "failed" ? "No differences. Every test gave the same result as the original SQL." : "No tests in this group.", "muted");
  const intro = el("p", caseFilter === "baseline"
    ? "The same tests run against a one-shot Gemini translation that had no tests and no repair. It shows what you would get without ProcParity."
    : "Each test ran the original SQL and the Python on a fresh copy of the same database.", "hint");
  intro.style.marginBottom = "8px";

  const coverage = result.coverage;
  const coveragePanel = panel("SQL branches reached",
    el("p", coverage.total ? `${coverage.exercised.length} of ${coverage.total} paths through the SQL were taken by at least one test.` : "Branch tracking was not available for this routine.", "hint"));
  if (coverage.total) coveragePanel.append(spaced(append(el("dl", undefined, "facts"), el("dt", "Reached"), el("dd", coverage.exercised.join(", ") || "None"), el("dt", "Not reached"), el("dd", coverage.uncovered.join(", ") || "None")), 10));
  const mutation = result.mutation;
  const mutationPanel = panel("Planted bugs caught",
    el("p", mutation?.total ? `${mutation.killed} of ${mutation.total} small bugs put into the Python were caught. A bug that survives is a gap in the tests.` : "Bug planting was not run for this revision.", "hint"));
  if (mutation?.total) mutationPanel.append(table(["Line", "Bug planted", "Caught?"], mutation.mutants.map((item) => [
    String(item.line), el("code", item.change), item.killed_by ? chip(`By ${item.killed_by}`, "same") : chip("Not caught", "differ"),
  ])));
  const out = append(el("div", undefined, "stack"),
    append(el("section", undefined, "panel"), append(el("div", undefined, "panel-head"), append(el("h2"), "Every test that ran", el("span", String(source.length), "badge")), bar), intro, body),
    append(el("div", undefined, "two"), coveragePanel, mutationPanel));
  if (targetCase) queueMicrotask(() => document.getElementById(`case-${targetCase}`)?.scrollIntoView({ block: "center" }));
  return out;
}

/* ---------- step: differences ---------- */

/** Turn an observed value into short readable lines. Table changes show only rows added (+) or removed (−). */
function show(value, isTable) {
  if (isTable) {
    if (!value) return "No rows added, changed or removed";
    const before = (value.before || []).map((row) => JSON.stringify(row));
    const after = (value.after || []).map((row) => JSON.stringify(row));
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
  chooser.setAttribute("aria-label", "Show differences for");
  for (const item of sources) {
    const count = item.rows.filter((row) => !row.passed).length;
    const option = el("option", `${item.label}: ${count ? plural(count, "difference") : "no differences"}`);
    option.value = item.key;
    chooser.append(option);
  }
  chooser.value = source.key;
  chooser.style.width = "auto";
  chooser.addEventListener("change", () => { diffSource = chooser.value; diffCase = ""; go("differences", "#diff-source"); });
  const head = append(el("div", undefined, "panel-head"), el("h2", "Where the Python and the SQL disagree"), chooser);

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
  const detail = append(el("div"), el("h3", `${pick.id}: ${pick.purpose}`), spaced(append(el("p", undefined, "hint"), "Input: ", el("code", args(pick))), 4));
  if (pick.explanation?.length) {
    const why = append(el("div", undefined, "why"), el("h4", "Likely cause"));
    for (const reason of pick.explanation) why.append(el("p", reason));
    detail.append(spaced(why, 12));
  }
  for (const item of observed) {
    const block = spaced(append(el("div", undefined, "observation"), el("h3", item.label),
      append(el("div", undefined, "compare"),
        append(el("div", undefined, "sql"), el("h4", "Original SQL"), changeLines(show(item.expected, item.table))),
        append(el("div", undefined, "py"), el("h4", source.label), changeLines(show(item.actual, item.table))))), 16);
    if (item.table) block.append(spaced(el("p", "+ row added, − row removed, compared with the starting data.", "hint"), 6));
    detail.append(block);
  }
  detail.append(spaced(disclosure(`${source.label} code`, el("pre", source.code, "json")), 14));
  const intro = el("p", fellBack
    ? `The current Python has no differences. Showing the ${source.label.toLowerCase()} instead, so you can see what was caught and fixed.`
    : "Only differences actually seen when running both versions are shown.", "hint");
  intro.style.marginBottom = "14px";
  return append(el("section", undefined, "panel"), head, intro, append(el("div", undefined, "diff-layout"), list, detail));
}

/* ---------- step: how it got here ---------- */

function modelTable(calls) {
  return table(["Step", "Model", "Try", "Outcome", "Tokens in / out", "Time"], calls.map((call) => [
    call.stage, call.model, String(call.attempt),
    call.status === "ok" ? chip("OK", "same") : append(el("div"), chip("Failed", "differ"), spaced(el("div", call.error || "", "hint"), 4)),
    `${call.input_tokens ?? "—"} / ${call.output_tokens ?? "—"}`, call.elapsed_ms ? `${(call.elapsed_ms / 1000).toFixed(1)} s` : "—",
  ]));
}

/** Human edits in order, each with the code it produced (the next edit's "before", or the current code). */
function revisionEdits(result) {
  const edits = result.review.filter((item) => item.action === "edit");
  return edits.map((edit, index) => ({ ...edit, code: (edits[index + 1]?.previous_candidate?.code) ?? result.candidate.code }));
}

/* ---------- version graph (ref: Git Graph's commit lanes) ---------- */

function shortHash(text = "") {
  let h = 0x811c9dc5;
  for (let i = 0; i < text.length; i += 1) { h ^= text.charCodeAt(i); h = Math.imul(h, 0x01000193); }
  return (h >>> 0).toString(16).padStart(8, "0").slice(0, 7);
}

const LANES = ["main", "repair", "oneshot"];

/** Every version as a commit: lane, parents, refs, test result. Oldest first. */
function versionCommits(result, s) {
  const commits = [];
  const add = (commit) => { commits.push({ refs: [], parents: [], ...commit }); return commits.length - 1; };
  const started = record.created;
  const agent = (item) => (/gemini/i.test(item.origin || "") ? "Gemini" : "Prepared");
  const agentFull = (item) => (/gemini/i.test(item.origin || "") ? `Gemini${item.model ? ` (${item.model})` : ""}` : "Prepared translation");
  const tally = (rows) => ({ same: rows.filter((row) => row.passed).length, total: rows.length });
  const root = add({ lane: 0, kind: "sql", text: "Original PL/pgSQL", full: `${result.routine.name}: the original PL/pgSQL routine`, author: "Legacy SQL", time: started, hash: shortHash(result.fixture.source), refs: [["source", "sql"]] });
  add({ lane: 2, kind: "oneshot", parents: [root], text: "One-shot translation", full: "One-shot translation, written in one go and kept only for comparison", author: agent(result.baseline), authorFull: agentFull(result.baseline), time: started, hash: shortHash(result.baseline.code), tests: tally(result.baseline_tests), testsLabel: "all tests", refs: [["one-shot", "dead"]], key: "baseline", faded: true });
  let tip = root;
  result.attempts.forEach((item, index) => {
    const last = index === result.attempts.length - 1;
    tip = add({ lane: 1, kind: "attempt", parents: [tip], key: `attempt-${item.number}`,
      text: item.number === 1 ? "First Python version" : `Repair ${item.number - 1}${item.changes?.length ? `: ${item.changes[0]}` : ""}`,
      author: agent(item), authorFull: agentFull(item), time: started, hash: shortHash(item.code), tests: { same: item.parity.passed, total: item.parity.total }, testsLabel: "Set A",
      refs: last ? [["repair-loop", "py"]] : [] });
  });
  const edits = revisionEdits(result);
  let head = add({ lane: 0, kind: "merge", parents: [root, tip], revision: 1, key: result.attempts.length ? `attempt-${result.attempts.at(-1).number}` : undefined,
    text: "Revision 1", full: "Revision 1: the repair loop's last version, checked on the tests kept back until the end", author: "ProcParity", time: started, hash: shortHash(result.attempts.at(-1)?.code || "") });
  for (const edit of edits) {
    head = add({ lane: 0, kind: "edit", parents: [head], revision: edit.revision, key: `rev-${edit.revision}`,
      text: `Revision ${edit.revision}${edit.note ? `: ${edit.note}` : ""}`, full: `Revision ${edit.revision}, edited by ${edit.actor}${edit.note ? `: ${edit.note}` : ""}`, author: edit.actor, time: edit.time, hash: shortHash(edit.code) });
  }
  const last = commits[head];
  last.tests = tally(s.tests);
  last.testsLabel = "all tests";
  last.refs.unshift(["HEAD", "head"]);
  for (const item of result.review.filter((entry) => entry.action !== "edit")) {
    const target = commits.find((commit) => commit.revision === item.revision);
    if (target) target.refs.push([`${item.action === "accept" ? "✓" : "✗"} ${item.actor}`, item.action === "accept" ? "same" : "differ", `${item.action === "accept" ? "Accepted" : "Rejected"} by ${item.actor}${item.note ? `: ${item.note}` : ""}`]);
  }
  if (!result.review.some((entry) => entry.action !== "edit" && entry.revision === result.revision)) last.refs.push(["undecided", "wait", "No one has accepted or rejected this revision yet"]);
  return commits;
}

function versionGraph(result, s) {
  const commits = versionCommits(result, s);
  const rows = commits.map((commit, index) => ({ ...commit, index })).reverse();
  const at = new Map(rows.map((row, position) => [row.index, position]));
  const H = 36; const X = (lane) => 14 + lane * 18; const Y = (position) => position * H + H / 2;
  const width = X(LANES.length - 1) + 14;
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", "graph-lines");
  svg.setAttribute("width", width); svg.setAttribute("height", rows.length * H);
  svg.setAttribute("aria-hidden", "true");
  const draw = (tag, attrs) => { const node = document.createElementNS("http://www.w3.org/2000/svg", tag); for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v); svg.append(node); return node; };
  for (const row of rows) {
    for (const parent of row.parents) {
      const child = { x: X(row.lane), y: Y(at.get(row.index)) };
      const base = { x: X(commits[parent].lane), y: Y(at.get(parent)) };
      let d;
      if (child.x === base.x) d = `M${child.x},${child.y} L${base.x},${base.y}`;
      else if (row.lane > commits[parent].lane) d = `M${child.x},${child.y} L${child.x},${base.y - H} C${child.x},${base.y - H / 2} ${base.x},${base.y - H / 2} ${base.x},${base.y}`;
      else d = `M${child.x},${child.y} C${child.x},${child.y + H / 2} ${base.x},${child.y + H / 2} ${base.x},${child.y + H} L${base.x},${base.y}`;
      const lane = Math.max(row.lane, commits[parent].lane);
      draw("path", { d, class: `edge lane-${LANES[lane]}${row.faded ? " faded" : ""}` });
    }
  }
  for (const row of rows) {
    const cx = X(row.lane); const cy = Y(at.get(row.index));
    const dot = draw("circle", { cx, cy, r: row.kind === "merge" || row.refs.some(([, kind]) => kind === "head") ? 5.5 : 4.5, class: `node lane-${LANES[row.lane]} ${row.kind}` });
    if (row.refs.some(([, kind]) => kind === "head")) dot.classList.add("head");
  }

  const pairs = new Set(versionPairs(result).map((pair) => pair.key));
  const body = el("tbody");
  for (const row of rows) {
    const tr = el("tr");
    if (row.faded) tr.classList.add("faded");
    const desc = append(el("td", undefined, "graph-desc"), ...row.refs.map(([label, kind, hint]) => { const ref = el("span", label, `ref ${kind}`); if (hint) ref.title = hint; return ref; }), el("span", row.text, "graph-text"));
    desc.title = row.full || row.text;
    const tests = row.tests && row.tests.total
      ? append(el("span", undefined, `graph-tests ${row.tests.same === row.tests.total ? "same" : "differ"}`), icon(row.tests.same === row.tests.total ? "checkCircle" : "xCircle"), `${row.tests.same}/${row.tests.total}`)
      : el("span", "—", "faint");
    if (row.tests?.total) tests.title = `${row.tests.same} of ${row.tests.total} ${row.testsLabel === "Set A" ? "tests used while writing" : row.testsLabel} gave the same result as the SQL`;
    const hash = el("code", row.hash, "graph-hash");
    hash.title = "Short fingerprint of this version's code. The same code always gets the same fingerprint.";
    append(tr, el("td", undefined, "graph-lane-cell"), desc, append(el("td"), tests), append(el("td", undefined, "graph-date"), stamp(row.time)), (() => { const cell = el("td", row.author, "graph-author"); cell.title = row.authorFull || row.author; return cell; })(), append(el("td"), hash));
    const open = row.kind === "sql" ? () => go("code") : row.key && pairs.has(row.key) ? () => { compareKey = row.key; go("attempts", "#compare-pick"); document.getElementById("compare")?.scrollIntoView({ block: "start" }); } : null;
    if (open) {
      tr.tabIndex = 0; tr.classList.add("clickable");
      tr.title = row.kind === "sql" ? "Open the original SQL" : "Show what changed in this version";
      tr.addEventListener("click", open);
      tr.addEventListener("keydown", (event) => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); open(); } });
    }
    if (row.key && row.key === compareKey) tr.setAttribute("aria-current", "true");
    body.append(tr);
  }
  const head = append(el("thead"), append(el("tr"), ...["Graph", "Description", "Tests", "Date", "Author", "Version"].map((label) => el("th", label))));
  const tableNode = append(el("table", undefined, "graph-table"), head, body);
  tableNode.style.setProperty("--graph-w", `${width}px`);
  tableNode.style.setProperty("--row-h", `${H}px`);
  const wrap = append(el("div", undefined, "graph-wrap"), tableNode, svg);
  wrap.style.setProperty("--row-h", `${H}px`);
  const legend = append(el("p", undefined, "graph-legend hint"),
    el("span", undefined, "key main"), "Revisions", el("span", undefined, "key repair"), "Repair loop", el("span", undefined, "key oneshot"), "One-shot (never shipped)",
    el("span", "Click a row to see what changed in it.", "faint"));
  return append(el("section", undefined, "panel"), append(el("div", undefined, "panel-head"), append(el("h2"), icon("history"), "Version graph", el("span", String(commits.length), "badge"))), wrap, legend);
}

/** Every version of the Python in order, and each neighbouring pair as a comparison. */
function versionPairs(result) {
  const versions = [
    { key: "baseline", label: "One-shot translation", code: result.baseline.code },
    ...result.attempts.map((attempt) => ({ key: `attempt-${attempt.number}`, label: `Attempt ${attempt.number}`, code: attempt.code })),
  ];
  for (const edit of revisionEdits(result)) versions.push({ key: `rev-${edit.revision}`, label: `Revision ${edit.revision} (edited by ${edit.actor})`, code: edit.code });
  const last = versions.at(-1);
  if (result.candidate.code.trim() !== last.code.trim()) versions.push({ key: "current", label: `Current Python (revision ${result.revision})`, code: result.candidate.code });
  const pairs = versions.slice(1).map((version, index) => ({ key: version.key, from: versions[index], to: version }));
  if (versions.length > 2) pairs.push({ key: "overall", from: versions[0], to: versions.at(-1) });
  return pairs;
}

function compareVersions(result) {
  const pairs = versionPairs(result);
  const changed = pairs.filter((pair) => pair.from.code.trim() !== pair.to.code.trim() && pair.key !== "overall");
  const pair = pairs.find((item) => item.key === compareKey) || changed.at(-1) || pairs.at(-1);
  const chooser = el("select");
  chooser.id = "compare-pick";
  chooser.setAttribute("aria-label", "Versions to compare");
  for (const item of pairs) {
    const option = el("option", item.key === "overall" ? `Whole journey: ${item.from.label} → ${item.to.label}` : `${item.from.label} → ${item.to.label}`);
    option.value = item.key;
    chooser.append(option);
  }
  chooser.value = pair.key;
  chooser.style.width = "auto";
  chooser.addEventListener("change", () => { compareKey = chooser.value; go("attempts", "#compare-pick"); });
  const controls = append(el("div", undefined, "actions"), toggle("Show changes only", onlyChanges, (next) => { onlyChanges = next; compareKey = pair.key; go("attempts", ".switch"); }), chooser);
  const section = append(el("section", undefined, "panel"), append(el("div", undefined, "panel-head"), el("h2", "What changed in the Python"), controls),
    spaced(diffView(pair.from.code, pair.to.code, [`Before: ${pair.from.label}`, `After: ${pair.to.label}`], onlyChanges, `${result.routine.name}.py`), 0));
  section.id = "compare";
  return section;
}

const ACTORS = {
  checker: { name: "ProcParity", tag: "verifier", avatar: "checker" },
  gemini: { name: "Gemini", tag: "coding agent", avatar: "agent", glyph: "sparkle" },
  prepared: { name: "Prepared translation", tag: "demo", avatar: "agent", glyph: "code" },
  human: { name: "Reviewer", tag: "human", avatar: "human", glyph: "user" },
};
function actorFor(origin = "") {
  if (/human|edit/i.test(origin)) return ACTORS.human;
  return /gemini/i.test(origin) ? ACTORS.gemini : ACTORS.prepared;
}

function comment(actor, when, ...body) {
  const avatar = el("span", undefined, `avatar ${actor.avatar}`);
  if (actor.avatar === "checker") { const logo = el("img", undefined, "brand-logo"); logo.src = "/assets/logo.png"; logo.alt = ""; avatar.append(logo); }
  else avatar.append(icon(actor.glyph));
  return append(el("li"), avatar,
    append(el("article", undefined, "comment"),
      append(el("header"), el("strong", actor.name), el("span", actor.tag, "tag"), el("span", when, "faint")),
      append(el("div", undefined, "comment-body"), ...body)));
}

/** A red/green block: what the Python gave against what the SQL gave. */
function suggestion(row) {
  const expected = outcome(row.expected); const actual = outcome(row.actual);
  return append(el("div", undefined, "suggestion"),
    el("div", `${row.id} · ${row.purpose} · input ${args(row)}`, "suggestion-head"),
    el("div", `− Python gave   ${actual}`, "line-del"),
    el("div", `+ SQL gave      ${expected}`, "line-add"));
}

function thread(result, s) {
  const list = el("ol", undefined, "thread");
  const pairs = new Set(versionPairs(result).map((pair) => pair.key));
  const compareButton = (number) => (pairs.has(`attempt-${number}`)
    ? button(number === 1 ? "Compare with the one-shot translation" : `Show what changed from attempt ${number - 1}`,
      () => { compareKey = `attempt-${number}`; go("attempts", "#compare-pick"); document.getElementById("compare")?.scrollIntoView({ block: "start" }); }, "button small", "diff")
    : null);
  for (const item of result.attempts) {
    const actor = actorFor(item.origin);
    const label = `Attempt ${item.number}`;
    list.append(comment(actor, label,
      el("p", item.number === 1 ? "Wrote the first version of the Python." : `Repaired the Python after the differences above.`),
      item.changes?.length ? el("p", item.changes.join(" "), "muted") : null,
      item.repair_error ? el("p", `Repair failed: ${item.repair_error}`, "line-del") : null,
      append(el("div", undefined, "actions"), compareButton(item.number), disclosure("Show this version's Python", el("pre", item.code, "json")))));
    const failing = (item.failures || []).filter((row) => !row.passed);
    const ok = item.parity.passed === item.parity.total;
    if (ok) {
      list.append(comment(ACTORS.checker, `checked ${label.toLowerCase()}`,
        append(el("p", undefined, "verdict-line same"), icon("checkCircle"), `Verified. All ${item.parity.total} tests used while writing give the same result as the SQL.`)));
    } else {
      const differ = item.parity.total - item.parity.passed;
      list.append(comment(ACTORS.checker, `checked ${label.toLowerCase()}`,
        append(el("p", undefined, "severity"), icon("alert"), el("strong", `${plural(differ, "test")} ${differ === 1 ? "differs" : "differ"}`), el("span", "|", "faint"), el("span", undefined, "dot differ"), "Must fix"),
        el("p", "The Python gives a different result from the SQL. These tests were sent back for a repair.", "muted"),
        ...failing.slice(0, 3).map(suggestion),
        failing.length > 3 ? el("p", `and ${failing.length - 3} more`, "hint") : null));
    }
  }
  if (s.unseen.length) {
    const same = s.unseen.filter((row) => row.passed).length;
    const ok = same === s.unseen.length;
    list.append(comment(ACTORS.checker, "final check",
      append(el("p", undefined, `verdict-line ${ok ? "same" : "differ"}`), icon(ok ? "checkCircle" : "xCircle"),
        `${ok ? "Verified." : "Not verified."} ${same} of ${s.unseen.length} tests kept back until the end give the same result. The Python never saw these tests.`),
      ...s.unseen.filter((row) => !row.passed).slice(0, 3).map(suggestion)));
  }
  return list;
}

function attemptsView(result, s) {
  const intro = el("p", "Each round ran the tests used while writing. When a result differed, the failing tests went back for a fix, then everything ran again.", "hint");
  intro.style.marginBottom = "16px";
  return append(el("div", undefined, "stack"),
    versionGraph(result, s),
    append(el("section", undefined, "panel"), append(el("div", undefined, "panel-head"), append(el("h2"), "How the Python got here", el("span", String(result.attempts.length), "badge"))), intro, thread(result, s)),
    compareVersions(result),
    panel("One-shot translation for comparison", el("p", `${result.baseline.origin}. Written in one go with no tests and no repair.`, "hint"), spaced(disclosure("Show its Python", el("pre", result.baseline.code, "json")), 8)),
    panel("Gemini calls", result.model_calls.length ? modelTable(result.model_calls) : el("p", "None. This run used the prepared translation.", "muted")));
}

/* ---------- step: decision ---------- */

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
  reviewer.value = rememberedName();
  const assigned = record.reviewer || "";
  const isAssigned = () => !assigned || reviewer.value.trim().toLowerCase() === assigned.toLowerCase();
  const note = el("textarea"); note.rows = 2; note.maxLength = 1000; note.id = "decision-note";
  const editorName = el("input"); editorName.maxLength = 120; editorName.id = "editor-name"; editorName.autocomplete = "name";
  editorName.value = rememberedName();
  const editNote = el("input"); editNote.maxLength = 1000; editNote.id = "edit-note";
  const noteRequired = result.mode === "gemini";
  const owner = result.fixture?.release?.owner;
  const editor = el("textarea"); editor.rows = 16; editor.spellcheck = false; editor.value = result.candidate.code; editor.id = "editor";

  const gate = el("ul", undefined, "gate");
  const blockerHead = el("summary");
  const blockers = append(el("details", undefined, "blockers"), blockerHead, gate);
  blockers.open = true;
  const conditions = () => [
    [s.differing.length === 0, s.differing.length ? `${plural(s.differing.length, "test")} still ${s.differing.length === 1 ? "differs" : "differ"} from the SQL` : "Every test gives the same result as the SQL"],
    [s.unseen.length > 0, s.unseen.length ? `${plural(s.unseen.length, "test")} kept back until the end also ran` : "No tests were kept back until the end"],
    [checks.every((item) => item.checked), required.length ? `${plural(required.length, "warning")} below ${checks.every((item) => item.checked) ? "acknowledged" : "must be acknowledged"}` : "No warnings need acknowledging"],
    [reviewer.value.trim().length > 0, reviewer.value.trim() ? "Reviewer named" : "Enter your name as the reviewer"],
    ...(assigned ? [[isAssigned(), isAssigned() ? `You are the assigned reviewer (${assigned})` : `Assigned to ${assigned}: only they can accept or reject`]] : []),
    ...(noteRequired ? [[note.value.trim().length > 0, note.value.trim() ? "Decision note written" : "Write a decision note for the change ticket"]] : []),
  ];
  const editing = (action) => action === "edit";
  const fields = (action) => editing(action)
    ? { name: editorName, nameWhere: "Decision › Edit the Python › Your name", note: editNote, noteWhere: "Decision › Edit the Python › What you changed" }
    : { name: reviewer, nameWhere: "Decision › Your name", note, noteWhere: "Decision › Note",
        flags: checks.find((item) => !item.checked) || checks[0], flagsWhere: "Decision › Warnings" };
  const send = (action) => {
    const target = fields(action);
    if (editing(action) && !editorName.value.trim()) {
      fixIt({ title: "Add your name to save the edit", text: "Every edit is recorded with who made it.", field: editorName, where: target.nameWhere });
      return;
    }
    rememberName(target.name.value);
    sendReview({
      action, revision: result.revision, note: editing(action) ? editNote.value : note.value, actor: target.name.value,
      acknowledgments: checks.filter((item) => item.checked).map((item) => item.value),
      ...(editing(action) ? { code: editor.value } : {}),
    }, { ...target, owner });
  };
  const accept = button("Accept this Python", () => send("accept"), "button primary", "check");
  const reject = button("Reject", () => send("reject"), "button reject");
  const update = () => {
    const list = conditions();
    gate.replaceChildren(...list.map(([ok, text]) => append(el("li", undefined, ok ? "ok" : "no"), icon(ok ? "checkCircle" : "xCircle"), el("span", text))));
    const open = list.filter(([ok]) => !ok).length;
    blockerHead.replaceChildren(el("span", open ? `${plural(open, "blocker")} to act on before accepting` : "Nothing blocks accepting"),
      el("span", open ? "Blocks accept" : "Ready to accept", `pill ${open ? "differ" : "same"}`));
    accept.disabled = !list.every(([ok]) => ok);
    reject.disabled = !reviewer.value.trim() || !isAssigned() || (noteRequired && !note.value.trim());
    handover.hidden = isAssigned();
  };
  const handover = append(el("p", undefined, "handover"), icon("info"), el("span", `This run is assigned to ${assigned}. Enter their name if you are ${assigned}, or reassign it to yourself.`),
    button("Reassign to me", () => {
      if (!reviewer.value.trim()) { fixIt({ title: "Enter your name first", text: "The run is reassigned to the name in Your name.", field: reviewer, where: "Decision › Your name" }); return; }
      rememberName(reviewer.value); assignTo(reviewer.value, reviewer);
    }, "button"));
  for (const input of checks) input.addEventListener("change", update);
  reviewer.addEventListener("input", update);
  note.addEventListener("input", update);
  update();

  const decide = panel("Decision");
  if (s.decision) {
    decide.append(append(el("p", undefined, `decided ${s.decision.action}`), icon(s.decision.action === "accept" ? "checkCircle" : "xCircle"),
      `${s.decision.action === "accept" ? "Accepted" : "Rejected"} by ${s.decision.actor || "a reviewer"}, ${new Date(s.decision.time).toLocaleString()}${s.decision.note ? `. Note: ${s.decision.note}` : ""}`));
  }
  if (s.decision?.action === "accept") {
    decide.append(spaced(el("p", "Download the release bundle: the accepted Python as ready modules for psycopg and SQLAlchemy, a pytest file that replays every test against PostgreSQL, the SQL, and the evidence report.", "hint")),
      spaced(append(el("div", undefined, "actions"),
        ...[["md", "Download bundle (Markdown report)"], ["pdf", "Download bundle (PDF report)"]].map(([format, label]) => {
          const link = append(el("a", undefined, "button"), icon("download"), label); link.href = `/api/runs/${record.id}/export?format=${format}`; return link;
        }))));
  } else {
    decide.append(spaced(blockers, s.decision ? 12 : 0));
    if (result.flags.length) decide.append(spaced(el("h3", "Warnings"), 6), spaced(flagList, 8));
    if (result.review_notes.length) decide.append(spaced(disclosure("Gemini's notes for the reviewer", ...result.review_notes.map((item) => el("p", item)))));
    if (result.review_notes_error) decide.append(spaced(el("p", result.review_notes_error, "hint")));
    decide.append(append(el("div", undefined, "decision-form"),
      append(el("label", undefined, "field"), "Your name", reviewer), handover,
      append(el("label", undefined, "field"), append(el("span"), "Note ", el("span", noteRequired ? "(required for Gemini runs, saved on the change ticket)" : "(optional, saved with the decision)", "hint")), note),
      append(el("div", undefined, "actions"), accept, reject)));
  }

  const edit = panel("Edit the Python",
    el("p", "Change the Python and every test runs again on fresh databases. The edit is saved as a new revision.", "hint"),
    spaced(disclosure("Open the editor", append(el("label", undefined, "field"), "Python", editor),
      spaced(append(el("div", undefined, "edit-meta"),
        append(el("label", undefined, "field"), append(el("span"), "Your name ", el("span", "(recorded as the editor)", "hint")), editorName),
        append(el("label", undefined, "field"), append(el("span"), "What you changed ", el("span", "(optional)", "hint")), editNote)), 12),
      spaced(el("p", owner ? `After the rerun, someone other than you and the owner (${owner}) reviews the new revision.` : "After the rerun, someone other than you reviews the new revision.", "hint"), 8),
      spaced(append(el("div", undefined, "actions"), button("Save and rerun all tests", () => send("edit"), "button primary")), 10)), 10));

  const historyPanel = panel("Decision history", result.review.length
    ? table(["When", "Revision", "Decision", "Reviewer", "Note"], result.review.map((item) => [
      new Date(item.time).toLocaleString(), String(item.revision), { accept: "Accepted", reject: "Rejected", edit: "Edited" }[item.action] || item.action, item.actor || "—", item.note || "—"]))
    : el("p", "No decisions yet.", "muted"));
  return append(el("div", undefined, "stack"), decide, edit, historyPanel);
}

const views = { code: codeView, tests: testsView, differences: differencesView, attempts: attemptsView, decision: decisionView };

/** Match a review error from the server to the control that fixes it. */
function reviewFix(message, target, action) {
  const verb = action === "edit" ? "save the edit" : `record the ${action === "accept" ? "acceptance" : "rejection"}`;
  if (/enter your name/i.test(message)) return { title: `Add your name to ${verb}`, text: "Every review action is recorded with who took it.", field: target.name, where: target.nameWhere };
  if (/cannot review their own/i.test(message)) return { title: "Ask a different reviewer", text: `The owner${target.owner ? ` (${target.owner})` : ""} and whoever edited this revision cannot accept or reject it. Enter another reviewer's name.`, field: target.name, where: target.nameWhere };
  if (/assigned to .* for review/i.test(message)) return { title: "Someone else is assigned", text: message, field: target.name, where: "Run header › Reviewer, or Decision › Your name" };
  if (/decision note/i.test(message)) return { title: "Write a decision note", text: "Gemini runs record why on the change ticket.", field: target.note, where: target.noteWhere };
  if (/acknowledge/i.test(message) && target.flags) return { title: "Tick the warnings first", text: "Each required warning needs a tick to show you read it.", field: target.flags, where: target.flagsWhere };
  if (/passing results on both sets/i.test(message)) return { title: "Some tests still differ", text: "Only a revision that matches on every test can be accepted. Fix the Python or reject it.", where: "Differences", actionLabel: "Open Differences", action: () => go("differences") };
  if (/candidate changed|reload the run/i.test(message)) return { title: "This run changed while you were reviewing", text: "Reload it to review the latest revision.", where: "Decision", actionLabel: "Reload the run", action: () => selectRun(record.id, "decision") };
  if (/wait for the current operation/i.test(message)) return { title: "The tests are still rerunning", text: "Try again when the results are in; a notification appears then." };
  return { title: `Could not ${verb}`, text: message };
}

async function sendReview(payload, target = {}) {
  if (busy) return;
  const id = record.id;
  const token = version;
  busy = true;
  setNotice();
  try {
    const next = await api(`/api/runs/${id}/review`, { method: "POST", body: JSON.stringify(payload) });
    if (token === version) {
      record = next;
      lastState.set(id, next.state);
      if (next.result) runDetails.set(id, { ...summarize(next.result), result: next.result });
      renderRun();
      if (payload.action === "accept") notify({ kind: "same", title: "Accepted", text: "The evidence is ready to download.", actionLabel: "Open the download", action: () => go("decision") });
      else if (payload.action === "reject") notify({ kind: "differ", title: "Rejected", text: "Edit the Python to try again, or start a new check." });
      else if (payload.action === "edit") notify({ kind: "info", title: "Saved. Rerunning all tests", text: "A notification appears when the results are in." });
      if (next.state === "editing") pollTimer = setTimeout(() => refreshRun(id, token), 900);
      refreshList().catch(() => {});
    }
  } catch (error) {
    if (token === version) fixIt(reviewFix(error.message, target, payload.action));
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

const PASSWORD_KEY = "procparity.gemini-password";
function geminiPassword() { return $("gemini-password").value; }
function geminiHeaders(payloadMode) {
  return payloadMode === "gemini" && config?.gemini_password ? { "X-Gemini-Password": geminiPassword() } : {};
}

function modeHelp() {
  if (!config) return;
  $("gemini-password-field").hidden = !(config.gemini_password && config.gemini_available && mode() === "gemini");
  $("mode-gemini").disabled = !config.gemini_available;
  if (!config.gemini_available) {
    $("gemini-note").textContent = "Not available: the server has no Gemini key. Add GEMINI_API_KEY and GEMINI_MODEL to .env and restart.";
    if (mode() === "gemini") $("mode-demo").checked = true;
  }
  $("mode-help").textContent = sourceMode === "upload" && !config.gemini_available
    ? "Uploaded routines need Gemini to write their Python, and Gemini is not set up on this server."
    : mode() === "gemini"
      ? "Takes about a minute. Your SQL, tables and starting data are sent to Gemini."
      : "Takes a few seconds. Nothing leaves this machine.";
  $("start").disabled = busy || (sourceMode === "upload" && !config.gemini_available);
  $("start").textContent = busy ? "Starting…" : "Run check";
}

/** The Gemini sparkle: blue-to-purple when a key is configured, grey when not. */
function geminiMark(active) {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("class", `gemini-mark${active ? "" : " off"}`);
  svg.setAttribute("aria-hidden", "true");
  const defs = document.createElementNS(ns, "defs");
  const gradient = document.createElementNS(ns, "linearGradient");
  gradient.id = "gemini-gradient";
  for (const [key, value] of [["x1", "2"], ["y1", "22"], ["x2", "22"], ["y2", "2"], ["gradientUnits", "userSpaceOnUse"]]) gradient.setAttribute(key, value);
  for (const [offset, color] of [["0", "#1c7dff"], ["0.55", "#6c8dff"], ["1", "#c48cff"]]) {
    const stop = document.createElementNS(ns, "stop");
    stop.setAttribute("offset", offset); stop.setAttribute("stop-color", color);
    gradient.append(stop);
  }
  defs.append(gradient);
  const path = document.createElementNS(ns, "path");
  path.setAttribute("d", "M12 2C12.6 7.5 16.5 11.4 22 12C16.5 12.6 12.6 16.5 12 22C11.4 16.5 7.5 12.6 2 12C7.5 11.4 11.4 7.5 12 2Z");
  path.setAttribute("fill", active ? "url(#gemini-gradient)" : "currentColor");
  svg.append(defs, path);
  return svg;
}

function engineStatus() {
  const ok = config.gemini_available;
  $("engine").replaceChildren(geminiMark(ok),
    append(el("span"), el("strong", ok ? "Gemini connected" : "Gemini not set up"), el("small", ok ? "Live translation available" : "Prepared translations only")));
}

for (const node of document.querySelectorAll("[data-icon]")) node.prepend(icon(node.dataset.icon));
for (const id of ["new", "migration-nav", "overview-new"]) $(id).addEventListener("click", () => showSetup(true));
$("overview-batch").addEventListener("click", async (event) => {
  const trigger = event.currentTarget;
  trigger.disabled = true;
  try {
    const started = await api("/api/batches", { method: "POST", body: JSON.stringify({ mode: "demo", mutations: false }) });
    notify({ title: `Started ${plural(started.length, "check")}`, text: "One per sample. Each moves across the board as it finishes." });
    await refreshList();
  } catch (error) {
    setNotice(error.message);
  } finally {
    trigger.disabled = false;
  }
});
$("overview-nav").addEventListener("click", () => showOverview(true));
$("insights-nav").addEventListener("click", () => showInsights("dashboard", true));
$("repos-nav").addEventListener("click", () => showRepos(true));
$("samples-tab").addEventListener("click", () => setSource("sample"));
$("upload-tab").addEventListener("click", () => setSource("upload"));
$("run-search").addEventListener("input", renderRunLinks);

/* ---------- light / dark theme (the choice is applied in <head> before the page paints) ---------- */
const THEME_KEY = "procparity.theme";
function applyTheme(theme, save = true) {
  document.documentElement.dataset.theme = theme;
  const light = theme === "light";
  const toggle = $("theme-toggle");
  toggle.replaceChildren(icon(light ? "sun" : "moon"), el("span", light ? "Light theme" : "Dark theme"), el("span", undefined, "switch-track"));
  toggle.setAttribute("aria-pressed", String(light));
  toggle.setAttribute("aria-label", "Light theme");
  toggle.title = `Switch to the ${light ? "dark" : "light"} theme`;
  if (save) { try { localStorage.setItem(THEME_KEY, theme); } catch { /* private mode */ } }
}
applyTheme(document.documentElement.dataset.theme === "light" ? "light" : "dark", false);
$("theme-toggle").addEventListener("click", () => applyTheme(document.documentElement.dataset.theme === "light" ? "dark" : "light"));

/* ---------- dock "Your runs" left or right (wide screens only) ---------- */
const DOCK_KEY = "procparity.runs-side";
function dockRuns(side, save = true) {
  const right = side === "right";
  document.querySelector(".window").classList.toggle("runs-right", right);
  const dock = $("dock-runs");
  const label = `Move Your runs to the ${right ? "left" : "right"} side`;
  dock.setAttribute("aria-label", label); dock.title = label;
  dock.replaceChildren(icon(right ? "dockLeft" : "dockRight"));
  if (save) { try { localStorage.setItem(DOCK_KEY, side); } catch { /* private mode */ } }
}
let dockSide = "left";
try { dockSide = localStorage.getItem(DOCK_KEY) === "right" ? "right" : "left"; } catch { /* private mode */ }
dockRuns(dockSide, false);
$("dock-runs").addEventListener("click", () => { dockSide = dockSide === "right" ? "left" : "right"; dockRuns(dockSide); });

// Drag the panel's header towards either edge; drop zones light up while dragging.
(() => {
  const handle = $("context-head");
  const zones = ["left", "right"].map((side) => { const zone = el("div", undefined, `dock-zone ${side}`); zone.setAttribute("aria-hidden", "true"); document.body.append(zone); return zone; });
  let drag = null;
  const target = (x) => (x > innerWidth / 2 ? "right" : "left");
  handle.addEventListener("pointerdown", (event) => {
    if (event.button !== 0 || event.target.closest("button") || innerWidth <= 1100) return;
    drag = { x: event.clientX, moved: false };
    handle.setPointerCapture(event.pointerId);
  });
  handle.addEventListener("pointermove", (event) => {
    if (!drag) return;
    if (!drag.moved && Math.abs(event.clientX - drag.x) < 8) return;
    drag.moved = true;
    document.body.classList.add("docking");
    const side = target(event.clientX);
    zones.forEach((zone) => zone.classList.toggle("active", zone.classList.contains(side)));
  });
  const end = (event) => {
    if (!drag) return;
    if (drag.moved) { dockSide = target(event.clientX); dockRuns(dockSide); }
    drag = null;
    document.body.classList.remove("docking");
    zones.forEach((zone) => zone.classList.remove("active"));
  };
  handle.addEventListener("pointerup", end);
  handle.addEventListener("pointercancel", end);
})();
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

/** Match a setup error to the field that fixes it. */
function setupFix(message) {
  const at = (id, where) => ({ field: $(id), where: `New check › ${where}` });
  const rules = [
    [/test inputs|valid JSON/i, () => at("inputs", "3 Optional details › Add your own test inputs")],
    [/owner and change ticket/i, () => at($("owner").value.trim() ? "change-ticket" : "owner", "3 Optional details › Migration owner and Change ticket")],
    [/reviewer/i, () => at("review-by", "3 Optional details › Reviewer")],
    [/require Gemini mode|Gemini configuration/i, () => at("mode-gemini", "2 Who writes the Python?")],
    [/Gemini password/i, () => at("gemini-password", "2 Who writes the Python? › Gemini password")],
    [/schema may define/i, () => at("schema", "1 Routine to migrate › Upload my own › Tables")],
    [/seed sql/i, () => at("seed", "1 Routine to migrate › Upload my own › Starting data")],
    [/CREATE FUNCTION|PL\/pgSQL|routine identifier|SQL routine/i, () => at("source", "1 Routine to migrate › Upload my own › Routine")],
  ];
  const match = rules.find(([pattern]) => pattern.test(message));
  return { title: "Could not start the check", text: message, ...(match ? match[1]() : {}) };
}

$("create").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (busy) return;
  busy = true; modeHelp(); setNotice();
  try {
    const payload = { mode: mode(), mutations: $("mutations").checked, owner: $("owner").value, change_ticket: $("change-ticket").value, reviewer: $("review-by").value };
    const extra = $("inputs").value.trim();
    if (extra) {
      try { payload.tests = JSON.parse(extra); } catch { throw new Error("Your test inputs are not valid JSON. Check brackets and quotes."); }
      if (!Array.isArray(payload.tests)) throw new Error("Test inputs must be a list, starting with [ and ending with ].");
    }
    if (sourceMode === "sample") payload.sample_id = document.querySelector('input[name="sample"]:checked')?.value;
    else Object.assign(payload, { title: $("title").value, source: $("source").value, schema_sql: $("schema").value, seed: $("seed").value, ordered: $("ordered").checked });
    if (payload.mode === "gemini" && config.gemini_password && !geminiPassword()) {
      fixIt({ title: "Enter the Gemini password", text: "Gemini mode on this server is protected so nobody else can spend its quota.",
        field: $("gemini-password"), where: "New check › 2 Who writes the Python? › Gemini password" });
      return;
    }
    if (payload.mode === "gemini" && (!payload.owner.trim() || !payload.change_ticket.trim())) {
      fixIt({ title: "Add the migration owner and change ticket", text: "Gemini runs are recorded against a change ticket.",
        field: payload.owner.trim() ? $("change-ticket") : $("owner"), where: "New check › 3 Optional details › Migration owner and Change ticket" });
      return;
    }
    if (payload.mode === "gemini" && !payload.reviewer.trim()) {
      fixIt({ title: "Name the reviewer", text: "Gemini runs need someone other than the owner to accept or reject them.",
        field: $("review-by"), where: "New check › 3 Optional details › Reviewer" });
      return;
    }
    if (payload.reviewer.trim() && payload.reviewer.trim().toLowerCase() === payload.owner.trim().toLowerCase()) {
      fixIt({ title: "Pick a different reviewer", text: "The migration owner can't approve their own change.", field: $("review-by"), where: "New check › 3 Optional details › Reviewer" });
      return;
    }
    const created = await api("/api/runs", { method: "POST", body: JSON.stringify(payload), headers: geminiHeaders(payload.mode) });
    if (payload.mode === "gemini" && config.gemini_password) { try { sessionStorage.setItem(PASSWORD_KEY, geminiPassword()); } catch { /* private mode */ } }
    lastState.set(created.id, created.state);
    notify({ kind: "info", title: `Started: ${created.title}`, text: payload.mode === "gemini" ? "Gemini is writing the Python. This takes about a minute." : "Running both versions. This takes a few seconds." });
    busy = false;
    await selectRun(created.id);
    $("main").focus();
  } catch (error) {
    fixIt(setupFix(error.message));
  } finally {
    busy = false; modeHelp();
  }
});

async function initialize() {
  config = await api("/api/config");
  engineStatus();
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
  try { $("gemini-password").value = sessionStorage.getItem(PASSWORD_KEY) || ""; } catch { /* private mode */ }
  modeHelp();
  restoring = true;
  try { await openFromUrl(); } finally { restoring = false; }
}

// Show whatever the address bar names, without adding a history entry.
async function openFromUrl() {
  const params = new URLSearchParams(location.search);
  let run = (params.get("run") || "").toLowerCase();
  if (/^[0-9a-f]{7,31}$/.test(run)) {  // a short run ID, like a commit hash
    run = runs.find((item) => item.id.startsWith(run))?.id || await api(`/api/runs/${run}`).then((found) => found.id, () => "");
    if (!run) { showOverview(); notify({ kind: "differ", title: "No run has that ID", text: `Check the ID in the address, or search for the run by name.`, where: "Your runs › Find a run", actionLabel: "Search runs", action: () => $("run-search").focus() }); return; }
  }
  if (run && /^[0-9a-f]{32}$/.test(run)) {
    if (run === selected && record?.result) go(stepFrom(params.get("view")) || "code");
    else await selectRun(run, stepFrom(params.get("view")) || undefined);
  } else if (/^[0-9a-f]{7,32}$/.test(params.get("repo") || "")) {
    await showRepo(params.get("repo"));
  } else if (params.get("page") === "repos") {
    await showRepos();
  } else if (params.get("page") === "insights") {
    await showInsights(params.get("tab") === "audit" ? "audit" : "dashboard");
  } else if (params.get("new")) {
    showSetup();
    if (params.get("new") === "gemini" && config.gemini_available) { $("mode-gemini").checked = true; modeHelp(); }
  } else showOverview();
}

window.addEventListener("popstate", () => {
  restoring = true;
  openFromUrl().catch((error) => setNotice(error.message)).finally(() => { restoring = false; });
});

setInterval(() => { for (const node of document.querySelectorAll("time[data-rel]")) node.textContent = when(node.dateTime); }, 60000);

const SHORTCUTS = "/ find a run · n new check · [ and ] previous or next step · Esc clear the search";
document.addEventListener("keydown", (event) => {
  if (event.defaultPrevented || event.ctrlKey || event.metaKey || event.altKey) return;
  const search = $("run-search");
  if (event.key === "Escape" && event.target === search) {
    if (search.value) { search.value = ""; renderRunLinks(); } else search.blur();
    return;
  }
  if (event.target.closest?.("input, textarea, select, [contenteditable=true]")) return;
  if (event.key === "/") { event.preventDefault(); search.focus(); search.select(); }
  else if (event.key === "n") { event.preventDefault(); showSetup(true); }
  else if (event.key === "?") notify({ kind: "info", title: "Keyboard shortcuts", text: SHORTCUTS });
  else if ((event.key === "[" || event.key === "]") && page === "run-view" && record?.result) {
    const index = STEPS.findIndex(([key]) => key === view);
    const next = STEPS[(index + (event.key === "]" ? 1 : STEPS.length - 1)) % STEPS.length][0];
    go(next);
  }
});

initialize().catch((error) => setNotice(`Could not reach the ProcParity server: ${error.message}`));
