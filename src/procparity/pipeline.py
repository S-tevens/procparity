import json
import time
from dataclasses import asdict
from functools import partial

from .config import REPAIR_LIMIT
from .contracts import CaseList, Interpretation, ReviewNotes, TestInput, Translation, case_args
from .database import Database, FixtureError, instrument, static_risks
from .evidence import coverage_report, mutation_report, parity
from .boundary import LIMIT as BOUNDARY_LIMIT, boundary_inputs
from .execution import run_candidate, validate
from .explain import explain
from .models import Gemini, ModelFailure
from .samples import authored_code, held_fixture
from .values import canonical, compare, pack, present, unpack

TRANSLATE = """
Translate the PL/pgSQL behavior into Python. Define migrate(db, args); args is a list in
signature order with PostgreSQL numeric values as Decimal and dates as date objects.
Return a scalar, None for void, or a list of row tuples/lists as required by routine.shape.
Use db.execute(parameterized_sql, params) for fixture reads/writes. It returns a list of rows.
SQL must use one SELECT/INSERT/UPDATE/DELETE at a time, unqualified or public tables,
psycopg %s placeholders, and standard scalar/aggregate functions. Do not invoke the source routine.
fail("SQLSTATE") raises a routine error. SqlError is available to catch broker SQL errors.
Available constructors and constants: Decimal, ROUND_HALF_UP, ROUND_HALF_EVEN,
date, datetime, time, timedelta, timezone, and ordinary builtins such as len, sum, range, zip.
No imports, decorators, annotations, private names, classes, system access, or print.
Preserve NULL semantics, writes, exact Decimal behavior, order when requested, and SQLSTATE.
Write source-line comments and return a line_map with inclusive 1-based ranges and explanations.
Use changes to list decisions versus the prior draft when present.
"""

GENERATE = """
Generate 6 to 10 distinct characterization inputs only. Use catalog parameter order,
omit OUT parameters, encode each args_json as a JSON array string, use strings for exact numeric
values and ISO dates, and use null for absent values. Include representative inputs, nearby
boundaries, NULL behavior, and errors when relevant. Supply a short purpose and a branch tag.
Never infer or return expected results.
"""


def emit_nothing(event):
    pass


def make_case(case, routine, group, index, origin=""):
    args = case_args(case, routine)
    return {
        "id": f"{group}{index}", "group": group, "purpose": case.purpose, "branch": case.branch,
        "args": args, "args_json": case.args, "origin": origin,
    }


def unique_cases(cases, routine, group, exclude=(), origin="", start=0, limit=None):
    fingerprints = set(exclude)
    unique = []
    for case in cases:
        if limit is not None and len(unique) >= limit:
            break
        item = make_case(case, routine, group, start + len(unique) + 1, origin)
        fingerprint = json.dumps(canonical(item["args"]), sort_keys=True)
        if fingerprint not in fingerprints:
            unique.append(item)
            fingerprints.add(fingerprint)
    return unique, fingerprints


def characterize(db, cases):
    return [{**item, "expected": db.observe(item["args"])} for item in cases]


def observe_candidate(db, code, args):
    return db.observe(args, candidate=partial(run_candidate, code))


def check_translation(translation, source):
    validate(translation.code)
    if not translation.line_map:
        raise ValueError("Gemini must supply source-line mappings")
    for mapping in translation.line_map:
        if mapping.sql_end > len(source.splitlines()) or mapping.python_end > len(translation.code.splitlines()):
            raise ValueError("Line mapping is outside the source file")


def compare_suite(db, code, cases):
    rows = []
    for item in cases:
        actual = observe_candidate(db, code, item["args"])
        diff = compare(item["expected"], actual, db.routine.ordered)
        rows.append({
            "id": item["id"], "group": item["group"], "purpose": item["purpose"], "branch": item["branch"],
            "args": item["args_json"], "expected": present(item["expected"]), "actual": present(actual),
            "diff": diff, "passed": not diff, "origin": item.get("origin", ""),
            "explanation": explain(diff) if diff else [],
        })
    return rows


def draft(code, origin, *, model=None, line_map=None, changes=None):
    return {
        "code": code, "origin": origin, "model": model, "line_map": line_map or [],
        "changes": changes or [],
    }


def fixture_draft(key, source, baseline):
    code = authored_code(key, baseline)
    return draft(code, "Authored demo baseline" if baseline else "Authored demo migration", line_map=[{
        "sql_start": 1, "sql_end": len(source.splitlines()), "python_start": 1,
        "python_end": len(code.splitlines()), "explanation": "Authored fixture and its Python translation.",
    }])


