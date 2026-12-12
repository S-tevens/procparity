import io
import json
import zipfile
from hashlib import sha256
from html import escape

from pathlib import Path
import re

from .evidence import parity

VALUES_SOURCE = Path(__file__).with_name("values.py")

MODULE = '''"""{name}: migrated from PostgreSQL and verified by ProcParity ({target} target).

Revision {revision}, accepted by {actor} ({ticket}). {passed}/{total} recorded comparisons matched the
original routine. Call {name}(conn, ...) with {conn_doc}; it runs inside the caller's
transaction, exactly as the verified candidate did.
"""
from datetime import date, datetime, time, timedelta, timezone
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal, localcontext

{imports}


class SqlError(Exception):
    """A PostgreSQL SQLSTATE raised by the migrated logic or by one of its queries."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def fail(code):
    raise SqlError(code)

{adapter}
# ---- verified candidate, unchanged ----
{code}
# ---- end of verified candidate ----


def {name}(conn, *args):
    """Atomic like the PostgreSQL routine: if it raises, its writes are rolled back to a savepoint."""
    database = {adapter_name}(conn)
    # The sandbox verified this code with 4,096-digit Decimal precision.
    with localcontext() as context:
        context.prec = 4096
        with database.atomic():
            return migrate(database, list(args))
'''

TARGETS = {
    "psycopg": {
        "module": "{name}_migrated", "conn_doc": "a psycopg 3 connection", "imports": "import psycopg",
        "adapter_name": "PostgresDatabase",
        "adapter": '''
class PostgresDatabase:
    """The db.execute interface the candidate was verified against: one statement, savepoint per query."""

    def __init__(self, conn):
        self.conn = conn

    def atomic(self):
        return self.conn.transaction()

    def execute(self, query, params=()):
        try:
            with self.conn.transaction():
                cursor = self.conn.execute(query, list(params))
                return [list(row) for row in cursor.fetchall()] if cursor.description else []
        except psycopg.Error as exc:
            if exc.sqlstate:
                raise SqlError(exc.sqlstate) from exc
            raise
''',
    },
    "sqlalchemy": {
        "module": "{name}_sqlalchemy", "conn_doc": "a SQLAlchemy 2 Connection on the psycopg driver",
        "imports": "from sqlalchemy.exc import DBAPIError", "adapter_name": "SqlAlchemyDatabase",
        "adapter": '''
class SqlAlchemyDatabase:
    """db.execute over a SQLAlchemy Connection: the same SQL text and parameters, savepoint per query."""

    def __init__(self, conn):
        self.conn = conn

    def atomic(self):
        return self.conn.begin_nested()

    def execute(self, query, params=()):
        try:
            with self.conn.begin_nested():
                result = self.conn.exec_driver_sql(query, tuple(params))
                return [list(row) for row in result.fetchall()] if result.returns_rows else []
        except DBAPIError as exc:
            code = getattr(exc.orig, "sqlstate", None)
            if code:
                raise SqlError(code) from exc
            raise
''',
    },
}

