"""Dedicated PostgreSQL fixtures and bounded observations of legacy behavior."""
import re
from contextlib import contextmanager
from dataclasses import dataclass
from uuid import uuid4

import psycopg
from pglast import ast, parse_sql
from pglast.parser import ParseError
from pglast.visitors import Visitor
from psycopg import sql
from psycopg.conninfo import make_conninfo

from .config import DATABASE_URL, SANDBOX_TIMEOUT
from .values import canonical, sort_rows

IDENTIFIER = re.compile(r"^[a-z_][a-z_0-9]{0,62}$")
COVERAGE = re.compile(r"/\*\s*pp:([a-z_][a-z_0-9]*)\s*\*/")
RISK_PATTERNS = {
    "dynamic-sql": (r"\bEXECUTE\s+|\bformat\s*\(", "Dynamic SQL needs review."),
    "access-control": (r"\b(grant|revoke|password|auth|permission|privilege|role)\b", "Access-control logic needs review."),
    "financial": (r"payment|invoice|credit|refund|billing", "Financial logic needs review."),
    "sql-construction": (r"\|\|", "Review string concatenation in SQL."),
}


class FixtureError(ValueError):
    pass


def statements(source):
    try:
        return [item.stmt for item in parse_sql(source)]
    except ParseError as exc:
        raise FixtureError(f"Invalid PostgreSQL SQL: {exc}") from None


class QueryLimits(Visitor):
    def visit_RangeVar(self, ancestors, node):
        if node.catalogname or node.schemaname not in (None, "public"):
            raise FixtureError("Queries can use tables in the fixture schema only.")

    def visit_SelectStmt(self, ancestors, node):
        if node.intoClause or node.lockingClause:
            raise FixtureError("SELECT INTO and row locking are outside the query contract.")

    def visit_FuncCall(self, ancestors, node):
        names = [part.sval for part in node.funcname]
        if len(names) != 1 or names[0] not in {
            "abs", "avg", "btrim", "ceil", "concat", "count", "date_part",
            "date_trunc", "floor", "greatest", "least", "length", "lower", "ltrim",
            "max", "min", "nullif", "replace", "round", "rtrim", "substring", "sum",
            "to_char", "trim", "upper",
        }:
            raise FixtureError(f"Function {'.'.join(names)} is outside the data-access contract.")


def broker_query(query):
    # psycopg parameters are represented as inert NULLs for AST validation only.
    parsed = statements(re.sub(r"%(?:s|b|t)", "NULL", query))
    if len(parsed) != 1 or not isinstance(parsed[0], (ast.SelectStmt, ast.InsertStmt, ast.UpdateStmt, ast.DeleteStmt)):
        raise FixtureError("Use one parameterized SELECT, INSERT, UPDATE or DELETE.")
    QueryLimits()(parsed[0])


@dataclass(frozen=True)
class Routine:
    name: str
    kind: str
    params: list
    returns: str
    shape: str
    ordered: bool


def validate_sources(schema, seed, source):
    if not source.strip() or sum(len(part.encode()) for part in (schema, seed, source)) > 200_000:
        raise FixtureError("Supply a SQL routine and at most 200 KB of SQL per fixture.")
    allowed_schema = (ast.CreateStmt, ast.IndexStmt, ast.AlterTableStmt, ast.CreateSeqStmt, ast.CreateEnumStmt)
    if any(not isinstance(stmt, allowed_schema) for stmt in statements(schema)):
        raise FixtureError("Schema may define tables, indexes, sequences, enums, and table constraints.")
    if any(not isinstance(stmt, ast.InsertStmt) for stmt in statements(seed)):
        raise FixtureError("Seed SQL must contain INSERT statements.")
    definitions = statements(source)
    if len(definitions) != 1 or not isinstance(definitions[0], ast.CreateFunctionStmt):
        raise FixtureError("Supply one CREATE FUNCTION or CREATE PROCEDURE statement.")
    definition = definitions[0]
    options = {item.defname: item.arg for item in definition.options}
    language = getattr(options.get("language"), "sval", None)
    names = [part.sval for part in definition.funcname]
    if language != "plpgsql" or "security" in options or "set" in options:
        raise FixtureError("The routine must use PL/pgSQL with invoker privileges and no SET clauses.")
    if len(names) > 2 or (len(names) == 2 and names[0] != "public") or not IDENTIFIER.fullmatch(names[-1]):
        raise FixtureError("Use a lowercase routine identifier in the public schema.")
    return names[-1]


