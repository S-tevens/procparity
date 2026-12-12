import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from uuid import uuid4

from .config import RUN_DB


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
                UPDATE runs SET state = CASE WHEN result IS NULL THEN 'failed' ELSE 'complete' END,
                    stage = 'Interrupted', error = 'The server stopped before the operation completed.'
                WHERE state IN ('queued', 'running', 'editing')
            """)

    def create(self, title, mode):
        run_id = uuid4().hex
        now = timestamp()
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO runs (id,title,mode,created,updated,state,stage) VALUES (?,?,?,?,?,'queued','Queued')",
                (run_id, title, mode, now, now),
            )
        return run_id

    def list(self):
        with self.connect() as conn:
            return [dict(row) for row in conn.execute(
                "SELECT id,title,mode,created,updated,state,stage,error FROM runs ORDER BY created DESC LIMIT 100"
            )]

    def get(self, run_id, evidence=False):
        """evidence=True keeps the typed characterization that exports replay."""
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
        if row is None:
            raise KeyError(run_id)
        record = dict(row)
        record["events"] = json.loads(record["events"])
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

    def review(self, run_id, version, action, acknowledgments, note, actor=""):
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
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
                if action in ("accept", "reject") and result["mode"] == "gemini" and not note.strip():
                    raise Conflict("Record a decision note for the change ticket.")
            if action == "edit":
                conn.execute("UPDATE runs SET state='editing', stage='Queued for verification', updated=?, error=NULL WHERE id=?",
                             (timestamp(), run_id))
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
                         (json.dumps(result, allow_nan=False), timestamp(), run_id))
            return result
