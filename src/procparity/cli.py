"""procparity check: run parity checks from a terminal or CI and fail the build on any difference.

    procparity check --sample half_cent_fee --fail-on-diff
    procparity check --all-samples --report parity.html
    procparity check routines/*.sql --schema schema.sql --seed seed.sql --mode gemini --fail-on-diff

Each routine gets a fresh PostgreSQL fixture (DATABASE_URL). Exit status: 0 when every check ran,
1 when --fail-on-diff is set and any test differs or a kept-back set is empty, 2 when a run failed.
"""
import argparse
import json
import sys
from pathlib import Path

from .database import FixtureError, validate_sources
from .evidence import parity
from .models import configured
from .pipeline import run_pipeline
from .report import dashboard, verdict
from .samples import catalog, fixture


def load_tests(path):
    if not path:
        return []
    tests = json.loads(Path(path).read_text())
    if not isinstance(tests, list):
        raise SystemExit("--tests must be a JSON list of {args, purpose, branch} objects")
    return tests


def targets(args):
    chosen = [fixture(item["id"]) for item in catalog()] if args.all_samples else []
    chosen += [fixture(key) for key in args.sample or []]
    if args.routines:
        if args.mode != "gemini":
            raise SystemExit("Your own routines need --mode gemini; demo mode covers the bundled samples only.")
        if not (args.schema and args.seed):
            raise SystemExit("Give --schema and --seed for your own routines.")
        schema, seed = Path(args.schema).read_text(), Path(args.seed).read_text()
        for path in args.routines:
            chosen.append({"name": Path(path).stem, "source": Path(path).read_text(), "schema": schema, "seed": seed,
                           "ordered": args.ordered, "tests": load_tests(args.tests)})
    if not chosen:
        raise SystemExit("Name routine files, --sample ID or --all-samples.")
    for item in chosen:
        item.setdefault("release", {"owner": args.owner, "ticket": args.ticket})
    return chosen


def line(name, result):
    sets = {group: parity([row for row in result["tests"] if row["group"] == group]) for group in "AB"}
    baseline = parity(result["baseline_tests"])
    cover = result["coverage"]
    status, _ = verdict(result)
    branches = f"{len(cover['exercised'])}/{cover['total']}" if cover["total"] else "—"
    return (f"{status:<12} {name:<28} A {sets['A']['passed']}/{sets['A']['total']:<3} "
            f"B {sets['B']['passed']}/{sets['B']['total']:<3} one-shot {baseline['passed']}/{baseline['total']:<3} "
            f"branches {branches:<5} repairs {len(result['attempts']) - 1}")


def check(args):
    if args.mode == "gemini" and not configured():
        raise SystemExit("Set GEMINI_MODEL and a Gemini API key to use --mode gemini.")
    runs, failed = [], 0
    for item in targets(args):
        name = item["name"]
        try:
            validate_sources(item["schema"], item["seed"], item["source"])
            result = run_pipeline(item, args.mode, mutations=not args.skip_mutations)
        except (FixtureError, ValueError, SyntaxError) as exc:
            failed += 1
            runs.append({"name": name, "error": str(exc)[:500]})
            print(f"{'RUN FAILED':<12} {name:<28} {str(exc)[:160]}", flush=True)
            continue
        except Exception as exc:  # a model or database outage: record it, keep checking the rest
            failed += 1
            runs.append({"name": name, "error": f"{type(exc).__name__}: {str(exc)[:400]}"})
            print(f"{'RUN FAILED':<12} {name:<28} {type(exc).__name__}", flush=True)
            continue
        result.pop("characterization", None)
        runs.append({"name": name, "result": result})
        print(line(name, result), flush=True)
        if args.verbose:
            for row in result["tests"]:
                if not row["passed"]:
                    print(f"    {row['id']} {row['purpose']}: {' '.join(row.get('explanation') or [])}")
    if args.json:
        Path(args.json).write_text(json.dumps(runs, indent=2, ensure_ascii=False, default=str))
    if args.report:
        Path(args.report).write_text(dashboard(runs, args.mode), encoding="utf-8")
        print(f"Dashboard written to {args.report}")
    differing = [run for run in runs if "result" in run and verdict(run["result"])[1] != "same"]
    print(f"{len(runs) - failed - len(differing)} matched, {len(differing)} need attention, {failed} failed to run.")
    if failed:
        return 2
    return 1 if args.fail_on_diff and differing else 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="procparity", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("check", help="Check one or more routines for parity")
    run.add_argument("routines", nargs="*", help="PL/pgSQL files, one CREATE FUNCTION or PROCEDURE each")
    run.add_argument("--schema", help="CREATE TABLE statements shared by the routines")
    run.add_argument("--seed", help="INSERT statements for the starting data")
    run.add_argument("--tests", help="JSON list of extra inputs: [{\"args\": [...], \"purpose\": \"...\"}]")
    run.add_argument("--ordered", action="store_true", help="Row order is part of the result")
    run.add_argument("--sample", action="append", choices=[item["id"] for item in catalog()])
    run.add_argument("--all-samples", action="store_true")
    run.add_argument("--mode", choices=("demo", "gemini"), default="demo")
    run.add_argument("--owner", default="CI pipeline")
    run.add_argument("--ticket", default="CI")
    run.add_argument("--fail-on-diff", action="store_true", help="Exit 1 when any test differs from PostgreSQL")
    run.add_argument("--skip-mutations", action="store_true")
    run.add_argument("--json", help="Write every result to this JSON file")
    run.add_argument("--report", help="Write a one-page HTML dashboard for all routines")
    run.add_argument("-v", "--verbose", action="store_true", help="Explain each differing test")
    args = parser.parse_args(argv)
    return check(args)


if __name__ == "__main__":
    sys.exit(main())
