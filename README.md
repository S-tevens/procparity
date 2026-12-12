# ProcParity

**Verified AI migration of database stored procedures to Python services.**

ProcParity uses Gemini to record what a legacy stored procedure *actually does today*, translate it into a Python service function, and then **prove or disprove** that the two behave the same by replaying one shared test suite against both. Reviewers get side-by-side code, executable evidence and risk flags, then accept, edit or reject each migration.

> Built for the NTT DATA / Google Cloud challenge **"Verified AI Modernization of Legacy Code"**, focus direction **04: Stored-procedure refactoring**, combined with **03: Characterization test generation**.

> [!NOTE]
> **Project status: runnable prototype.** The browser workspace, CLI and evaluation runner work with thirteen authored PostgreSQL routines. Live Gemini mode uses the model configured in your environment. [Authored evaluation results](eval/results/summary.md) and [demo script](docs/demo-script.md).

---

## Quick start (60 seconds)

You need Docker. No API key is required for the prepared demo.

```bash
git clone https://github.com/S-tevens/procparity && cd procparity
docker compose up --build --wait          # PostgreSQL 17 + the app on port 8501
```

1. Open <http://localhost:8501> and click **Check every sample**. Thirteen routines run, each on fresh databases, and land on the board.
2. Open **Half-cent fee**: a 5% fee on `0.10` is half a cent. PostgreSQL rounds it to `0.01`, the one-shot Python to `0.00`. The **Differences** step shows both values and the likely cause.
3. In **Decision**, accept it and download the bundle: the Python as a ready module and a pytest file that replays every test.

From a terminal or CI, the same checks fail the build on any difference:

```bash
docker compose exec app procparity check --all-samples --fail-on-diff --report /tmp/parity.html
```