def from_model(client, stage, context, source):
    check = None if stage == "baseline" else lambda value: check_translation(value, source)
    result = client.ask(stage, TRANSLATE, context, Translation, check=check)
    return draft(result.code, "Gemini", model=client.main,
                 line_map=[item.model_dump() for item in result.line_map], changes=result.changes)


def flags_for(result):
    flags = list(result["static_flags"])
    for index, note in enumerate(result["interpretation"]["risks"], 1):
        flags.append({"id": f"model-{index}", "text": note, "source": result["interpretation_origin"], "required": False})
    coverage = result["coverage"]
    if coverage["rate"] is None or coverage["uncovered"]:
        text = "Branch coverage is unavailable for this routine."
        if coverage["uncovered"]:
            text = "Unexercised instrumented branches: " + ", ".join(coverage["uncovered"])
        flags.append({"id": "unverified-branches", "text": text, "source": "Execution evidence", "required": True})
    if not any(row["group"] == "B" for row in result["tests"]):
        flags.append({"id": "no-independent-inputs", "text": "The generator returned no independent Set B inputs.",
                      "source": "Execution evidence", "required": True})
    if any(not row["passed"] for row in result["tests"]):
        flags.append({"id": "parity-failures", "text": "At least one executable comparison failed.",
                      "source": "Execution evidence", "required": True})
    return flags


def coverage_for(db, source, cases, rows):
    markers, marked_sql = instrument(source)
    branches = []
    if markers:
        for case in cases:
            observed = db.observe(case["args"], instrumented=marked_sql)
            if not compare(case["expected"], observed, db.routine.ordered):
                branches.extend(observed["branches"])
        return coverage_report(markers, branches, rows)
    return coverage_report([], [], rows)


