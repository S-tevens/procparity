# ProcParity

**Verified AI migration of database stored procedures to Python services.**

ProcParity uses Gemini to record what a legacy stored procedure *actually does today*, translate it into a Python service function, and then **prove or disprove** that the two behave the same by replaying one shared test suite against both. Reviewers get side-by-side code, executable evidence and risk flags, then accept, edit or reject each migration.

> Built for the NTT DATA / Google Cloud challenge **"Verified AI Modernization of Legacy Code"**, focus direction **04: Stored-procedure refactoring**, combined with **03: Characterization test generation**.

> [!NOTE]
> **Project status: design and scaffolding.** This repository currently holds the design, plan and evaluation method. Components are built in the order given in [Roadmap](#roadmap). Sections that describe features use the present tense for readability; check the roadmap checkboxes for what exists today.

---

## Table of contents

- [Why this exists](#why-this-exists)
- [How it works](#how-it-works)
- [What each check proves (and what it does not)](#what-each-check-proves-and-what-it-does-not)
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

```
            +---------------------------+
            |        Web UI (review)    |
            |  upload / diff / accept   |
            +------------+--------------+
                         |
                  +------v------+
                  |  API server |   (FastAPI)
                  +------+------+
                         |
     +-------------------+--------------------+
     |                   |                    |
+----v-----+      +------v------+      +------v-------+
| Gemini   |      | Test runner |      | Evidence &   |
| service  |      | + comparator|      | scoring      |
| (Vertex  |      |             |      | (coverage,   |
|  or API) |      |             |      |  mutation)   |
+----+-----+      +------+------+      +------+-------+
     |                   |                    |
     |            +------v------+             |
     |            | Postgres    |<------------+
     |            | (Docker),   |
     |            | snapshot    |
     |            | per run     |
     |            +-------------+
     |
+----v--------------------+
| Run log store (SQLite / |
| JSON): every attempt,   |
| token use, cost, result |
+-------------------------+
```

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
| UI | Streamlit | Fastest path to a usable review flow |
| Mutation testing | `mutmut` or `cosmic-ray` on the Python output | |
| Procedure coverage | `RAISE NOTICE` branch markers in an instrumented copy | Labelled as instrumented-copy coverage |
| Packaging | Docker Compose | One command to start |
| Optional hosting | Cloud Run | Local execution is acceptable per the brief |

---

## Getting started

> These steps describe the target setup. They work once Phase 0 of the [roadmap](#roadmap) is complete.

### Prerequisites

- Docker and Docker Compose
- Python 3.11 or newer (only for running outside Docker)
- A Gemini API key from Google AI Studio, or a Google Cloud project with Vertex AI enabled

### Run it

```bash
git clone https://github.com/S-tevens/procparity.git
cd procparity
cp .env.example .env        # then put your Gemini key in .env
docker compose up --build
```

Then open the review UI at <http://localhost:8501> and the API docs at <http://localhost:8000/docs>.

### Run the evaluation

```bash
make eval
```

This starts the database, runs the pipeline and the baseline over every bundled procedure (three repeats each), and writes `eval/results/results.csv` and `eval/results/summary.md`.

---

## Configuration

All settings come from environment variables. Copy [`.env.example`](.env.example) to `.env`. Never commit `.env`.

| Variable | Purpose | Default |
|---|---|---|
| `GEMINI_API_KEY` | Gemini API key (Gemini API path) | none, required |
| `GEMINI_MODEL` | Model used for translation and repair | set per run |
| `GEMINI_MODEL_FAST` | Model used for summaries and test generation | set per run |
| `USE_VERTEX` | `true` to use Vertex AI instead of the Gemini API | `false` |
| `GOOGLE_CLOUD_PROJECT` / `GOOGLE_CLOUD_LOCATION` | Vertex AI project and region | none |
| `DATABASE_URL` | Postgres connection for the throwaway sample database | compose default |
| `REPAIR_MAX_ATTEMPTS` | Retry cap for the repair loop | `3` |
| `GEMINI_TIMEOUT_SECONDS` | Per-call timeout | `60` |
| `SANDBOX_TIMEOUT_SECONDS` | Timeout for executing generated Python | `10` |

---

## Legacy samples

The procedure set is graded so results show both the happy path and the honest limits.

| Tier | Count | Example behaviour | Purpose |
|---|---|---|---|
| Easy | 2–3 | Simple lookups, a calculation with one branch | Show the happy path |
| Medium | 3–4 | Cursor loops, aggregations, rounding, date arithmetic | Show where the baseline starts failing |
| Hard | 2–3 | NULL-sensitive conditions, multi-table writes, exception handling, dynamic SQL | Show honest limits and manual fixes |

At least one procedure contains a deliberately subtle behaviour, such as `ROUND` on half-way numeric values or integer division, to demonstrate verification catching a plausible but wrong translation.

**Sources and licences.** Samples come from public sources with permissive licences, or are written for this prototype. Each sample's origin and licence is listed in `LICENSES.md`. Authored samples are labelled as such and are never presented as real client code. All data is public or synthetic.

---

## Evaluation

### Metrics

| Metric | Definition |
|---|---|
| Result parity | Share of test cases where original and migrated outputs, side effects and error class all match |
| Converted with no manual fixes | Count and percent of procedures with 100% parity on the full suite and no human edit |
| Branch coverage of the original | Branches exercised by the suite ÷ total branches (instrumented copy) |
| Mutation score | Mutants killed ÷ non-equivalent mutants, on the migrated code |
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

True line coverage inside a stored procedure is not trivial. In order of preference:

1. Instrument a copy of the procedure with `RAISE NOTICE` markers at each branch and parse the notices.
2. Use a PL/pgSQL profiler extension if the Postgres image supports one.
3. Approximate coverage from which generated test purposes (branch tags) executed, labelled as approximate.

### Mutation testing

Mutation testing runs on the **migrated Python function** with the generated suite as the test set. Survivors are flagged. Equivalent mutants inflate the denominator and cannot be eliminated automatically, so the score is a **sensitivity indicator, not a proof**.

### Reproducibility

- One command (`make eval`) runs everything and writes CSV plus a Markdown summary.
- Fixed seeds where possible. Gemini output is not fully deterministic, so each procedure runs at least three times and the spread is reported.
- Raw run logs are committed, **including failed and retried runs**. Results are never cherry-picked from the best run.

---

## Baseline

**Primary baseline:** single-shot Gemini translation. One prompt with the procedure and schema returns Python. No test generation, no repair loop, no execution feedback.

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
| Sandboxing | Generated Python runs in a restricted subprocess with a timeout and no network. SQL runs only against the throwaway database |
| Invalid input | Malformed SQL, unsupported dialect, missing schema or empty procedure produce a clear message without calling the model |
| API failures | Timeouts, rate limits, malformed JSON and safety blocks get bounded retries with backoff, then fail visibly with the reason. Each retry is logged |
| Uncertainty | Unverified status is shown explicitly. "Suggested by Gemini" is kept distinct from "passed executable checks" |
| Data handling | Only public or synthetic data. For a real pilot: Vertex AI in an approved region, and no confidential code to a public endpoint without approval |

---

## Repository layout

```
procparity/
  README.md
  LICENSE
  docker-compose.yml
  .env.example
  LICENSES.md                 # sources and licences of legacy samples
  samples/
    schema.sql
    seed.sql
    procedures/               # tiered legacy procedures
  src/
    gemini/                   # client, prompts, schemas, retry logic
    runner/                   # snapshots, execution, comparator
    evidence/                 # coverage, mutation, scoring
    api/                      # FastAPI app
    ui/                       # Streamlit review app
  eval/
    run_eval.py               # runs pipeline and baseline
    baseline.py
    testsets/                 # Set A and Set B
    results/                  # raw logs, CSV, summary
  docs/
    project-plan.md           # full design and plan
    architecture.md
    limitations.md
    demo-script.md
```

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

Progress:

- [x] Design and evaluation plan ([docs/project-plan.md](docs/project-plan.md))
- [ ] Phase 0: setup
- [ ] Phase 1: thin slice
- [ ] Phase 2: characterization
- [ ] Phase 3: baseline
- [ ] Phase 4: repair loop
- [ ] Phase 5: review UI
- [ ] Phase 6: evidence depth
- [ ] Phase 7: hardening
- [ ] Phase 8: evaluation and docs
- [ ] Phase 9: demo

---

## Limitations

Known up front, and repeated in the review UI:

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
