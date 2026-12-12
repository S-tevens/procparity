"""A self-contained one-page dashboard for a batch of parity checks."""
from datetime import datetime, timezone
from html import escape

from .evidence import parity


def verdict(result):
    if any(not row["passed"] for row in result["tests"]):
        return "DIFFERS", "differ"
    if not any(row["group"] == "B" for row in result["tests"]):
        return "NO HOLDOUT", "wait"
    return "MATCHES", "same"


def tape(rows):
    cells = []
    for group in "AB":
        for row in (item for item in rows if item["group"] == group):
            state = "same" if row["passed"] else "differ"
            title = escape(f"{row['id']}: {row['purpose']} ({'same' if row['passed'] else 'different'})")
            cells.append(f'<i class="{state}{" kept" if group == "B" else ""}" title="{title}"></i>')
        if group == "A":
            cells.append('<b aria-hidden="true"></b>')
    return f'<span class="tape">{"".join(cells)}</span>'


def score(rows):
    found = parity(rows)
    return f"{found['passed']}/{found['total']}" if found["total"] else "—"


STYLE = """
:root { color-scheme: dark; --bg:#141518; --panel:#1c1d21; --line:#2e3036; --text:#f4f4f5; --muted:#9b9ca4;
  --same:#4ccf7a; --differ:#f2626b; --wait:#f3c04a; }
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--text); font: 14px/1.5 Inter, "Segoe UI", system-ui, sans-serif; }
main { max-width: 1180px; margin: 0 auto; padding: 32px 24px 56px; }
h1 { font-size: 24px; margin: 0 0 4px; letter-spacing: -0.01em; }
h2 { font-size: 16px; margin: 32px 0 10px; }
.meta { color: var(--muted); margin: 0 0 22px; }
.totals { display: flex; gap: 12px; flex-wrap: wrap; margin-bottom: 22px; }
.totals div { background: var(--panel); border: 1px solid var(--line); border-radius: 10px; padding: 10px 16px; min-width: 150px; }
.totals strong { display: block; font-size: 22px; }
.totals span { color: var(--muted); font-size: 12.5px; }
.wrap { overflow-x: auto; background: var(--panel); border: 1px solid var(--line); border-radius: 12px; }
table { width: 100%; border-collapse: collapse; }
th, td { text-align: left; padding: 10px 14px; border-bottom: 1px solid var(--line); white-space: nowrap; }
th { color: var(--muted); font-weight: 500; font-size: 12.5px; }
tr:last-child td { border-bottom: 0; }
td.num { font-variant-numeric: tabular-nums; }
.pill { font-size: 12px; font-weight: 600; padding: 2px 9px; border-radius: 99px; }
.pill.same { color: var(--same); background: rgba(76,207,122,.13); }
.pill.differ { color: var(--differ); background: rgba(242,98,107,.14); }
.pill.wait { color: var(--wait); background: rgba(243,192,74,.14); }
.tape { display: inline-flex; gap: 3px; align-items: center; }
.tape i { width: 10px; height: 10px; border-radius: 2px; display: inline-block; }
.tape i.same { background: var(--same); } .tape i.differ { background: var(--differ); }
.tape i.kept { outline: 1px dashed rgba(255,255,255,.55); outline-offset: 1px; }
.tape b { width: 1px; height: 14px; background: var(--line); margin: 0 4px; }
.detail { background: var(--panel); border: 1px solid var(--line); border-radius: 12px; padding: 14px 18px; margin-bottom: 10px; }
.detail h3 { font-size: 14px; margin: 0 0 8px; }
.detail p { margin: 4px 0; color: var(--muted); max-width: 90ch; }
.detail p strong { color: var(--text); font-weight: 500; }
code { font-family: "JetBrains Mono", Consolas, monospace; font-size: 12.5px; }
.legend { color: var(--muted); font-size: 12.5px; margin-top: 10px; }
"""


def dashboard(runs, mode="demo"):
    """`runs` is a list of {"name", "result"} or {"name", "error"}."""
    complete = [run for run in runs if "result" in run]
    kinds = [verdict(run["result"])[1] for run in complete]
    rows, details = [], []
    for run in runs:
        name = escape(run["name"])
        if "error" in run:
            rows.append(f'<tr><td>{name}</td><td><span class="pill differ">RUN FAILED</span></td>'
                        f'<td colspan="7">{escape(run["error"])}</td></tr>')
            continue
        result = run["result"]
        label, kind = verdict(result)
        tests = result["tests"]
        cover = result["coverage"]
        mutation = result.get("mutation")
        branches = f"{len(cover['exercised'])}/{cover['total']}" if cover["total"] else "—"
        caught = f"{mutation['killed']}/{mutation['total']}" if mutation and mutation["total"] else "—"
        seconds = result.get("pipeline_ms", 0) / 1000
        rows.append(
            f'<tr><td>{name}</td><td><span class="pill {kind}">{label}</span></td><td>{tape(tests)}</td>'
            f'<td class="num">{score([row for row in tests if row["group"] == "B"])}</td>'
            f'<td class="num">{score(result["baseline_tests"])}</td>'
            f'<td class="num">{branches}</td><td class="num">{caught}</td>'
            f'<td class="num">{len(result["attempts"]) - 1}</td><td class="num">{seconds:.1f} s</td></tr>'
        )
        failing = [row for row in tests if not row["passed"]]
        if failing:
            items = "".join(
                f'<p><strong>{escape(row["id"])} {escape(row["purpose"])}</strong> · input <code>{escape(str(row["args"]))}</code><br>'
                f'{escape(" ".join(row.get("explanation") or ["See the full record for the difference."]))}</p>'
                for row in failing
            )
            details.append(f'<section class="detail"><h3>{name}</h3>{items}</section>')
    stamp = datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC")
    source = {"demo": "prepared demo translations", "gemini": "Gemini translations"}.get(mode, "mixed translations")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>ProcParity batch check</title><style>{STYLE}</style></head>
<body><main>
<h1>ProcParity batch check</h1>
<p class="meta">{len(runs)} routine(s), {source}, {stamp}. Every test ran the original SQL and the Python on a fresh PostgreSQL database.</p>
<div class="totals">
  <div><strong>{kinds.count("same")}</strong><span>Match on every test</span></div>
  <div><strong>{kinds.count("differ")}</strong><span>Give a different result</span></div>
  <div><strong>{kinds.count("wait")}</strong><span>No kept-back tests</span></div>
  <div><strong>{len(runs) - len(complete)}</strong><span>Failed to run</span></div>
</div>
<div class="wrap"><table>
<thead><tr><th>Routine</th><th>Verdict</th><th>Tests (used while writing | kept back)</th><th>Kept back</th>
<th>One-shot</th><th>Branches</th><th>Bugs caught</th><th>Repairs</th><th>Time</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table></div>
<p class="legend">Green: same as the SQL. Red: different. Dashed outline: kept back until the end, never shown while writing or repairing. One-shot: the first translation before any repair.</p>
{"<h2>What differs and why</h2>" + "".join(details) if details else ""}
</main></body></html>
"""
