import json
import os
import select
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import psycopg

from .config import SANDBOX_TIMEOUT
from .database import CandidateError, FixtureError, broker_query
from .values import pack, unpack
from .worker import MAX_MESSAGE, validate

WORKER = Path(__file__).with_name("worker.py")


def reply(proc, message):
    line = json.dumps(message, allow_nan=False).encode() + b"\n"
    if len(line) > MAX_MESSAGE:
        raise CandidateError("worker-limit", "Query response exceeded the worker limit.")
    proc.stdin.write(line)
    proc.stdin.flush()


def query(conn, message, deadline):
    statement = message["query"]
    if not isinstance(statement, str) or len(statement) > 12_000:
        return {"error": "Supply one SQL string of at most 12,000 characters."}
    params = unpack(message["params"])
    if not isinstance(params, list):
        return {"error": "Supply query parameters as a tuple or list."}
    try:
        broker_query(statement)
        with conn.transaction():
            remaining_ms = max(1, int((deadline - time.monotonic()) * 1000))
            conn.execute("SELECT set_config('statement_timeout', %s, true)", (str(remaining_ms),))
            cursor = conn.execute(statement, params)
            rows = cursor.fetchmany(5001) if cursor.description else []
            if len(rows) > 5000:
                raise FixtureError("Query returned more than 5,000 rows.")
            return {"rows": pack(rows)}
    except FixtureError as exc:
        return {"error": str(exc)}
    except psycopg.Error as exc:
        if exc.sqlstate:
            return {"sqlstate": exc.sqlstate}
        return {"error": "Could not bind the query parameters."}


def run_candidate(code, conn, args):
    deadline = time.monotonic() + SANDBOX_TIMEOUT
    with tempfile.TemporaryDirectory(prefix="procparity-worker-") as cwd:
        with subprocess.Popen(
            [sys.executable, "-I", "-B", str(WORKER)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env={"LANG": "C.UTF-8"}, cwd=cwd, start_new_session=True,
        ) as proc:
            try:
                reply(proc, {"code": code, "args": pack(args)})
                buffer = b""
                for _ in range(101):
                    while b"\n" not in buffer:
                        remaining = max(0, deadline - time.monotonic())
                        if not select.select([proc.stdout], [], [], remaining)[0]:
                            raise CandidateError("worker-timeout", "The candidate exceeded its execution deadline.")
                        chunk = os.read(proc.stdout.fileno(), 65536)
                        if not chunk:
                            raise CandidateError("worker-exit", "The candidate process exited before returning.")
                        buffer += chunk
                        if len(buffer) > MAX_MESSAGE:
                            raise CandidateError("worker-limit", "Candidate output exceeded the protocol limit.")
                    line, buffer = buffer.split(b"\n", 1)
                    message = json.loads(line)
                    if "result" in message:
                        return unpack(message["result"])
                    if "sqlstate" in message:
                        raise CandidateError(message["sqlstate"])
                    if "error" in message:
                        raise CandidateError("python-error", message["error"])
                    if time.monotonic() >= deadline:
                        raise CandidateError("worker-timeout", "The candidate exceeded its execution deadline.")
                    reply(proc, query(conn, message, deadline))
                raise CandidateError("worker-limit", "The candidate exceeded the 100-query limit.")
            except (BrokenPipeError, ValueError, KeyError, TypeError) as exc:
                raise CandidateError("worker-protocol", str(exc)) from None
            finally:
                if proc.poll() is None:
                    proc.kill()