def static_risks(source):
    return [
        {"id": key, "text": text, "source": "Static analysis", "required": True}
        for key, (pattern, text) in RISK_PATTERNS.items()
        if re.search(pattern, source, re.I)
    ]


def lock_shared_databases(dsn=DATABASE_URL):
    """Stop per-run roles connecting to the server's own databases.

    docker/init.sql does this for the bundled container. A hosted PostgreSQL (Railway) cannot run
    that script, so the app repeats it at startup. It is idempotent and best effort.
    """
    try:
        with psycopg.connect(dsn, autocommit=True, connect_timeout=5) as admin:
            names = [row[0] for row in admin.execute(
                "SELECT datname FROM pg_database WHERE datname = current_database() OR datname IN ('postgres', 'template1')"
            )]
            for name in names:
                admin.execute(sql.SQL("REVOKE CONNECT ON DATABASE {} FROM PUBLIC").format(sql.Identifier(name)))
        return names
    except psycopg.Error:
        return []


class Database:
    def __init__(self, schema, seed, source, ordered=False, dsn=DATABASE_URL):
        self.name = validate_sources(schema, seed, source)
        key = uuid4().hex
        self.role = f"pp_user_{key}"
        self.template = f"pp_tpl_{key}"
        self.password = uuid4().hex
        self.schema, self.seed, self.source = schema, seed, source
        self.ordered, self.dsn = ordered, dsn

    def admin(self):
        return psycopg.connect(self.dsn, autocommit=True, connect_timeout=5)

    def connect(self, name):
        return psycopg.connect(
            make_conninfo(self.dsn, dbname=name, user=self.role, password=self.password),
            connect_timeout=5,
            options=f"-c statement_timeout={SANDBOX_TIMEOUT * 1000} -c lock_timeout=1500 "
                    "-c idle_in_transaction_session_timeout=60000 -c timezone=UTC",
        )

    def __enter__(self):
        try:
            with self.admin() as admin:
                admin.execute(sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                    sql.Identifier(self.role), sql.Literal(self.password)
                ))
                admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(self.template)))
                self.grant_database(admin, self.template)
            with psycopg.connect(make_conninfo(self.dsn, dbname=self.template), connect_timeout=5) as admin:
                admin.execute("REVOKE ALL ON SCHEMA public FROM PUBLIC")
                admin.execute(sql.SQL("GRANT USAGE, CREATE ON SCHEMA public TO {}").format(sql.Identifier(self.role)))
            with self.connect(self.template) as conn:
                for script in (self.schema, self.seed, self.source):
                    if script.strip():
                        conn.execute(script)
                self.routine = self.inspect(conn)
                self.tables = [row[0] for row in conn.execute(
                    "SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename"
                )]
            return self
        except BaseException:
            self.__exit__()
            raise

    def known_values(self, kind, limit=3):
        """Values of one PostgreSQL type already present in the starting data, JSON-ready."""
        if not hasattr(self, "_known"):
            self._known = {}
        if kind not in self._known:
            found = []
            with self.connect(self.template) as conn:
                columns = conn.execute(
                    "SELECT table_name, column_name FROM information_schema.columns "
                    "WHERE table_schema = 'public' AND data_type = %s ORDER BY table_name, ordinal_position",
                    (kind,),
                ).fetchall()
                for table, column in columns:
                    found += [row[0] for row in conn.execute(sql.SQL(
                        "SELECT DISTINCT {col} FROM public.{tab} WHERE {col} IS NOT NULL ORDER BY 1 LIMIT 3"
                    ).format(col=sql.Identifier(column), tab=sql.Identifier(table))).fetchall()]
                    if len(found) >= limit:
                        break
            self._known[kind] = [
                value.isoformat() if hasattr(value, "isoformat") else
                str(value) if kind == "numeric" else value
                for value in found[:limit]
            ]
        return self._known[kind]

    def grant_database(self, admin, name):
        database = sql.Identifier(name)
        admin.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(database))
        admin.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(database, sql.Identifier(self.role)))

    def __exit__(self, *exception):
        with self.admin() as admin:
            admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(self.template)))
            admin.execute(sql.SQL("DROP ROLE IF EXISTS {}").format(sql.Identifier(self.role)))

    def inspect(self, conn):
        kind, types, modes, names, returns, setof, result_kind = conn.execute(
            """
            SELECT p.prokind, ARRAY(SELECT format_type(t, NULL)
                FROM unnest(coalesce(p.proallargtypes, p.proargtypes::oid[])) AS t),
                p.proargmodes, p.proargnames, format_type(p.prorettype, NULL), p.proretset, t.typtype
            FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
            LEFT JOIN pg_type t ON t.oid = p.prorettype
            WHERE n.nspname = 'public' AND p.proname = %s
            """, (self.name,)
        ).fetchone()
        modes = modes or ["i"] * len(types)
        names = names or [None] * len(types)
        if "v" in modes:
            raise FixtureError("Variadic routines are outside the prototype's input contract.")
        params = [{"name": name or f"arg{index + 1}", "type": typ, "mode": mode}
                  for index, (name, typ, mode) in enumerate(zip(names, types, modes))]
        shape = "rows" if setof or returns == "record" or result_kind == "c" or any(
            mode in ("b", "o", "t") for mode in modes
        ) else "scalar"
        if returns == "void" or (kind == "p" and not any(mode in ("b", "o") for mode in modes)):
            shape = "void"
        return Routine(self.name, kind, params, returns, shape, self.ordered)

    @contextmanager
    def snapshot(self):
        name = f"pp_case_{uuid4().hex}"
        created = False
        try:
            with self.admin() as admin:
                admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE {}").format(
                    sql.Identifier(name), sql.Identifier(self.template)
                ))
                created = True
                self.grant_database(admin, name)
            with self.connect(name) as conn:
                conn.execute("SET LOCAL search_path TO public")
                yield conn
        finally:
            if created:
                with self.admin() as admin:
                    admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))

    def snapshot_tables(self, conn):
        state = {}
        for table in self.tables:
            result = conn.execute(sql.SQL("SELECT * FROM public.{} LIMIT 5001").format(
                sql.Identifier(table)
            )).fetchall()
            if len(result) > 5000:
                raise FixtureError(f"Table {table} exceeds the 5,000-row observation limit.")
            state[table] = sort_rows(result)
        return state

    def invoke(self, conn, args):
        routine = self.routine
        values = iter(args)
        placeholders, bound = [], []
        for param in routine.params:
            if param["mode"] == "t" or (param["mode"] == "o" and routine.kind != "p"):
                continue
            placeholders.append(sql.SQL("%s::{}").format(sql.SQL(param["type"])))
            bound.append(None if param["mode"] == "o" else next(values))
        if routine.kind == "p":
            prefix = "CALL "
        elif routine.shape == "rows":
            prefix = "SELECT * FROM "
        else:
            prefix = "SELECT "
        cursor = conn.execute(sql.SQL(prefix + "public.{}({})").format(
            sql.Identifier(routine.name), sql.SQL(", ").join(placeholders)
        ), bound)
        if routine.shape == "void":
            return None
        if routine.shape == "scalar":
            return cursor.fetchone()[0]
        rows = cursor.fetchmany(5001)
        if len(rows) > 5000:
            raise FixtureError("Routine returned more than 5,000 rows.")
        return rows

    def observe(self, args, candidate=None, instrumented=None):
        with self.snapshot() as conn:
            if instrumented:
                conn.execute(instrumented)
            before = self.snapshot_tables(conn)
            notices = []
            conn.add_notice_handler(lambda notice: notices.append(notice.message_primary or ""))
            result, error, detail = None, None, None
            try:
                with conn.transaction():
                    result = self.invoke(conn, args) if candidate is None else candidate(conn, args)
            except psycopg.Error as exc:
                if not exc.sqlstate:
                    raise
                error = exc.sqlstate
                detail = exc.diag.message_primary
            except CandidateError as exc:
                error = exc.code
                detail = exc.detail
            after = self.snapshot_tables(conn)
            changes = {
                table: {"before": before[table], "after": after[table]}
                for table in self.tables if canonical(before[table]) != canonical(after[table])
            }
            return {
                "shape": self.routine.shape, "result": result, "changes": changes, "error": error,
                "detail": detail, "branches": [notice[3:] for notice in notices if notice.startswith("pp:")],
            }


class CandidateError(Exception):
    def __init__(self, code, detail=""):
        super().__init__(detail or code)
        self.code, self.detail = code, detail


def instrument(source):
    markers = COVERAGE.findall(source)
    if len(set(markers)) != len(markers):
        raise FixtureError("Coverage marker identifiers must be unique.")
    amended = COVERAGE.sub(lambda match: f"RAISE NOTICE 'pp:{match[1]}';", source)
    amended = re.sub(r"^\s*CREATE\s+(?:OR\s+REPLACE\s+)?", "CREATE OR REPLACE ", amended, flags=re.I)
    return markers, amended
