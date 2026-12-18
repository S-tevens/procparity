import json
import sqlite3
from contextlib import contextmanager, nullcontext
from datetime import datetime, timezone
from uuid import uuid4

from .config import RUN_DB

REF = 7  # characters of the run id shown as its ref, like a short commit hash


class Conflict(ValueError):
    pass


def timestamp():
    return datetime.now(timezone.utc).isoformat()


class Store:
    def __init__(self, path=RUN_DB):
        self.path = path

    @contextmanager
    def connect(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def initialize(self):
        with self.connect() as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS runs (
                    id TEXT PRIMARY KEY, title TEXT NOT NULL, mode TEXT NOT NULL,
                    created TEXT NOT NULL, updated TEXT NOT NULL, state TEXT NOT NULL,
                    stage TEXT NOT NULL, error TEXT, result TEXT, events TEXT NOT NULL DEFAULT '[]'
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS repos (
                    id TEXT PRIMARY KEY, url TEXT NOT NULL, owner TEXT NOT NULL, name TEXT NOT NULL,
                    branch TEXT, sha TEXT, created TEXT NOT NULL, scan TEXT NOT NULL
                )
            """)
            columns = {row["name"] for row in conn.execute("PRAGMA table_info(runs)")}
            for name, kind in (("owner", "TEXT"), ("ticket", "TEXT"), ("reviewer", "TEXT"),
                               ("assignments", "TEXT NOT NULL DEFAULT '[]'"), ("repo_id", "TEXT"), ("repo_key", "TEXT")):
                if name not in columns:
                    conn.execute(f"ALTER TABLE runs ADD COLUMN {name} {kind}")
            conn.execute("""
                UPDATE runs SET owner = COALESCE(owner, json_extract(result, '$.fixture.release.owner')),
                    ticket = COALESCE(ticket, json_extract(result, '$.fixture.release.ticket'))
                WHERE result IS NOT NULL AND (owner IS NULL OR ticket IS NULL)
            """)
            conn.execute("""
                UPDATE runs SET state = CASE WHEN result IS NULL THEN 'failed' ELSE 'complete' END,
                    stage = 'Interrupted', error = 'The server stopped before the operation completed.'
                WHERE state IN ('queued', 'running', 'editing')
            """)

    def create(self, title, mode, owner="", ticket="", reviewer=""):
        now = timestamp()
        with self.connect() as conn:
            while True:  # the 7-character ref is what people read, so keep it unique
                run_id = uuid4().hex
                if not conn.execute("SELECT 1 FROM runs WHERE substr(id,1,?)=?", (REF, run_id[:REF])).fetchone():
                    break
            assignments = [{"reviewer": reviewer, "by": owner or "ProcParity", "time": now}] if reviewer else []
            conn.execute(
                "INSERT INTO runs (id,title,mode,created,updated,state,stage,owner,ticket,reviewer,assignments) "
                "VALUES (?,?,?,?,?,'queued','Queued',?,?,?,?)",
                (run_id, title, mode, now, now, owner or None, ticket or None, reviewer or None, json.dumps(assignments)),
            )
        return run_id

    def tag(self, run_id, repo_id, key):
        with self.connect() as conn:
            conn.execute("UPDATE runs SET repo_id=?, repo_key=? WHERE id=?", (repo_id, key, run_id))

    # ---------- repositories ----------

    def add_repo(self, url, owner, name, branch, sha, scan):
        now = timestamp()
        with self.connect() as conn:
            if sha:  # the same commit scans the same way, so reuse it and keep its runs together
                found = conn.execute("SELECT id FROM repos WHERE url=? AND sha=? AND COALESCE(branch,'')=?",
                                     (url, sha, branch or "")).fetchone()
                if found:
                    conn.execute("UPDATE repos SET scan=?, created=? WHERE id=?", (json.dumps(scan), now, found["id"]))
                    return found["id"]
            while True:
                repo_id = uuid4().hex
                if not conn.execute("SELECT 1 FROM repos WHERE substr(id,1,?)=?", (REF, repo_id[:REF])).fetchone():
                    break
            conn.execute("INSERT INTO repos (id,url,owner,name,branch,sha,created,scan) VALUES (?,?,?,?,?,?,?,?)",
                         (repo_id, url, owner, name, branch, sha, now, json.dumps(scan)))
        return repo_id

    def list_repos(self):
        with self.connect() as conn:
            rows = conn.execute("SELECT id,url,owner,name,branch,sha,created,json_array_length(scan,'$.routines') AS routines "
                                "FROM repos ORDER BY created DESC LIMIT 50").fetchall()
        return [dict(row) | {"ref": row["id"][:REF]} for row in rows]

    def get_repo(self, repo_id):
        repo_id = (repo_id or "").strip().lower()
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM repos WHERE id LIKE ? || '%' LIMIT 2", (repo_id,)).fetchall() if len(repo_id) >= REF else []
        if len(rows) != 1:
            raise KeyError(repo_id)
        record = dict(rows[0])
        record["ref"] = record["id"][:REF]
        record["scan"] = json.loads(record["scan"])
        return record

    def repo_runs(self, repo_id, evidence=False):
        """The latest run of each routine in a repository, keyed by routine key."""
        with self.connect() as conn:
            ids = [row["id"] for row in conn.execute(
                "SELECT id, repo_key FROM runs WHERE repo_id=? ORDER BY created", (repo_id,))]
            keys = dict(conn.execute("SELECT id, repo_key FROM runs WHERE repo_id=?", (repo_id,)).fetchall())
        latest = {}
        for run_id in ids:
            latest[keys[run_id]] = run_id
        return {key: self.get(run_id, evidence=evidence) for key, run_id in latest.items()}

    def resolve(self, run_id, conn=None):
        """Accept the full id or a unique prefix of at least 7 characters (the ref)."""
        run_id = (run_id or "").strip().lstrip("#").lower()
        if len(run_id) == 32:
            return run_id
        if len(run_id) < REF or any(c not in "0123456789abcdef" for c in run_id):
            raise KeyError(run_id)
        with (nullcontext(conn) if conn else self.connect()) as db:
            rows = db.execute("SELECT id FROM runs WHERE id LIKE ? || '%' LIMIT 2", (run_id,)).fetchall()
        if len(rows) != 1:
            raise KeyError(run_id)
        return rows[0]["id"]

    def list(self):
        from .insights import summarize
        with self.connect() as conn:
            records = [dict(row) for row in conn.execute("SELECT * FROM runs ORDER BY created DESC LIMIT 100")]
            repo_names = dict(conn.execute("SELECT id, owner || '/' || name FROM repos").fetchall())
        rows = []
        for record in records:
            record["result"] = json.loads(record["result"]) if record["result"] else None
            record["events"] = []
            summary = summarize(record)
            rows.append({key: record[key] for key in ("id", "title", "mode", "created", "updated", "state", "stage", "error")} | {
                "ref": record["id"][:REF], "owner": summary["owner"], "ticket": summary["ticket"], "reviewer": record["reviewer"],
                "decision": summary["decision"], "status": summary["status"], "same": summary["same"], "tests": summary["tests"],
                "repo": repo_names.get(record["repo_id"]), "repo_ref": (record["repo_id"] or "")[:REF] or None, "repo_key": record["repo_key"],
            })
        return rows

    def get(self, run_id, evidence=False):
        """evidence=True keeps the typed characterization that exports replay."""
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM runs WHERE id=?", (self.resolve(run_id, conn),)).fetchone()
        if row is None:
            raise KeyError(run_id)
        record = dict(row)
        record["ref"] = record["id"][:REF]
        record["events"] = json.loads(record["events"])
        record["assignments"] = json.loads(record["assignments"] or "[]")
        result = json.loads(record["result"]) if record["result"] else None
        if result and not evidence:
            result.pop("characterization", None)
        record["result"] = result
        return record

    def event(self, run_id, event):
        stage = event.get("stage")
        with self.connect() as conn:
            if stage:
                conn.execute("""
                    UPDATE runs SET updated=?, stage=?, state=CASE WHEN state='queued' THEN 'running' ELSE state END
                    WHERE id=?
                """, (timestamp(), stage, run_id))
            if "model_call" in event:
                conn.execute("""
                    UPDATE runs SET events=json_insert(events,'$[#]',json(?)), updated=? WHERE id=?
                """, (json.dumps(event["model_call"]), timestamp(), run_id))

    def finish(self, run_id, result):
        with self.connect() as conn:
            conn.execute("""
                UPDATE runs SET state='complete', stage='Evidence ready', result=?, updated=?, error=NULL
                WHERE id=?
            """, (json.dumps(result, allow_nan=False), timestamp(), run_id))

    def fail(self, run_id, message):
        with self.connect() as conn:
            conn.execute("""
                UPDATE runs SET state=CASE WHEN result IS NULL THEN 'failed' ELSE 'complete' END,
                    stage='Operation failed', updated=?, error=? WHERE id=?
            """, (timestamp(), message, run_id))

    def assign(self, run_id, reviewer, actor=""):
        reviewer, actor = reviewer.strip(), actor.strip()
        if not reviewer:
            raise Conflict("Enter the reviewer's name.")
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT * FROM runs WHERE id=?", (self.resolve(run_id, conn),)).fetchone()
            if row is None:
                raise KeyError(run_id)
            owner = row["owner"] or ""
            if owner and reviewer.casefold() == owner.casefold():
                raise Conflict("Pick a reviewer other than the migration owner.")
            history = json.loads(row["assignments"] or "[]")
            history.append({"reviewer": reviewer, "by": actor or "Reviewer", "time": timestamp()})
            conn.execute("UPDATE runs SET reviewer=?, assignments=?, updated=? WHERE id=?",
                         (reviewer, json.dumps(history), timestamp(), row["id"]))
        return self.get(row["id"])

    def review(self, run_id, version, action, acknowledgments, note, actor=""):
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT * FROM runs WHERE id=?", (self.resolve(run_id, conn),)).fetchone()
            if row is None:
                raise KeyError(run_id)
            if row["state"] != "complete":
                raise Conflict("Wait for the current operation to finish.")
            result = json.loads(row["result"])
            if version != result["revision"]:
                raise Conflict("The candidate changed. Reload the run and review the latest revision.")
            actor = actor.strip()
            release = result["fixture"].get("release")
            if release:
                if not actor and result["mode"] == "gemini":
                    raise Conflict("Enter your name before recording a review action.")
                actor = actor or "Demo reviewer"
                authors = {release["owner"].casefold()}
                authors.update(item.get("actor", "").casefold() for item in result["review"]
                               if item["action"] == "edit" and item["revision"] == version)
                if action in ("accept", "reject") and actor.casefold() in authors:
                    raise Conflict("The migration owner or editor cannot review their own change.")
                assigned = row["reviewer"]
                if action in ("accept", "reject") and assigned and actor.casefold() != assigned.casefold():
                    raise Conflict(f"This run is assigned to {assigned} for review. Ask them, or reassign it.")
                if action in ("accept", "reject") and result["mode"] == "gemini" and not note.strip():
                    raise Conflict("Record a decision note for the change ticket.")
            if action == "edit":
                conn.execute("UPDATE runs SET state='editing', stage='Queued for verification', updated=?, error=NULL WHERE id=?",
                             (timestamp(), row["id"]))
                return result
            required = {item["id"] for item in result["flags"] if item["required"]}
            if action == "accept":
                if {test["group"] for test in result["tests"]} != {"A", "B"} or any(
                    not test["passed"] for test in result["tests"]
                ):
                    raise Conflict("Acceptance requires passing results on both sets.")
                if not required.issubset(acknowledgments):
                    raise Conflict("Acknowledge all required flags before accepting this revision.")
            result["review"].append({
                "action": action, "actor": actor or "Demo reviewer", "revision": version, "time": timestamp(), "note": note,
                "acknowledgments": sorted(set(acknowledgments)),
            })
            conn.execute("UPDATE runs SET result=?, updated=? WHERE id=?",
                         (json.dumps(result, allow_nan=False), timestamp(), row["id"]))
            return result
