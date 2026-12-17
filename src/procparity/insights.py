"""Cross-run summaries: a risk dashboard and an audit trail built from stored runs.

Everything here is derived from what each run already recorded; nothing is estimated.
"""

from datetime import datetime, timedelta, timezone
from statistics import median


def _time(value):
    return datetime.fromisoformat(value) if value else None


def _hours(start, end):
    if not start or not end:
        return None
    return max(0.0, (_time(end) - _time(start)).total_seconds() / 3600)


def _median(values):
    values = [value for value in values if value is not None]
    return round(median(values), 2) if values else None


def people(record):
    """Owner, ticket and assigned reviewer, from the run columns or (older runs) the stored fixture."""
    release = ((record.get("result") or {}).get("fixture") or {}).get("release") or {}
    return {"ref": record["id"][:7], "owner": record.get("owner") or release.get("owner"),
            "ticket": record.get("ticket") or release.get("ticket"), "reviewer": record.get("reviewer")}


def summarize(record):
    """One row per run: what it found and where its review stands."""
    result = record.get("result")
    row = {
        "id": record["id"], **people(record), "title": record["title"], "mode": record["mode"], "state": record["state"],
        "created": record["created"], "updated": record["updated"], "error": record.get("error"),
        "routine": None, "revision": None, "tests": None, "same": None, "unseen": None, "unseen_same": None,
        "differences": 0, "warnings": 0, "uncovered": 0, "survived": 0, "baseline_same": None, "baseline_total": None,
        "decision": None, "status": "failed" if record["state"] == "failed" else "running",
    }
    if not result:
        return row
    tests = result["tests"]
    unseen = [test for test in tests if test["group"] == "B"]
    mutation = result.get("mutation") or {}
    current = [item for item in result["review"] if item["revision"] == result["revision"] and item["action"] != "edit"]
    decision = current[-1] if current else None
    row.update({
        "routine": result["routine"]["name"], "revision": result["revision"],
        "tests": len(tests), "same": sum(test["passed"] for test in tests),
        "unseen": len(unseen), "unseen_same": sum(test["passed"] for test in unseen),
        "differences": sum(not test["passed"] for test in tests),
        "warnings": sum(1 for flag in result["flags"] if flag["required"]),
        "uncovered": len(result["coverage"].get("uncovered") or []),
        "survived": (mutation.get("total") or 0) - (mutation.get("killed") or 0),
        "baseline_same": sum(test["passed"] for test in result["baseline_tests"]),
        "baseline_total": len(result["baseline_tests"]),
        "decision": decision and {k: decision.get(k) for k in ("action", "actor", "time", "note")},
    })
    if decision:
        row["status"] = "accepted" if decision["action"] == "accept" else "rejected"
    else:
        row["status"] = "differs" if row["differences"] else "undecided"
    return row


def audit(record):
    """Every recorded action on one run, oldest first."""
    entries = _audit(record)
    who = people(record)
    for entry in entries:
        entry.update(ref=who["ref"], owner=who["owner"], ticket=who["ticket"], reviewer=who["reviewer"])
    return entries


def _audit(record):
    entries = [{"time": record["created"], "run": record["id"], "title": record["title"],
                "action": "started", "actor": "Gemini" if record["mode"] == "gemini" else "Prepared translation",
                "detail": "Gemini writes the Python" if record["mode"] == "gemini" else "Prepared translation"}]
    result = record.get("result")
    for item in record.get("assignments") or []:
        entries.append({"time": item["time"], "run": record["id"], "title": record["title"], "action": "assigned",
                        "actor": item.get("by") or "Reviewer", "detail": f"Review assigned to {item['reviewer']}"})
    calls = record.get("events") or []
    if calls:
        failed = sum(call.get("status") != "ok" for call in calls)
        entries.append({"time": record["created"], "run": record["id"], "title": record["title"], "action": "model",
                        "actor": "Gemini", "detail": f"{len(calls)} Gemini calls, {failed} retried or failed"})
    if record["state"] == "failed":
        entries.append({"time": record["updated"], "run": record["id"], "title": record["title"], "action": "failed",
                        "actor": "ProcParity", "detail": record.get("error") or "Run failed"})
    if result:
        tests = result["tests"]
        same = sum(test["passed"] for test in tests)
        elapsed = result.get("elapsed_ms") or result.get("pipeline_ms")
        finished = (_time(record["created"]) + timedelta(milliseconds=elapsed)).isoformat() if elapsed else record["updated"]
        entries.append({"time": finished, "run": record["id"], "title": record["title"], "action": "checked",
                        "actor": "ProcParity", "detail": f"{same} of {len(tests)} tests gave the same result as the SQL"})
        for item in result["review"]:
            action = {"accept": "accepted", "reject": "rejected", "edit": "edited"}[item["action"]]
            detail = item.get("note") or ""
            if item["action"] == "edit":
                detail = f"Revision {item['revision']}" + (f": {detail}" if detail else "")
            entries.append({"time": item.get("time") or record["updated"], "run": record["id"], "title": record["title"],
                            "action": action, "actor": item.get("actor") or "Reviewer", "detail": detail,
                            "revision": item["revision"]})
    return entries