def run_pipeline(fixture, mode, emit=emit_nothing, *, mutations=True, seed=0, model_factory=Gemini, boundaries=True):
    started = time.monotonic()
    logs = []
    fixture = {**fixture}
    source = fixture["source"]
    demo = mode == "demo"
    if demo and not fixture.get("sample_id"):
        raise FixtureError("Demo mode is available for bundled samples.")
    key = fixture.get("sample_id")

    def log(entry):
        logs.append(entry)
        emit({"model_call": entry})

    client = None
    try:
        emit({"stage": "Preparing PostgreSQL fixture"})
        with Database(fixture["schema"], fixture["seed"], source, fixture["ordered"]) as db:
            context = {"source": source, "schema": fixture["schema"], "seed_data": fixture["seed"],
                       "routine": asdict(db.routine)}
            extras = [TestInput.model_validate(item) for item in fixture.get("tests", [])]
            unique_cases(extras, db.routine, "A", origin="user")
            if not demo:
                client = model_factory(log)

            def model_cases(group, variant=0):
                def check(result):
                    for case in result.cases:
                        case_args(case.to_input(), db.routine)
                response = client.ask(
                    f"test-generation-{group}", GENERATE,
                    {**context, "suite_variant": (
                        "Typical behavior, NULLs, and boundary checks" if group == "A"
                        else "Alternative boundaries and independent validation"
                    ), "seed": seed * 8 + (group == "B") + variant * 2}, CaseList, fast=True, check=check,
                )
                return [case.to_input() for case in response.cases]

            emit({"stage": "Understanding routine"})
            interpretation = (
                Interpretation(summary=fixture["description"], parameters=[
                    f"{param['name']} ({param['type']})" for param in db.routine.params
                ], reads=[], writes=[], risks=[]) if demo else client.ask(
                    "summary", "Summarize observable behavior, inputs, table reads/writes, and migration risks.",
                    context, Interpretation, fast=True,
                )
            )
            emit({"stage": "Characterizing Set A"})
            a_inputs = held_fixture(key, "A") if demo else model_cases("A")
            a, seen = unique_cases(extras, db.routine, "A", origin="user")
            more, seen = unique_cases(a_inputs, db.routine, "A", seen, origin="authored" if demo else "model", start=len(a))
            a += more
            a = characterize(db, a)

            emit({"stage": "Translating and running baseline"})
            baseline_started = time.monotonic()
            baseline = fixture_draft(key, source, True) if demo else from_model(client, "baseline", context, source)
            baseline_ms = round((time.monotonic() - baseline_started) * 1000)
            evidence_context = [{"args": case["args_json"], "observed": present(case["expected"])} for case in a]
            initial = baseline if demo and baseline["code"] != authored_code(key, False) else (
                fixture_draft(key, source, False) if demo else from_model(
                    client, "translation", {**context, "characterization": evidence_context}, source
                )
            )
            active = initial
            attempts = []
            for number in range(REPAIR_LIMIT + 1):
                emit({"stage": f"Verifying Set A · attempt {number + 1}"})
                a_rows = compare_suite(db, active["code"], a)
                entry = {**active, "number": number + 1, "parity": parity(a_rows),
                         "failures": [row for row in a_rows if not row["passed"]]}
                attempts.append(entry)
                if not entry["failures"] or number == REPAIR_LIMIT:
                    break
                if demo:
                    active = fixture_draft(key, source, False)
                    active["changes"] = ["Applied the authored correction after the observed mismatch."]
                else:
                    try:
                        active = from_model(client, "repair", {
                            **context, "previous_python": active["code"], "failures": entry["failures"],
                        }, source)
                    except ModelFailure as exc:
                        entry["repair_error"] = str(exc)
                        break

            emit({"stage": "Running independent Set B"})
            b_inputs = held_fixture(key, "B") if demo else model_cases("B")
            origin = "authored" if demo else "model"
            b, seen_b = unique_cases(b_inputs, db.routine, "B", seen, origin=origin)
            if not demo and not b and any(param["mode"] in ("i", "b") for param in db.routine.params):
                for variant in (1, 2):
                    b, seen_b = unique_cases(model_cases("B", variant), db.routine, "B", seen, origin=origin)
                    if b:
                        break
            if boundaries:
                # Type-derived boundaries no model chose: they keep Set B non-empty and independent.
                generated, _ = unique_cases(
                    boundary_inputs(db.routine.params, db.known_values), db.routine, "B", seen_b,
                    origin="generated", start=len(b), limit=BOUNDARY_LIMIT,
                )
                b += generated
            b = characterize(db, b)
            tests = a_rows + compare_suite(db, active["code"], b)
            baseline_started = time.monotonic()
            baseline_tests = compare_suite(db, baseline["code"], a + b)
            baseline_ms += round((time.monotonic() - baseline_started) * 1000)

            emit({"stage": "Scoring evidence"})
            coverage = coverage_for(db, source, a + b, tests)
            mutation = mutation_report(
                active["code"], a + b, partial(observe_candidate, db), db.routine.ordered
            ) if mutations and all(test["passed"] for test in tests) else None
            result = {
                "mode": mode, "fixture": fixture, "routine": asdict(db.routine),
                "interpretation": interpretation.model_dump(),
                "interpretation_origin": "Authored fixture" if demo else "Gemini",
                "static_flags": static_risks(source), "candidate": active, "baseline": baseline,
                "attempts": attempts, "tests": tests, "baseline_tests": baseline_tests,
                "coverage": coverage, "mutation": mutation, "mutations_enabled": mutations, "model_calls": logs,
                "baseline_ms": baseline_ms, "review_notes": [], "revision": 1, "review": [],
                "characterization": pack(a + b),
            }
            if not demo:
                try:
                    notes = client.ask("review-notes", "Write brief reviewer notes about differences and risks. "
                                       "Do not make claims beyond the observed tests or static flags.", {
                                           "source": source, "flags": result["static_flags"],
                                           "failures": [row for row in tests if not row["passed"]],
                                           "attempts": [entry["parity"] for entry in attempts],
                                       }, ReviewNotes, fast=True)
                    result["review_notes"] = notes.notes
                except ModelFailure as exc:
                    result["review_notes_error"] = str(exc)
            result["flags"] = flags_for(result)
            result["elapsed_ms"] = round((time.monotonic() - started) * 1000)
            result["pipeline_ms"] = max(0, result["elapsed_ms"] - baseline_ms)
            return result
    finally:
        if client:
            client.close()


def verify_edit(result, code, emit=emit_nothing, *, note="", actor=""):
    from .storage import timestamp

    validate(code)
    fixture = result["fixture"]
    cases = unpack(result["characterization"])
    updated = {**result}
    with Database(fixture["schema"], fixture["seed"], fixture["source"], fixture["ordered"]) as db:
        emit({"stage": "Rechecking edited Python"})
        updated["tests"] = compare_suite(db, code, cases)
        updated["mutation"] = mutation_report(
            code, cases, partial(observe_candidate, db), db.routine.ordered
        ) if result.get("mutations_enabled", True) and all(test["passed"] for test in updated["tests"]) else None
    updated["candidate"] = draft(code, "Human edit", changes=["Edited in review and rerun on both suites."])
    updated["revision"] += 1
    updated["review"] = [*result["review"], {
        "action": "edit", "actor": actor, "revision": updated["revision"], "time": timestamp(), "note": note,
        "acknowledgments": [], "previous_candidate": result["candidate"],
    }]
    updated["review_notes"] = []
    updated["flags"] = flags_for(updated)
    return updated
