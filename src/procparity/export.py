import io
import json
import zipfile
from hashlib import sha256
from html import escape

from pathlib import Path
import re

from .evidence import parity

VALUES_SOURCE = Path(__file__).with_name("values.py")

MODULE = '''"""{name}: migrated from PostgreSQL and verified by ProcParity.

Revision {revision}, accepted by {actor} ({ticket}). {passed}/{total} recorded comparisons matched the
original routine. Call {name}(conn, ...) with a psycopg 3 connection; it runs inside the
caller's transaction, exactly as the verified candidate did.
"""
from datetime import date, datetime, time, timedelta, timezone
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal, localcontext

import psycopg


class SqlError(Exception):
    """A PostgreSQL SQLSTATE raised by the migrated logic or by one of its queries."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def fail(code):
    raise SqlError(code)


class PostgresDatabase:
    """The db.execute interface the candidate was verified against: one statement, savepoint per query."""

    def __init__(self, conn):
        self.conn = conn

    def execute(self, query, params=()):
        try:
            with self.conn.transaction():
                cursor = self.conn.execute(query, list(params))
                return [list(row) for row in cursor.fetchall()] if cursor.description else []
        except psycopg.Error as exc:
            if exc.sqlstate:
                raise SqlError(exc.sqlstate) from exc
            raise


# ---- verified candidate, unchanged ----
{code}
# ---- end of verified candidate ----


def {name}(conn, *args):
    # The sandbox verified this code with 4,096-digit Decimal precision.
    with localcontext() as context:
        context.prec = 4096
        return migrate(PostgresDatabase(conn), list(args))
'''

TESTS = '''"""Replays the accepted ProcParity evidence for {name}, revision {revision}.

    PROCPARITY_TEST_DATABASE_URL=postgresql://user:pass@host/scratch pytest {test_file}

Each case loads schema.sql and seed.sql into a temporary schema inside a transaction that is
always rolled back, calls the migrated Python, and checks the result, any SQLSTATE and every
table change against what the original PostgreSQL routine produced. Use a disposable database.
"""
import json
import os
from pathlib import Path

import psycopg
import pytest
from psycopg import sql

from parity_values import canonical, compare, sort_rows, unpack
from {module} import SqlError, {name}

HERE = Path(__file__).parent
CASES = unpack(json.loads((HERE / "cases.json").read_text()))
ORDERED = {ordered}
URL = os.getenv("PROCPARITY_TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="Set PROCPARITY_TEST_DATABASE_URL to a disposable PostgreSQL database")


def snapshot(conn, tables):
    return {{table: sort_rows(conn.execute(sql.SQL("SELECT * FROM {{}}").format(sql.Identifier(table))).fetchall())
            for table in tables}}


@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_matches_postgresql(case):
    with psycopg.connect(URL) as conn:
        try:
            conn.execute("CREATE SCHEMA pp_replay")
            conn.execute("SET LOCAL search_path TO pp_replay")
            conn.execute((HERE / "schema.sql").read_text())
            conn.execute((HERE / "seed.sql").read_text())
            tables = [row[0] for row in conn.execute(
                "SELECT tablename FROM pg_tables WHERE schemaname = 'pp_replay' ORDER BY tablename")]
            before = snapshot(conn, tables)
            result, error = None, None
            try:
                with conn.transaction():
                    result = {name}(conn, *case["args"])
            except SqlError as exc:
                error = exc.code
            except psycopg.Error as exc:
                error = exc.sqlstate
            after = snapshot(conn, tables)
        finally:
            conn.rollback()
    changes = {{table: {{"before": before[table], "after": after[table]}}
               for table in tables if canonical(before[table]) != canonical(after[table])}}
    expected = case["expected"]
    actual = {{"shape": expected["shape"], "result": result, "changes": changes, "error": error}}
    assert compare(expected, actual, ORDERED) == {{}}, f"{{case['id']}} ({{case['purpose']}}) differs from PostgreSQL"
'''


def identifier(name):
    value = re.sub(r"\W", "_", name)
    return value if value and not value[0].isdigit() else f"routine_{value}"


