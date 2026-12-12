"""One-shot translation vs ProcParity, per routine, from an evaluation's results.csv.

    python eval/compare.py eval/results/live-flash --model gemini-3.5-flash \
        --input-usd 1.50 --output-usd 9.00 --price-note "list price reported Dec 2026"

Writes comparison.md beside the CSV. Cost is an estimate from recorded tokens; output tokens
include reasoning tokens. Free-tier keys were not billed.
"""
import argparse
import csv
from collections import defaultdict
from pathlib import Path
from statistics import mean


def number(value):
    return None if value in ("", None) else float(value)


def pct(values):
    values = [value for value in values if value is not None]
    return f"{100 * mean(values):.0f}%" if values else "—"


def money(tokens_in, tokens_out, args):
    if args.input_usd is None or args.output_usd is None:
        return "—"
    return f"${(tokens_in * args.input_usd + tokens_out * args.output_usd) / 1_000_000:.4f}"


def build(args):
    rows = list(csv.DictReader((args.folder / "results.csv").open()))
    complete = [row for row in rows if row["status"] == "complete"]
    groups = defaultdict(list)
    for row in complete:
        groups[row["sample"]].append(row)
    lines = [
        f"# One-shot vs ProcParity ({args.model})", "",
        f"{len(complete)} of {len(rows)} runs completed; figures are means over completed repeats. "
        "One-shot is the model's first translation, written with no tests and never repaired. "
        "ProcParity is the same model with characterization tests and up to three repairs. "
        "Both are scored on the same tests, including the kept-back set and generated boundaries.", "",
        "| Routine | Tier | Runs | One-shot parity | ProcParity parity | Kept-back parity | Full parity runs | Repairs | "
        "One-shot time | ProcParity time | One-shot cost | ProcParity cost |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    totals = defaultdict(float)
    for sample, group in groups.items():
        size = len(group)
        tokens = {key: sum(number(row[key]) or 0 for row in group) / size
                  for key in ("baseline_tokens_in", "baseline_tokens_out", "pipeline_tokens_in", "pipeline_tokens_out")}
        for key, value in tokens.items():
            totals[key] += value * size
        full = sum(row["no_manual_fixes"] == "True" for row in group)
        lines.append(
            f"| {sample} | {group[0]['tier']} | {size} | {pct(number(row['baseline_parity']) for row in group)} | "
            f"{pct(number(row['pipeline_parity']) for row in group)} | {pct(number(row['pipeline_b']) for row in group)} | "
            f"{full}/{size} | {mean(number(row['repairs']) for row in group):.1f} | "
            f"{mean(number(row['baseline_ms']) for row in group) / 1000:.0f} s | "
            f"{mean(number(row['pipeline_ms']) for row in group) / 1000:.0f} s | "
            f"{money(tokens['baseline_tokens_in'], tokens['baseline_tokens_out'], args)} | "
            f"{money(tokens['pipeline_tokens_in'], tokens['pipeline_tokens_out'], args)} |"
        )
    if complete:
        full = sum(row["no_manual_fixes"] == "True" for row in complete)
        one_shot_full = sum(number(row["baseline_parity"]) == 1 for row in complete)
        assurance = sum(row["false_assurance"] == "True" for row in complete)
        empty_b = sum(number(row["pipeline_b"]) is None for row in complete)
        lines += [
            "",
            f"- **Full parity:** ProcParity {full}/{len(complete)} runs, one-shot {one_shot_full}/{len(complete)}.",
            f"- **Mean parity:** one-shot {pct(number(row['baseline_parity']) for row in complete)}, "
            f"ProcParity {pct(number(row['pipeline_parity']) for row in complete)}.",
            f"- **Perfect on the tests used while writing, but a kept-back test failed:** {assurance} run(s). "
            "These are the cases a review of Set A alone would have passed.",
            f"- **Runs with an empty kept-back set:** {empty_b}.",
            f"- **Estimated cost for all completed runs:** one-shot {money(totals['baseline_tokens_in'], totals['baseline_tokens_out'], args)}, "
            f"ProcParity {money(totals['pipeline_tokens_in'], totals['pipeline_tokens_out'], args)}"
            + (f" ({args.price_note}: ${args.input_usd} / ${args.output_usd} per million input / output tokens)." if args.price_note else "."),
        ]
    failed = [row for row in rows if row["status"] != "complete"]
    if failed:
        lines += ["", "Runs that did not complete:", ""]
        lines += [f"- {row['sample']} #{row['repeat']}: {row['error'][:160]}" for row in failed]
    lines.append("")
    (args.folder / "comparison.md").write_text("\n".join(lines))
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--model", default="Gemini")
    parser.add_argument("--input-usd", type=float)
    parser.add_argument("--output-usd", type=float)
    parser.add_argument("--price-note", default="")
    print(build(parser.parse_args()))


if __name__ == "__main__":
    main()
