"""Compare both paths across the bundled fixtures, preserving every attempt."""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

from procparity.evidence import parity
from procparity.models import configured
from procparity.pipeline import run_pipeline
from procparity.samples import catalog, fixture


def usage(calls):
    return {
        "tokens_in": sum(call.get("input_tokens") or 0 for call in calls),
        "tokens_out": sum((call.get("output_tokens") or 0) + (call.get("reasoning_tokens") or 0) for call in calls),
        "cost_usd": (sum(call["estimated_cost_usd"] for call in calls)
                     if calls and all(call["estimated_cost_usd"] is not None for call in calls) else None),
    }


def evaluate(args):
    args.output.mkdir(parents=True, exist_ok=True)
    selected = [sample for sample in catalog() if not args.sample or sample["id"] in args.sample]
    rows, failures = [], []
    with (args.output / "runs.jsonl").open("w") as log:
        for repeat in range(1, args.repeats + 1):
            for sample in selected:
                identity = {"sample": sample["id"], "tier": sample["tier"], "repeat": repeat, "mode": args.mode}
                events = []
                try:
                    result = run_pipeline(
                        fixture(sample["id"]), args.mode, events.append,
                        mutations=not args.skip_mutations, seed=repeat,
                    )
                    log.write(json.dumps({**identity, "result": result, "events": events}) + "\n")
                    sets = {group: parity([row for row in result["tests"] if row["group"] == group])
                            for group in "AB"}
                    baseline = {group: parity([row for row in result["baseline_tests"] if row["group"] == group])
                                for group in "AB"}
                    scores = parity(result["tests"])
                    calls = result["model_calls"]
                    for variant, comparisons in (
                        ("pipeline", result["tests"]), ("baseline", result["baseline_tests"])
                    ):
                        for test in comparisons:
                            if not test["passed"]:
                                failures.append({
                                    **identity, "id": test["id"], "purpose": test["purpose"],
                                    "diff": test["diff"], "variant": variant,
                                })
                    row = {
                        **identity, "status": "complete", "error": "",
                        "pipeline_parity": scores["rate"], "pipeline_a": sets["A"]["rate"],
                        "pipeline_b": sets["B"]["rate"], "baseline_parity": parity(result["baseline_tests"])["rate"],
                        "baseline_a": baseline["A"]["rate"], "baseline_b": baseline["B"]["rate"],
                        "no_manual_fixes": bool(sets["B"]["total"]) and scores["passed"] == scores["total"],
                        "false_assurance": sets["A"]["rate"] == 1 and sets["B"]["rate"] not in (None, 1),
                        "coverage": result["coverage"]["rate"], "coverage_method": result["coverage"]["method"],
                        "mutation_score": result["mutation"]["rate"] if result["mutation"] else None,
                        "repairs": len(result["attempts"]) - 1, "pipeline_ms": result["pipeline_ms"],
                        "baseline_ms": result["baseline_ms"], "reviewer_minutes": None,
                        **{f"pipeline_{name}": value for name, value in usage(
                            [call for call in calls if call["stage"] != "baseline"]
                        ).items()},
                        **{f"baseline_{name}": value for name, value in usage(
                            [call for call in calls if call["stage"] == "baseline"]
                        ).items()},
                    }
                    rows.append(row)
                    print(f"#{repeat} {sample['id']}: {scores['passed']}/{scores['total']}", flush=True)
                except Exception as exc:
                    message = str(exc)[:400]
                    rows.append({**identity, "status": "failed", "error": message})
                    log.write(json.dumps({**identity, "error": message, "events": events}) + "\n")
                    print(f"#{repeat} {sample['id']}: failed ({type(exc).__name__})", flush=True)
                log.flush()

    columns = list(dict.fromkeys(key for row in rows for key in row))
    with (args.output / "results.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    (args.output / "failures.json").write_text(json.dumps(failures, indent=2) + "\n")
    (args.output / "summary.md").write_text(summary(args.mode, rows, failures))
    return 1 if any(row["status"] == "failed" for row in rows) else 0


def range_cell(rows, field):
    values = [row[field] * 100 for row in rows if row[field] is not None]
    if not values:
        return "—"
    return f"{mean(values):.1f}% ({min(values):.1f}–{max(values):.1f}%)"


def summary(mode, rows, failures):
    title = "Authored demonstration evaluation" if mode == "demo" else "Live Gemini evaluation"
    lines = [f"# {title}", ""]
    if mode == "demo":
        lines += ["The baseline and repairs are authored fixtures. These results measure the deterministic demo and PostgreSQL runner.", ""]
    groups = defaultdict(list)
    for row in rows:
        if row["status"] == "complete":
            groups[row["sample"]].append(row)
    lines += [
        f"Completed runs: {sum(map(len, groups.values()))}/{len(rows)}.", "",
        "| Routine | Runs | Baseline parity | Pipeline parity | Held-out parity |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for sample, group in groups.items():
        values = " | ".join(range_cell(group, field) for field in ("baseline_parity", "pipeline_parity", "pipeline_b"))
        lines.append(f"| {sample} | {len(group)} | {values} |")
    all_complete = [row for group in groups.values() for row in group]
    if all_complete:
        lines += ["", f"Full parity without manual fixes: {sum(row['no_manual_fixes'] for row in all_complete)}/{len(all_complete)}.",
                  f"Perfect Set A with at least one Set B failure: {sum(row['false_assurance'] for row in all_complete)}.",
                  f"Recorded failing comparisons: {len(failures)}."]
        easy_medium = [row for row in all_complete if row["tier"] in ("easy", "medium")]
        if easy_medium:
            gain = 100 * mean(row["pipeline_parity"] - row["baseline_parity"] for row in easy_medium)
            lines.append(f"Mean easy/medium parity difference: {gain:+.1f} percentage points.")
    lines += ["", "Reviewer effort requires a timed human review. Automated runs leave that field blank.",
              "See `runs.jsonl` for attempts and `failures.json` for differences.", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("demo", "gemini"), default="demo")
    parser.add_argument("--output", type=Path, default=Path("eval/results"))
    parser.add_argument("--sample", action="append", choices=[item["id"] for item in catalog()])
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--skip-mutations", action="store_true")
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("Provide at least one evaluation repeat")
    if args.mode == "gemini" and not configured():
        parser.error("Configure Gemini before running a live evaluation")
    return evaluate(args)


if __name__ == "__main__":
    raise SystemExit(main())