def replay_files(result):
    """A standalone module and a pytest file that replays the recorded comparisons."""
    name = identifier(result["routine"]["name"])
    decision = result["review"][-1] if result["review"] else {}
    suites = parity(result["tests"])
    module = f"{name}_migrated"
    fields = {
        "name": name, "module": module, "revision": result["revision"], "test_file": f"test_{name}_parity.py",
        "actor": decision.get("actor", "—"), "ticket": result["fixture"].get("release", {}).get("ticket", "no ticket"),
        "passed": suites["passed"], "total": suites["total"], "ordered": bool(result["routine"].get("ordered")),
    }
    files = {
        f"{module}.py": MODULE.format(**fields, code=result["candidate"]["code"].rstrip() + "\n"),
        "parity_values.py": VALUES_SOURCE.read_text(),
        fields["test_file"]: TESTS.format(**fields),
    }
    if "characterization" in result:
        files["cases.json"] = json.dumps(result["characterization"], indent=1, ensure_ascii=False)
    else:
        files.pop(fields["test_file"])
    return files


def export_ready(result):
    decisions = [row for row in result["review"] if row["revision"] == result["revision"]]
    return bool(decisions and decisions[-1]["action"] == "accept")


def report(result):
    suites = {group: parity([row for row in result["tests"] if row["group"] == group]) for group in "AB"}
    release = result["fixture"].get("release", {})
    lines = [
        "# ProcParity evidence", "", f"Routine: {result['routine']['name']}",
        f"Change ticket: {release.get('ticket', '—')}", f"Migration owner: {release.get('owner', '—')}",
        f"Mode: {result['mode']}", f"Revision: {result['revision']}",
        f"Python provenance: {result['candidate']['origin']}",
        f"Model: {result['candidate']['model'] or '—'}", "",
        "## Executed comparisons", "",
        f"- Set A: {suites['A']['passed']}/{suites['A']['total']}",
        f"- Set B: {suites['B']['passed']}/{suites['B']['total']}",
        f"- Baseline: {parity(result['baseline_tests'])['passed']}/{len(result['baseline_tests'])}",
        f"- Branch coverage: {result['coverage']['method']}. "
        f"Reached {len(result['coverage']['exercised'])} marker(s) of {result['coverage']['total']}.",
    ]
    if result["mutation"]:
        lines.append(f"- Mutations killed: {result['mutation']['killed']}/{result['mutation']['total']}")
    lines += ["", "## Flags", ""]
    lines.extend(f"- {item['text']} ({item['source']})" for item in result["flags"])
    lines += ["", "## Review history", ""]
    lines.extend(f"- {item['time']} · r{item['revision']} · {item['action']} · {item.get('actor', '—')} · {item['note']}"
                 for item in result["review"])
    name = identifier(result["routine"]["name"])
    lines += ["", "## Use the migrated code", "",
              f"`{name}_migrated.py` holds the accepted Python with a psycopg 3 adapter. "
              f"`test_{name}_parity.py` replays every comparison above against a disposable PostgreSQL database:",
              "", f"    PROCPARITY_TEST_DATABASE_URL=postgresql://... pytest test_{name}_parity.py"]
    lines += ["", "## Limits", "",
              "These comparisons apply to executed cases in isolated PostgreSQL fixtures. "
              "Concurrency, permissions, performance, and untested inputs require separate assessment.", ""]
    return "\n".join(lines)


def pdf(markdown):
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    output = io.BytesIO()
    styles = getSampleStyleSheet()
    story = []
    for line in markdown.splitlines():
        if line.startswith("# "):
            story.append(Paragraph(escape(line[2:]), styles["Title"]))
        elif line.startswith("## "):
            story.append(Paragraph(escape(line[3:]), styles["Heading2"]))
        elif line:
            story.append(Paragraph(escape(line), styles["BodyText"]))
        else:
            story.append(Spacer(1, 8))
    SimpleDocTemplate(output).build(story)
    return output.getvalue()


def bundle(result, format):
    output = io.BytesIO()
    evidence = report(result)
    fixture = result["fixture"]
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("migration.py", result["candidate"]["code"])
        archive.writestr("procedure.sql", fixture["source"])
        archive.writestr("schema.sql", fixture["schema"])
        archive.writestr("seed.sql", fixture["seed"])
        archive.writestr("tests.json", json.dumps(result["tests"], indent=2, ensure_ascii=False))
        for filename, content in replay_files(result).items():
            archive.writestr(filename, content)
        archive.writestr("metadata.json", json.dumps({
            key: result[key] for key in ("routine", "coverage", "mutation", "model_calls", "review")
        }, indent=2, ensure_ascii=False))
        archive.writestr("evidence.pdf" if format == "pdf" else "evidence.md",
                         pdf(evidence) if format == "pdf" else evidence)
        decision = result["review"][-1]
        archive.writestr("release.json", json.dumps({
            "revision": result["revision"],
            "change": fixture.get("release"),
            "approval": decision,
            "sha256": {name: sha256(archive.read(name)).hexdigest() for name in archive.namelist()},
        }, indent=2))
    return output.getvalue()