def insights(records, now=None):
    now = now or datetime.now(timezone.utc).isoformat()
    runs = [summarize(record) for record in records]
    log = sorted((entry for record in records for entry in audit(record)), key=lambda entry: entry["time"], reverse=True)
    finished = [run for run in runs if run["tests"] is not None]
    latest = {}
    for run in sorted(finished, key=lambda run: run["created"]):
        latest[run["routine"]] = run
    undecided = [run for run in finished if run["status"] in ("undecided", "differs")]
    decided = [run for run in finished if run["decision"]]
    counters = {
        "caught": {"runs": sum(1 for run in finished if run["baseline_same"] < run["baseline_total"]),
                   "items": sum(run["baseline_total"] - run["baseline_same"] for run in finished)},
        "differences": {"runs": sum(1 for run in finished if run["differences"]), "items": sum(run["differences"] for run in finished),
                         "median_hours": _median(_hours(run["created"], run["decision"] and run["decision"]["time"]) for run in finished if run["differences"])},
        "warnings": {"runs": sum(1 for run in undecided if run["warnings"]), "items": sum(run["warnings"] for run in undecided)},
        "uncovered": {"runs": sum(1 for run in finished if run["uncovered"]), "items": sum(run["uncovered"] for run in finished)},
        "survived": {"runs": sum(1 for run in finished if run["survived"]), "items": sum(run["survived"] for run in finished)},
        "undecided": {"runs": len(undecided), "median_hours": _median(_hours(run["created"], now) for run in undecided)},
        "decided": {"runs": len(decided), "median_hours": _median(_hours(run["created"], run["decision"]["time"]) for run in decided)},
        "failed": {"runs": sum(1 for run in runs if run["status"] == "failed")},
    }
    routines = []
    for name, run in sorted(latest.items()):
        history = [item for item in finished if item["routine"] == name]
        if run["status"] == "accepted" and not run["differences"]:
            readiness = "ready"
        elif run["status"] in ("rejected", "differs") or run["differences"]:
            readiness = "blocked"
        else:
            readiness = "review"
        routines.append({"routine": name, "runs": len(history), "latest": run["id"], "title": run["title"], "status": run["status"],
                         "readiness": readiness, "same": run["same"], "tests": run["tests"], "decision": run["decision"],
                         "trend": [round(100 * item["same"] / item["tests"]) if item["tests"] else 0 for item in sorted(history, key=lambda item: item["created"])][-12:]})
    blocked = sum(item["readiness"] == "blocked" for item in routines)
    review = sum(item["readiness"] == "review" for item in routines)
    score = round(100 * (blocked + 0.5 * review) / len(routines)) if routines else 0
    queue = {}
    for run in undecided:
        queue.setdefault(run["reviewer"] or "", []).append(run)
    reviewers = [{"reviewer": name or None, "runs": len(items), "oldest_hours": max(_hours(item["created"], now) for item in items),
                  "ids": [item["id"] for item in sorted(items, key=lambda item: item["created"])][:20]}
                 for name, items in sorted(queue.items(), key=lambda pair: (not pair[0], -len(pair[1]), pair[0].casefold()))]
    return {"runs": runs, "audit": log, "reviewers": reviewers, "counters": counters, "routines": routines,
            "risk": {"score": score, "blocked": blocked, "review": review, "ready": len(routines) - blocked - review, "routines": len(routines)}}
