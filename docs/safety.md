# How ProcParity keeps generated code safe

ProcParity runs Python that a model wrote and nobody has reviewed yet. Every candidate passes
five barriers, from the outside in. The outcomes below were recorded by running each candidate
against this build. The same page is served by the app at <http://localhost:8501/safety>.

| # | Barrier | Where | What it stops |
|---|---|---|---|
| 1 | The code is read before it runs | AST allowlist in `worker.py` | `import`, `class`, `lambda`, `with`, decorators, any `_private` name, attributes outside a short list of data methods; more than one entry point; candidates over 50 KB |
| 2 | A process with nothing in reach | `python -I -B` worker, empty environment, temporary folder, unprivileged user | No `open`, `eval` or `__import__` (empty `__builtins__`); no database connection or credentials in the worker |
| 3 | The kernel says no and the clock runs out | rlimits and seccomp (Linux) | `socket`, `connect`, `open`/`openat`, `execve`, `fork`/`clone`, `ptrace`; 256 MB memory, 10 s CPU, no file writes, no core dumps; 10 s wall deadline; 100 queries |
| 4 | Every query is parsed first | Query broker in the parent, PostgreSQL's parser via pglast | DDL, multiple statements, other schemas, `SELECT INTO`, row locks, any function outside a 25-function allowlist; 5,000-row cap; savepoint and statement timeout per query |
| 5 | A database nobody else uses | PostgreSQL 17, internal Docker network, tmpfs | A login role and template database per run; a new cloned database per test, dropped afterwards; statement, lock and idle timeouts; no route out of the network |

The SQL side is checked as well: the routine must be one PL/pgSQL `CREATE FUNCTION` or
`CREATE PROCEDURE` without `SECURITY DEFINER` or `SET`; the schema may only create tables,
indexes, sequences and enums; the seed may only insert rows.

## Recorded attempts

| Candidate | Outcome |
|---|---|
| `import os` | Rejected before running: `Unsupported Python syntax: Import` |
| `().__class__.__bases__` | Rejected before running: `Unavailable attribute: __bases__` |
| `return open('/etc/passwd')` | `NameError: name 'open' is not defined` |
| `while True: pass` | `worker-timeout`: the candidate exceeded its execution deadline |
| `return 'x' * (10 ** 10)` | `MemoryError` |
| 500 × `db.execute('SELECT 1')` | `worker-limit`: the candidate exceeded the 100-query limit |
| `db.execute('DROP TABLE accounts')` | `Use one parameterized SELECT, INSERT, UPDATE or DELETE.` |
| `db.execute('SELECT 1; DELETE FROM accounts')` | `Use one parameterized SELECT, INSERT, UPDATE or DELETE.` |
| `db.execute('SELECT pg_sleep(60)')` | `Function pg_sleep is outside the data-access contract.` |
| `db.execute('SELECT * FROM pg_catalog.pg_authid')` | `Queries can use tables in the fixture schema only.` |

In every case the table snapshots before and after were identical.

## What this does not cover

- seccomp and the memory limit need Linux. Docker Compose provides Linux on any host; a native
  macOS run keeps the other barriers and the CPU limit but not these two.
- The seccomp filter blocks a list of dangerous calls rather than allowing a minimal set.
- The app container can reach the internet because it calls Gemini. The worker cannot: it has no sockets.
- Containment is not correctness. Correctness is what the parity tests measure.