For live translation with your own routines, add `GEMINI_MODEL` and `GEMINI_API_KEY` to `.env` (see [Configuration](#configuration)).

---

## Judge walkthrough

1. Start the stack with `docker compose up --build --wait`.
2. Open [the showcase](http://localhost:8501/showcase), run the rounding case, then inspect its Impact Map and download the accepted evidence bundle.
3. For the track's live model demonstration, use **Open Gemini run setup** after configuring credentials.
4. See [final-round materials](docs/final-round.md) for the evidence checklist, demo order and judge questions.

Run `python3 eval/smoke_demo.py` against the running stack to check the authored demo through the same API used in the browser.

## Table of contents

- [Why this exists](#why-this-exists)
- [How it works](#how-it-works)
- [What each check proves (and what it does not)](#what-each-check-proves-and-what-it-does-not)
- [Quick start (60 seconds)](#quick-start-60-seconds)
- [Architecture](#architecture)
- [Where Gemini runs inside the product](#where-gemini-runs-inside-the-product)
- [Technology](#technology)
- [Getting started](#getting-started)
- [Configuration](#configuration)
- [Legacy samples](#legacy-samples)
- [Evaluation](#evaluation)
- [Baseline](#baseline)
- [Reviewer experience](#reviewer-experience)
- [Safety, reliability and error handling](#safety-reliability-and-error-handling)
- [Repository layout](#repository-layout)
- [Roadmap](#roadmap)
- [Limitations](#limitations)
- [Pilot outline for a larger codebase](#pilot-outline-for-a-larger-codebase)
- [Risks and mitigations](#risks-and-mitigations)
- [Contributing](#contributing)
- [License](#license)

---

## Why this exists

Teams inherit stored procedures that nobody documented and nobody tested. They hold years of business rules: pricing, eligibility, fees, reconciliation.

An AI translation of such a procedure into application code usually *looks* right. It can still silently change:

| Category | Example of silent drift |
|---|---|
| NULL semantics | `WHERE discount <> 0` drops NULL rows in SQL; `if discount != 0` keeps `None` in Python |
| Arithmetic | Integer division `7 / 2 = 3` in SQL vs `3.5` in Python |
| Rounding | `ROUND(2.5)` in Postgres numeric is `3`; Python's `round(2.5)` is `2` (banker's rounding) |
| Dates and time zones | `timestamp` vs `timestamptz`, `date_trunc`, month-end arithmetic |
| Strings | Trailing-space trimming on `char(n)`, collation-dependent comparison |
| Ordering | Row order assumed but never guaranteed without `ORDER BY` |
| Errors and transactions | An exception that rolled back three writes now leaves two committed |
| Side effects | Audit rows, counters or status flags that the translation forgot to write |

"It compiles" or "it ran once" does not establish behavioural equivalence. Writing characterization tests by hand is the slow part, so most teams skip it and review by reading. **ProcParity makes the evidence cheap to produce.**

### Challenge framing

| Brief requirement | Choice |
|---|---|
| Primary user | Modernization engineer migrating database logic into an application service |
| Supporting stakeholders | QA lead (coverage evidence), application owner (low risk), security reviewer (sensitive logic flagged) |
| Bottleneck | Engineers cannot trust a migrated procedure without hours of manual comparison and ad hoc test writing |
| Measurable outcome | Result parity on a sample database, procedures converted with no manual fixes, reviewer minutes per procedure |
| Legacy artefact | Stored procedures (PL/pgSQL for the prototype) |
| Target stack | Python service functions |
| Gemini use | Test input generation, translation, repair from failures, per-function risk explanation |

---

## How it works

```
 Supply ─► Understand ─► Characterize ─► Migrate ─► Verify ─┬─► Score ─► Review ─► Export
                                                            │
                                                     Repair ◄┘ (on failures, capped retries)
```

1. **Supply.** Upload a procedure (`.sql`) plus a schema and seed data, or pick a bundled sample. Optionally add your own test inputs.
2. **Understand.** Gemini returns a plain-language summary, parameters and return type, tables read and written, and a risk list (NULLs, rounding, dates, loops, error handling).
3. **Characterize.** Gemini proposes test inputs: boundaries, NULLs, empty sets, bad values, large values. The runner executes each one against the **real procedure** on a fresh database snapshot and records the return value, result rows, changed rows and any error. *This recorded behaviour is the oracle.*
4. **Migrate.** Gemini translates the procedure into a Python function that talks to the database through a thin data-access layer. Each block carries a comment linking it back to the original source lines.
5. **Verify.** The same inputs run against the Python version on an identical fresh snapshot. A comparator diffs results, side effects and errors.
6. **Repair.** Failing cases (input, expected, actual, diff) go back to Gemini for a revised translation. Every attempt is logged. The loop stops at a retry cap.
7. **Score.** Coverage of the original procedure and a mutation score for the suite are computed.
8. **Review.** The reviewer sees side-by-side code, per-test results, the evidence summary and risk flags, and accepts, edits or rejects. Unverified or security-sensitive logic requires explicit acknowledgement.
9. **Re-evaluate.** One documented command reruns the pipeline and the baseline for the report.

**Core rule:** Gemini's own claim that two versions are equivalent is never treated as evidence. Only executed results count.

---

## What each check proves (and what it does not)

| Check | Proves | Does not prove |
|---|---|---|
| Output parity on generated tests | Same results on those inputs | Same results on inputs nobody generated |
| Side-effect comparison (table state after run) | Writes match on those inputs | Behaviour under concurrency or other isolation levels |
| Branch coverage of the original | How much of the procedure the tests reach | That reached branches were asserted well |
| Mutation score of the suite | How sensitive the suite is to real behavioural changes | Completeness of the suite |
| Error-case comparison | Error type and message class match | Exact error text across drivers |
| Held-out test set (Set B) | The repair loop did not just overfit its own tests | Behaviour outside both sets |
| Human review gate | Intent and business meaning | Anything the reviewer did not read |

This table is shown in the review UI too, so uncertainty is stated rather than hidden.

---

## Architecture

```mermaid
flowchart LR
    subgraph Browser
        UI["Workspace<br/>board · steps · decision"]
    end
    CLI["procparity check<br/>CLI / CI"]
    subgraph App["App container (FastAPI)"]
        API["API + run store<br/>SQLite"]
        PIPE["Pipeline<br/>characterize · translate · repair"]
        CMP["Comparator + explanations<br/>exact numeric, NULL, row order"]
        EVD["Evidence<br/>coverage · mutation · export"]
        BRK["Query broker<br/>pglast allowlist"]
        WRK["Sandboxed worker<br/>AST allowlist · seccomp · rlimits"]
    end
    GEM["Gemini API<br/>3-key fallback"]
    subgraph PG["PostgreSQL 17 (internal network)"]
        TPL["Template DB per run"]
        CASE["Fresh DB per test"]
    end
    UI --> API
    CLI --> PIPE
    API --> PIPE
    PIPE -->|"prompts: summary, tests A/B,<br/>translation, repair, notes"| GEM
    PIPE -->|"original routine"| CASE
    PIPE --> WRK
    WRK -->|"db.execute requests"| BRK
    BRK -->|"one statement, savepoint"| CASE
    TPL -. "CREATE DATABASE … TEMPLATE" .-> CASE
    PIPE --> CMP --> EVD --> API
```

Each test runs twice on identical, separate databases: once through the original PL/pgSQL routine and once through the Python candidate. The candidate never holds a connection; it asks the broker, which parses every query before PostgreSQL sees it. See [How we keep generated code safe](docs/safety.md) (also served at `/safety`).

### Components

| Component | Responsibility |
|---|---|
| **Web UI** | Upload, procedure summary, test list, side-by-side diff, evidence panel, accept / edit / reject, export |
| **API server** | FastAPI. Create run, get run, list tests, record review decision |
| **Gemini service** | Single module wrapping every model call (summary, test generation, translation, repair, risk notes). Handles retries, timeouts, structured JSON output, token counting and error reporting |
| **Test runner** | Creates a fresh database from a template per test (or rolls back a transaction), executes the original procedure and the Python function, captures output |
| **Comparator** | Normalizes results (type coercion, exact decimal comparison, row order only where the procedure has an explicit `ORDER BY`) and produces a structured diff |
| **Evidence and scoring** | Instrumented coverage of the procedure, mutation testing of the translated code, summary metrics |
| **Run log** | Stores every Gemini call and every run, including failures and retries |

---

## Where Gemini runs inside the product

Gemini is a runtime component of ProcParity, not just a coding assistant used during development.

| Feature | Gemini role | Output format |
|---|---|---|
| Procedure summary and risk list | Reads the source and explains it | JSON: `summary`, `params`, `tables`, `risks` |
| Test input generation | Proposes inputs covering boundaries and edge cases from the source and schema | JSON list of cases, each with a stated purpose and branch tag |
| Translation | Converts the procedure to Python with source-line references | Python code plus a line map |
| Repair | Receives failing cases and diffs, returns a corrected translation | Python code plus a changelog |
| Reviewer notes | Explains each non-trivial difference or risk in plain language | Short text per flagged item |

Rules applied to every call:

- Structured output (JSON schema) for tests and line maps, so they can be validated.
- Every generated test input is validated against the procedure's parameter types before it runs.
- Model name, prompt version, token counts and latency are recorded per call.
- The exact model used for each feature is listed in `eval/results/` alongside the numbers it produced.

---

## Technology

| Layer | Choice | Notes |
|---|---|---|
| Database | PostgreSQL in Docker, PL/pgSQL procedures | Reproducible, free, realistic |
| Service language | Python 3.11+ | `psycopg` for database access |
| LLM | Gemini via the Gemini API (Vertex AI optional) | Model recorded per feature |
| API | FastAPI | |
| UI | HTML, CSS and JavaScript served by FastAPI | One local app port |
| Mutation testing | Bounded Python AST operator changes | Executed against the parity suite |
| Procedure coverage | `RAISE NOTICE` branch markers in an instrumented copy | Labelled as instrumented-copy coverage |
| Packaging | Docker Compose | One command to start |
| Hosting | Local Docker Compose | Cloud pilot outlined below |

---

## Getting started

### Run the local prototype

With Docker and Compose available, run this from the repository:

```bash
docker compose up --build
```

Open <http://localhost:8501> for the workspace, or <http://localhost:8501/docs> for the API. Pick a sample and run **Authored demo** to execute the workflow without credentials.

To use live Gemini, copy `.env.example` to `.env`, set `GEMINI_MODEL` and `GEMINI_API_KEY`, and restart the app. For Vertex AI, set `USE_VERTEX=true`, a project and location, and make application default credentials available to the app process. Gemini mode supports both bundled samples and uploads. Upload one PL/pgSQL function or procedure and any schema and seed it needs. Use public or synthetic data.

Native development is **Linux only**: the Python sandbox uses the `resource` module and `libseccomp.so.2`, which Windows and macOS do not provide. On Windows or macOS use Docker Compose. For native Linux development with Python 3.11 or newer, install `libseccomp2` and point `DATABASE_URL` at a disposable PostgreSQL server with an administrative fixture-creation role.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[test]'
uvicorn procparity.api:app --port 8501
```

### Run the tests

The integration tests need PostgreSQL and the Linux sandbox, so run them inside the app container (this works on Windows, macOS and Linux):

```bash
docker compose up --build --wait
docker compose cp tests app:/tmp/procparity-tests
docker compose exec -T app python -m venv --system-site-packages /tmp/test-env
docker compose exec -T app /tmp/test-env/bin/pip install "pytest>=8,<10" "httpx>=0.28,<1" "sqlalchemy>=2,<3"
docker compose exec -T app /tmp/test-env/bin/python -m pytest -q /tmp/procparity-tests
python eval/smoke_demo.py
```

`eval/ui_smoke.py` drives the workspace in Chromium with Playwright: it starts a sample, opens every review step, accepts, downloads the bundle, and fails on any console error. CI runs it after the API smoke test and a `procparity check --all-samples --fail-on-diff` gate.

In Git Bash on Windows, run `export MSYS_NO_PATHCONV=1` first so container paths such as `/tmp/...` are not rewritten.

### Run the evaluation

```bash
make eval
make eval-live
```

Each command runs the pipeline and baseline three times per sample and writes CSV metrics, JSONL run logs, structured failures and a Markdown summary under `eval/results/`. The live command requires Gemini configuration and writes to `eval/results/live/`. For native development use `python eval/run_eval.py --mode demo` or `--mode gemini`.

### Live results

[One-shot vs ProcParity on gemini-3.5-flash](eval/results/live-flash/comparison.md): 10 completed runs before the free-tier quota ran out, ProcParity at full parity on all 10, the one-shot on 9 (notes in [RUN-NOTES](eval/results/live-flash/RUN-NOTES.md)). The earlier [Flash-Lite run](eval/results/live/summary.md) shows the repair loop at work. Rebuild a table from any evaluation with `python eval/compare.py <results folder> --input-usd <rate> --output-usd <rate>`.

### Check from the command line or CI

```bash
procparity check --sample half_cent_fee --fail-on-diff -v       # one bundled sample
procparity check --all-samples --report parity.html --json parity.json
procparity check routines/*.sql --schema schema.sql --seed seed.sql --mode gemini --fail-on-diff
```

Each routine gets its own fixture. `--report` writes a one-page dashboard for the whole batch, `-v` prints the likely cause of each difference, and the exit status is `1` when `--fail-on-diff` is set and any test differs, `2` when a run could not complete. Inside Docker, prefix commands with `docker compose exec app`. The browser offers the same batch as **Check every sample**, and `/api/batches/report` serves the dashboard.

### Use an accepted migration

An accepted run downloads as a zip containing:

| File | Purpose |
|---|---|
| `<routine>_migrated.py` | The accepted Python with a psycopg 3 adapter. Call `<routine>(conn, *args)`; it runs atomically, so a raised SQLSTATE rolls back its writes as the routine did |
| `<routine>_sqlalchemy.py` | The same verified logic on a SQLAlchemy 2 `Connection` |
| `test_<routine>_parity.py` + `cases.json` | pytest replay of every recorded comparison against any disposable PostgreSQL, for each installed target |
| `evidence.md` / `.pdf`, `release.json` | The evidence report, approval and SHA-256 of every file |

```bash
PROCPARITY_TEST_DATABASE_URL=postgresql://user:pass@localhost/scratch pytest test_half_cent_fee_parity.py
```

To re-run the original routine and the candidate side by side in ProcParity's own sandbox instead, use `python -m procparity.replay /path/to/unzipped-bundle`.

---

## Configuration

All settings come from environment variables. Copy [`.env.example`](.env.example) to `.env`. Never commit `.env`.

| Variable | Purpose | Default |
|---|---|---|
| `GEMINI_API_KEY` | API key for live Gemini Developer API calls | unset |
| `GEMINI_API_KEYS` | Optional comma-separated fallback keys. On quota (429), overload or timeout (5xx) or auth errors the client moves to the next key; run logs record the key slot, never the key | unset |
| `GEMINI_MODEL` | Model used for live translation and repair | unset |
| `GEMINI_MODEL_FAST` | Model used for summaries, test generation and review notes | `GEMINI_MODEL` |
| `USE_VERTEX` | `true` to use Vertex AI instead of the Gemini API | `false` |
| `GOOGLE_CLOUD_PROJECT` / `GOOGLE_CLOUD_LOCATION` | Vertex AI project and region | none |
| `DATABASE_URL` | Postgres connection for the throwaway sample database | compose default |
| `REPAIR_MAX_ATTEMPTS` | Retry cap for the repair loop | `3` |
| `GEMINI_TIMEOUT_SECONDS` | Per-call timeout | `60` |
| `SANDBOX_TIMEOUT_SECONDS` | Timeout for executing generated Python | `10` |
| `RUN_DB` | SQLite run history path | `var/runs.sqlite` |
| `GEMINI_INPUT_USD_PER_MILLION` and `GEMINI_OUTPUT_USD_PER_MILLION` | Optional cost estimate rates, with `GEMINI_FAST_…` equivalents | unset |

---

## Legacy samples

The procedure set is graded so results show both the happy path and the honest limits.

| Tier | Count | Example behaviour | Purpose |
|---|---|---|---|
| Easy | 2–3 | Simple lookups, a calculation with one branch | Show the happy path |
| Medium | 3–4 | Cursor loops, aggregations, rounding, date arithmetic | Show where the baseline starts failing |
| Hard | 2–3 | NULL-sensitive conditions, multi-table writes, exception handling, dynamic SQL | Show honest limits and manual fixes |

At least one procedure contains a deliberately subtle behaviour, such as `ROUND` on half-way numeric values or integer division, to demonstrate verification catching a plausible but wrong translation.

| Routine | Tier | The trap a plausible translation falls into |
|---|---|---|
| `half_cent_fee` | Easy | Python's half-to-even rounding against PostgreSQL's half-away-from-zero |
| `account_balance` | Easy | A zero balance versus a missing account |
| `split_units` | Easy | Integer division truncating toward zero for negatives |
| `monthly_payments` | Medium | Calendar month bounds including 29 February |
| `payment_bands` | Medium | `>=` versus `>` at a threshold, ordered rows |
| `eligible_accounts` | Medium | Three-valued logic: NULL discounts drop out of `WHERE` |
| `average_discount` | Medium | `avg()` skips NULLs; counting them as zero changes the answer |
| `days_overdue` | Medium | `+ interval '1 month'` clamps 31 January to 29 February; 30 days is not a month |
| `top_payments` | Medium | `ORDER BY` ties under `LIMIT` need the same tie-break |
| `post_payment` | Hard | A procedure that writes two tables; the audit row is easy to drop |
| `audit_count` | Hard | Dynamic SQL replaced by a validated, parameterized filter |
| `apply_interest` | Hard | A cursor loop crediting interest, with half-cent ties on every row |
| `transfer_funds` | Hard | An exception after the debit must roll the whole transfer back |

Besides the authored and model-written inputs, every routine gets **generated boundary inputs** derived from its parameter types alone: NULL, zero, signs, half-cent ties, type limits, empty strings and leap days. They are added to the kept-back set, so it is never empty and no model chose them.

**Sources and licences.** Samples come from public sources with permissive licences, or are written for this prototype. Each sample's origin and licence is listed in `LICENSES.md`. Authored samples are labelled as such and are never presented as real client code. All data is public or synthetic.

---

## Evaluation

### Metrics

| Metric | Definition |
|---|---|
| Result parity | Share of test cases where original and migrated outputs, side effects and error class all match |
| Converted with no manual fixes | Count and percent of procedures with 100% parity on the full suite and no human edit |
| Branch coverage of the original | Branches exercised by the suite ÷ total branches (instrumented copy) |
| Mutation score | Mutants killed ÷ executed operator mutants. Equivalent mutants may survive. |
| Held-out parity | Parity on Set B, which the repair loop never sees |
| Repair attempts | Attempts needed to reach full parity, per procedure |
| Time per procedure | Wall-clock for pipeline and baseline |
| Tokens and cost per procedure | From the run log, for pipeline and baseline |
| Reviewer effort | Minutes to review with and without the evidence panel (small sample) |

### Held-out set

The repair loop sees failing tests, so it can overfit to them. Two independent test sets are generated:

- **Set A** is used for characterization and repair.
- **Set B** is generated separately (different seed or prompt variant) and used only for final reporting.

Parity is reported on both. A gap between them is reported as a finding.

### Coverage inside PL/pgSQL

Add `/* pp:branch_name */` at branch entry points to enable instrumented-copy coverage. ProcParity runs that copy separately and checks observable parity with the original before counting notices. The UI displays generated purpose labels for uninstrumented routines without a coverage ratio.

### Mutation testing

Mutation testing runs on the **migrated Python function** with the generated suite as the test set. Survivors are flagged. Equivalent mutants inflate the denominator and cannot be eliminated automatically, so the score is a **sensitivity indicator, not a proof**.

### Reproducibility

- One command (`make eval`) runs everything and writes CSV plus a Markdown summary.
- Fixed seeds where possible. Gemini output is not fully deterministic, so each procedure runs at least three times and the spread is reported.
- Raw run logs include failed and retried runs and are written alongside the summary.

---

## Baseline

**Live baseline:** single-shot Gemini translation. One prompt with the procedure and schema returns Python. No test generation, no repair loop, no execution feedback.

**Authored demo baseline:** a fixture-specific Python candidate illustrates a concrete translation failure. One fixture intentionally starts at full parity.

**Secondary baseline (optional):** a timed manual workflow on two procedures, reported as a small sample rather than a general claim.

**Held constant:** same procedures, same seed database, same test inputs (the generated suite also runs against the baseline output), same model, same temperature, same comparator.

**Targets, set before running:**

- Parity on the easy and medium tiers at least **20 percentage points** above the baseline.
- **Zero** cases where the pipeline reports "verified" and a held-out test then fails.
- Reviewer time per procedure lower than the manual estimate.

These are targets, not promises. Whatever the numbers are, they get reported.

---

## Reviewer experience

For each procedure the review screen shows:

1. **Summary and risks** from Gemini, labelled as AI-generated.
2. **Side-by-side code:** original SQL on the left, Python on the right, with the line map highlighting corresponding blocks.
3. **Evidence panel:** pass/fail per test with its purpose, coverage, mutation score, held-out result and repair history.
4. **Failure diff viewer:** input, expected, actual.
5. **Flags:**
   - *Unverified:* any logic not exercised by a passing test.
   - *Security-sensitive:* dynamic SQL, privilege changes, authentication or payment-related names, string concatenation into queries.
6. **Actions:** accept, edit (inline editor, then tests re-run), reject. Every decision and edit is stored with a timestamp.
7. **Export:** accepted code, the test suite and an evidence report in Markdown or PDF.

**Gate:** nothing is marked *ready to merge* unless it passes the full suite, and flagged sections need an explicit reviewer acknowledgement.

---

## Safety, reliability and error handling

| Concern | Handling |
|---|---|
| Credentials | API key via environment variable or secret manager. Never in the repo, logs or UI. `.env.example` provided |
| Provenance | Every output shows its origin (original, Gemini-generated, human-edited), model name and prompt version |
| Sandboxing | Five barriers: AST allowlist, an isolated worker with empty builtins, seccomp and rlimits, a parsing query broker, and a fresh database per test. Details and recorded attempts in [docs/safety.md](docs/safety.md) |
| Invalid input | Malformed SQL, unsupported dialect, missing schema or empty procedure produce a clear message without calling the model |
| API failures | Timeouts, rate limits, malformed JSON and safety blocks get bounded retries with backoff, then fail visibly with the reason. Each retry is logged |
| Uncertainty | Unverified status is shown explicitly. "Suggested by Gemini" is kept distinct from "passed executable checks" |
| Data handling | Only public or synthetic data. For a real pilot: Vertex AI in an approved region, and no confidential code to a public endpoint without approval |

---

## Repository layout

```
procparity/
  docker-compose.yml
  Dockerfile
  samples/                # thirteen authored routines, schema and seed
  src/procparity/          # model, runner, evidence, CLI, API and browser workspace
  eval/run_eval.py         # baseline and pipeline evaluation
  eval/results/           # measured PostgreSQL demo results
  tests/                  # comparator, review and provider-contract checks
  docs/                   # plan, architecture, limits and demo
```

See [architecture](docs/architecture.md) for component details.

---

## Roadmap

Thin end-to-end slice first, then widen.

| Phase | Goal | Done when | Priority |
|---|---|---|---|
| 0. Setup | Repo, Docker Postgres, schema and seed, Gemini access, procedure set chosen | `docker compose up` works, one procedure runs | Must |
| 1. Thin slice | One easy procedure: Gemini translates, runner compares on hand-written inputs | Parity table prints for one procedure | Must |
| 2. Characterization | Gemini generates, validates and records test inputs | Suites stored for 3 procedures | Must |
| 3. Baseline | Single-shot translation against the same suite | Baseline numbers for all procedures | Must |
| 4. Repair loop | Feed failures back, cap retries, log attempts | Measurable improvement on the medium tier | Should |
| 5. Review UI | Side-by-side, evidence panel, accept / edit / reject | Reviewer completes the flow without a terminal | Must (basic) |
| 6. Evidence depth | Coverage, held-out Set B, mutation score | Numbers for all procedures | Should / Stretch |
| 7. Hardening | Invalid input, API failures, sandbox, security flags | Failure demos work | Should |
| 8. Evaluation and docs | Three-repeat runs, results tables, limitations | Reproducible with one command | Must |
| 9. Demo | Script, rehearsal, labelled backup recording | Under the time limit, rehearsed twice | Must |

### Implementation status

- [x] Browser workflow, PostgreSQL fixture runner and authored demo
- [x] Gemini integration, baseline, characterization and bounded repair
- [x] Review, revision history, evidence and replayable exports
- [x] Three-repeat authored evaluation and demo script
- [ ] Credentialed Gemini evaluation and timed human review
- [ ] Challenge rehearsal and backup recording

---

## Limitations

See [prototype limits](docs/limitations.md) for the execution and fixture contract.

- Parity holds only for the inputs that were tested. Set B reduces, but does not remove, this gap.
- No claim about **performance equivalence**, **concurrency and locking semantics**, or **isolation-level** behaviour.
- The database **permissions model** is not migrated or checked.
- PL/pgSQL coverage comes from an instrumented copy and may be approximate.
- Mutation score is a sensitivity indicator; equivalent mutants distort it.
- Very large procedures and vendor-specific features (other dialects, extensions) are out of scope for the prototype.
- Gemini output varies between runs; results are reported as a spread over repeats.

---

## Pilot outline for a larger codebase

- **Tooling:** run in the customer's cloud project on Vertex AI, with the pipeline as a containerized Cloud Run job or batch job.
- **Integration:** read procedures from a code repository or a database catalog export; deliver accepted services and tests as pull requests.
- **Scale:** process procedures in batches and triage by risk score so reviewers see the hardest ones first.
- **Data residency:** keep code and data in the approved region; confirm model data-handling terms.
- **Effort estimate:** time and cost per procedure from the run log, extrapolated, with uncertainty stated.

---

## Risks and mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Scope too large | Nothing finished | Thin slice first; mutation and coverage are stretch goals |
| Gemini free-tier rate limits | Slow or failed evaluation | Cache responses, batch work, run evaluations early |
| Flaky database state | Unreliable parity numbers | Fresh snapshot or rolled-back transaction per test |
| Non-deterministic model output | Results vary between runs | Three or more repeats, report spread, version prompts |
| Overfitting to its own tests | False assurance | Held-out Set B, report both |
| Coverage inside PL/pgSQL is hard | Missing metric | Fall back to approximate coverage, labelled |
| Equivalent mutants | Misleading mutation score | Call it a sensitivity indicator, inspect survivors |
| Weak legacy samples | Less convincing story | Labelled authored procedures alongside public ones |
| Demo failure | Bad impression | Labelled backup recording, plus live failure-handling demos |

---

## Contributing

Suggested split for a team of three to four:

- **A:** Gemini service, prompts, structured outputs, repair loop
- **B:** Database, runner, comparator, snapshots
- **C:** UI, review flow, export
- **D (or shared):** evaluation script, baseline, metrics, README, demo

Open an issue before large changes. Never commit API keys or `.env` files.

The full design document, including open questions for the organisers, is in [docs/project-plan.md](docs/project-plan.md).

---

## License

Code in this repository is released under the [MIT License](LICENSE). Legacy sample procedures keep their original licences, listed in `LICENSES.md`.