TESTS = '''"""Replays the accepted ProcParity evidence for {name}, revision {revision}.

    pip install "psycopg[binary]" pytest            # add sqlalchemy to also check the SQLAlchemy module
    PROCPARITY_TEST_DATABASE_URL=postgresql://user:pass@host/scratch pytest {test_file}

Each case loads schema.sql and seed.sql into a temporary schema inside a transaction that is
always rolled back, calls the migrated Python, and checks the result, any SQLSTATE and every
table change against what the original PostgreSQL routine produced. Use a disposable database.
"""
import importlib.util
import json
import os
from contextlib import contextmanager
from pathlib import Path

import psycopg
import pytest

from parity_values import canonical, compare, sort_rows, unpack

HERE = Path(__file__).parent
CASES = unpack(json.loads((HERE / "cases.json").read_text()))
ORDERED = {ordered}
URL = os.getenv("PROCPARITY_TEST_DATABASE_URL")
TARGETS = ["psycopg"] + (["sqlalchemy"] if importlib.util.find_spec("sqlalchemy") else [])
pytestmark = pytest.mark.skipif(not URL, reason="Set PROCPARITY_TEST_DATABASE_URL to a disposable PostgreSQL database")


@contextmanager
def connection(target):
    """Yields (run SQL text -> rows, the open connection, its module) and always rolls back."""
    if target == "psycopg":
        import {psycopg_module} as module
        with psycopg.connect(URL) as conn:
            def run(text):
                cursor = conn.execute(text)
                return cursor.fetchall() if cursor.description else []
            try:
                yield run, conn, module
            finally:
                conn.rollback()
    else:
        import sqlalchemy
        import {sqlalchemy_module} as module
        engine = sqlalchemy.create_engine(URL.replace("postgresql://", "postgresql+psycopg://", 1))
        try:
            with engine.connect() as conn:
                def run(text):
                    result = conn.exec_driver_sql(text)
                    return [tuple(row) for row in result.fetchall()] if result.returns_rows else []
                try:
                    yield run, conn, module
                finally:
                    conn.rollback()
        finally:
            engine.dispose()


@pytest.mark.parametrize("target", TARGETS)
@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_matches_postgresql(case, target):
    with connection(target) as (run, conn, module):
        for statement in ("CREATE SCHEMA pp_replay", "SET LOCAL search_path TO pp_replay",
                          (HERE / "schema.sql").read_text(), (HERE / "seed.sql").read_text()):
            run(statement)
        tables = [row[0] for row in run("SELECT tablename FROM pg_tables WHERE schemaname = 'pp_replay' ORDER BY tablename")]
        snapshot = lambda: {{table: sort_rows(run(f'SELECT * FROM "{{table}}"')) for table in tables}}
        before = snapshot()
        result, error = None, None
        try:
            result = module.{name}(conn, *case["args"])
        except module.SqlError as exc:
            error = exc.code
        after = snapshot()
    changes = {{table: {{"before": before[table], "after": after[table]}}
               for table in tables if canonical(before[table]) != canonical(after[table])}}
    expected = case["expected"]
    actual = {{"shape": expected["shape"], "result": result, "changes": changes, "error": error}}
    assert compare(expected, actual, ORDERED) == {{}}, f"{{case['id']}} ({{case['purpose']}}) differs from PostgreSQL on {{target}}"
'''


def identifier(name):
    value = re.sub(r"\W", "_", name)
    return value if value and not value[0].isdigit() else f"routine_{value}"


def replay_files(result):
    """Ready modules (psycopg and SQLAlchemy) and a pytest file that replays the recorded comparisons."""
    name = identifier(result["routine"]["name"])
    decision = result["review"][-1] if result["review"] else {}
    suites = parity(result["tests"])
    fields = {
        "name": name, "revision": result["revision"], "test_file": f"test_{name}_parity.py",
        "actor": decision.get("actor", "—"), "ticket": result["fixture"].get("release", {}).get("ticket", "no ticket"),
        "passed": suites["passed"], "total": suites["total"], "ordered": bool(result["routine"].get("ordered")),
    }
    code = result["candidate"]["code"].rstrip() + "\n"
    files = {}
    for target, spec in TARGETS.items():
        module = spec["module"].format(name=name)
        fields[f"{target}_module"] = module
        files[f"{module}.py"] = MODULE.format(**fields, **{key: value for key, value in spec.items() if key != "module"},
                                              target=target, code=code)
    files["parity_values.py"] = VALUES_SOURCE.read_text()
    if "characterization" in result:
        files[fields["test_file"]] = TESTS.format(**fields)
        files["cases.json"] = json.dumps(result["characterization"], indent=1, ensure_ascii=False)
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
              f"`{name}_migrated.py` (psycopg 3) and `{name}_sqlalchemy.py` (SQLAlchemy 2) hold the accepted Python. "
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
