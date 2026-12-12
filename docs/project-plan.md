# ProcParity: Verified AI Migration of Stored Procedures

Challenge: NTT DATA / Google Cloud, "Verified AI Modernization of Legacy Code"
Focus direction: 04 Stored-procedure refactoring, combined with 03 Characterization test generation
Working name: **ProcParity** (rename freely)

---

## 1. One-paragraph pitch

Teams inherit database stored procedures that nobody documented and nobody tested. An AI translation to an application service looks right but can silently change NULL handling, rounding, ordering, or error behaviour. ProcParity uses Gemini to (1) generate a characterization test suite that records what a procedure actually does today, (2) translate it to a Python service function, and (3) replay the same tests against both versions and show the differences. Reviewers get side-by-side code, executable evidence and risk flags, and then accept, edit, or reject each migration. A mutation score tells them how much to trust a "parity" result.

## 2. Challenge framing (answers the brief's "choose one" requirement)

| Brief requirement | Our choice |
|---|---|
| One user | Modernization engineer migrating database logic into an application service |
| Supporting stakeholders | QA lead (wants coverage evidence), application owner (wants low risk), security reviewer (wants sensitive logic flagged) |
| One bottleneck | Engineers cannot trust a migrated procedure without hours of manual comparison and ad hoc test writing |
| One measurable outcome | Result parity on a sample database, number of procedures converted with no manual fixes, reviewer minutes per procedure |
| Legacy artefact | Stored procedures (PL/pgSQL for the prototype) |
| Target stack | Python service functions |
| Gemini use | Test input generation, translation, repair from failures, per-function risk explanation |

## 3. Problem statement

- Stored procedures often hold years of business rules (pricing, eligibility, fees, reconciliation) with few or no tests.
- A plausible translation can still differ on: NULL semantics, integer vs decimal arithmetic, rounding mode, date and timezone handling, string trimming and collation, row ordering, transaction and error behaviour, and side effects such as writes.
- Compilation or "it ran once" does not establish behavioural equivalence. The brief says this explicitly.
- Writing characterization tests by hand is the slow part, so most teams skip it and review by reading.

## 4. Solution overview

### 4.1 Workflow

1. **Supply.** The user uploads a procedure (SQL file) and a schema plus seed data (or picks a bundled sample). Optionally supplies their own test inputs.
2. **Understand.** Gemini produces a plain-language summary, a parameter and return description, tables read and written, and a list of risk areas (NULLs, rounding, dates, loops, error handling).
3. **Characterize.** Gemini generates test inputs (boundaries, NULLs, empty sets, bad values, large values). The runner executes each against the real procedure on a fresh database snapshot and records the outputs, the return values, the changed rows and any error. This recorded behaviour is the oracle.
4. **Migrate.** Gemini translates the procedure to a Python function that uses SQL through a thin data-access layer, with source-line comments linking each block back to the original lines.
5. **Verify.** The same inputs run against the Python version on an identical fresh snapshot. A comparator diffs results, side effects and errors.
6. **Repair (loop).** Failing cases (inputs, expected, actual, diff) go back to Gemini for a revised translation. Each attempt is logged. The loop stops at a retry cap.
7. **Score the evidence.** Coverage of the original procedure and a mutation score for the suite are computed.
8. **Review.** The user sees side-by-side code, per-test results, the evidence summary and risk flags. They accept, edit, or reject each change. Unverified or security-sensitive logic is marked for mandatory human review.
9. **Re-evaluate.** The documented evaluation script reruns the pipeline and the baseline for the report.

### 4.2 What each check proves, and what it does not

| Check | Proves | Does not prove |
|---|---|---|
| Output parity on generated tests | Same results on those inputs | Same results on inputs nobody generated |
| Side-effect comparison (table state after run) | Writes match on those inputs | Behaviour under concurrency or different isolation levels |
| Branch coverage of the original | How much of the procedure the tests reach | That reached branches were asserted well |
| Mutation score of the suite | How sensitive the suite is to real behavioural changes | Completeness of the suite |
| Error-case comparison | Error type and message class match | Exact error text across drivers |
| Human review gate | Intent and business meaning | Anything the reviewer did not read |

These go into the README and the review UI, so uncertainty is stated, not hidden.

## 5. Architecture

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

### 5.1 Components

- **Web UI:** upload, procedure summary, test list, side-by-side diff, evidence panel, accept / edit / reject, export. Built as HTML, CSS and JavaScript served by FastAPI (one port, no build step).
- **API server:** FastAPI. Endpoints for create run, get run, list tests, review decision.
- **Gemini service:** one module that wraps all model calls (summary, test generation, translation, repair, risk notes). It handles retries, timeouts, structured JSON output, token counting and error reporting.
- **Test runner:** creates a fresh database from a template for each test (or rolls back a transaction), executes the original procedure and the Python function, captures output.
- **Comparator:** normalizes results (type coercion, decimal comparison, row order only where the procedure has an explicit ORDER BY) and produces a structured diff.
- **Evidence and scoring:** coverage for the procedure, mutation testing on the translated code, summary metrics.
- **Run log:** every Gemini call and every run is stored, including failures.

### 5.2 Suggested technology

| Layer | Choice | Notes |
|---|---|---|
| Database | PostgreSQL in Docker, PL/pgSQL procedures | Reproducible, free, realistic enough |
| Service language | Python 3.11+ | psycopg for DB access |
| LLM | Gemini via the Gemini API (or Vertex AI) | Record the exact model name per feature |
| API | FastAPI | |
| UI | HTML, CSS and JavaScript served by FastAPI | Chosen: one port, no build step |
| Mutation testing | mutmut or cosmic-ray on the Python output | Confirm it works early |
| Coverage of the original procedure | Statement tracing in PL/pgSQL (see section 9) | Hardest part; keep it approximate |
| Packaging | docker compose | One command to start |
| Optional hosting | Cloud Run | Local execution is acceptable per the brief |

## 6. Gemini usage (be explicit in the README)

| Feature | Gemini role | Output format |
|---|---|---|
| Procedure summary and risk list | Reads source, explains it | JSON: summary, params, tables, risks |
| Test input generation | Proposes inputs covering boundaries and edge cases, from the source and the schema | JSON list of cases with a stated purpose per case |
| Translation | Converts the procedure to Python with source-line references | Python code plus a line map |
| Repair | Receives failing cases and diffs, returns a corrected translation | Python code plus a changelog |
| Reviewer notes | Explains each non-trivial difference or risk in plain language | Short text per flagged item |

Rules for Gemini calls:
- Use structured output (JSON schema) for tests and line maps so they can be validated.
- Validate every generated test input against the procedure's parameter types before running.
- Never use Gemini's own claim of equivalence as evidence. Only executed results count.
- Record model name, prompt version, tokens and latency for each call.

Note for the README: the brief says Gemini used only as a coding assistant during development does not count. Document where Gemini runs inside the product.

## 7. Data and legacy samples

- Use **public** procedures and a public sample schema with a permissive licence. Cite the source and licence in the README.
- Candidate approaches: a public sample database (for example the PostgreSQL sample databases that ship tutorials), or procedures from open-source projects. **Verify the licence of each before using it.**
- If real examples are scarce, write a small set of realistic procedures yourselves and label them as authored for the prototype. Say so clearly. Do not present them as real client code.
- Build a **graded set of 8 to 10 procedures:**

| Tier | Example behaviour | Purpose |
|---|---|---|
| Easy (2 to 3) | Simple lookups, a calculation with one branch | Show the happy path |
| Medium (3 to 4) | Loops over cursors, aggregations, rounding, date arithmetic | Show where baseline starts failing |
| Hard (2 to 3) | NULL-sensitive conditions, writes to multiple tables, exception handling, dynamic SQL | Show honest limits and manual fixes |

- Include at least one procedure with a deliberately subtle behaviour (for example `ROUND` on a numeric with half-way values, or integer division) to demonstrate the verification catching a plausible but wrong translation.

## 8. Baseline comparison

The brief requires a fair baseline with the same module, inputs, test data and evaluation conditions.

**Primary baseline:** single-shot Gemini translation. One prompt with the procedure and schema, returns Python, no test generation, no repair loop, no execution feedback.

**Secondary baseline (optional):** a manual workflow estimate. Time a team member to hand-write tests and translate two procedures, and report it as a small sample, not a general claim.

**Specific limitation of the baseline:** no executable evidence, so silent behavioural drift is not detected.

**Conditions held constant:** same procedures, same seed database, same test inputs (the generated suite is run against the baseline output too), same model, same temperature setting, same comparator.

**Targets (task-specific, set before running, adjust only with explanation):**
- Parity rate on the easy and medium tiers at least 20 percentage points above the baseline.
- Zero cases where the pipeline reports "verified" but a held-out test fails (a false-assurance check, see section 9).
- Reviewer time per procedure lower than the manual estimate.

These are starting targets, not promises. Report whatever you get.

## 9. Evaluation plan

### 9.1 Metrics

| Metric | Definition |
|---|---|
| Result parity | Share of test cases where original and migrated outputs, side effects and error class match |
| Procedures converted with no manual fixes | Count and percent where parity is 100% on the full suite and no human edit was needed |
| Branch coverage of the original | Branches exercised by the suite, divided by total branches |
| Mutation score | Mutants killed divided by total non-equivalent mutants, on the migrated code |
| Held-out parity | Parity on a second test set not shown to the repair loop (prevents overfitting to its own tests) |
| Repair attempts | Attempts to reach full parity, per procedure |
| Time per procedure | Wall-clock for the pipeline, and for the baseline |
| Tokens and cost per procedure | From the run log, for pipeline and baseline |
| Reviewer effort | Minutes for a person to review the output with and without the evidence panel (small sample) |

### 9.2 Held-out set (important)

When the repair loop sees failing tests, it can overfit to them. Generate two independent test sets:
- **Set A:** used for characterization and repair.
- **Set B:** generated separately (different seed or prompt variant) and used only for final reporting.

Report parity on both. A gap between them is a finding, not something to hide.

### 9.3 Coverage of PL/pgSQL (practical note)

True line coverage inside a stored procedure is not trivial. Options, in order of effort:
1. Instrument a copy of the procedure with `RAISE NOTICE` markers at each branch and parse the notices.
2. Use a PL/pgSQL profiler extension if available in your Postgres image. Check this early.
3. Report an approximate coverage based on which generated test purposes (branch tags) executed.

Pick option 1 if time allows and label the number as instrumented-copy coverage. If it slips, report approach 3 clearly as approximate.

### 9.4 Mutation testing scope

Run mutation testing on the **migrated Python function**, using the generated suite as the test set. Report the score per procedure and flag survivors. Note that equivalent mutants inflate the denominator and cannot be fully eliminated automatically, so call it a sensitivity indicator, not a proof.

### 9.5 Reproducibility

- One script, for example `make eval`, that spins up the database, runs the pipeline and the baseline on all procedures, and writes a results file (CSV and a summary).
- Fixed seeds where possible. Gemini output is not fully deterministic, so run each procedure at least three times and report the spread.
- Commit raw run logs, including failed and retried runs. Do not report only the best run.

## 10. Reviewer experience

Per procedure, the review screen shows:

1. **Summary and risks** from Gemini (labelled as AI-generated).
2. **Side-by-side code:** original SQL left, Python right, with the line map highlighting corresponding blocks.
3. **Evidence panel:** parity table (pass or fail per test with purpose), coverage, mutation score, held-out result, repair history.
4. **Diff viewer for failures:** input, expected, actual.
5. **Flags:**
   - Unverified: any logic not exercised by a passing test.
   - Security-sensitive: keyword and pattern flags (dynamic SQL, privilege changes, authentication or payment-related names, string concatenation into queries).
6. **Actions:** accept, edit (inline editor, then re-run tests), reject. Decisions and edits are stored with a timestamp.
7. **Export:** accepted code, the test suite, and an evidence report in Markdown or PDF.

Rule: nothing is marked "ready to merge" unless it passes the full suite, and flagged sections require an explicit reviewer acknowledgement.

## 11. Safety, reliability, and error handling

The brief asks for provenance, protected credentials, explicit uncertainty and retry handling.

- **Credentials:** API key via environment variable or secret manager. Never in the repo, logs or UI. Provide `.env.example`.
- **Provenance:** every output shows its origin (original, Gemini-generated, human-edited), model name and prompt version.
- **Sandboxing:** run generated Python in a restricted subprocess with a timeout and no network. Run SQL only against the throwaway database.
- **Invalid input handling:** malformed SQL, unsupported dialect, missing schema, empty procedure. Show a clear message and do not call the model needlessly.
- **API failure handling:** timeouts, rate limits (free-tier limits apply), malformed JSON, safety blocks. Use bounded retries with backoff, then fail visibly with the reason. Record each retry in the log.
- **Uncertainty:** show unverified status explicitly. Distinguish "suggested by Gemini" from "passed executable checks".
- **Data handling:** only public or synthetic data. State this. For a pilot, note data residency considerations (for example, using Vertex AI in an approved region, and not sending confidential code to a public endpoint without approval).

## 12. Deliverables checklist (maps to the brief)

### 12.1 Reviewable repository and README
- [ ] Setup instructions that work from a clean clone (`docker compose up`)
- [ ] The legacy samples, with source and licence for each
- [ ] Where Gemini is used and which model powers each feature
- [ ] Architecture diagram
- [ ] Limitations and known failure cases
- [ ] Access instructions if the repo is restricted (agree in advance)

### 12.2 Reproducible evaluation and results
- [ ] Test inputs (Set A and Set B)
- [ ] Evaluation script
- [ ] Baseline results
- [ ] Prototype results, including every run, failures and retries
- [ ] Required manual fixes, listed
- [ ] Table of failure cases with analysis

### 12.3 Short working demonstration
- [ ] Complete workflow, real Gemini calls
- [ ] Executable checks visible
- [ ] User review (accept, edit, reject)
- [ ] Invalid-input and API-failure handling shown
- [ ] Any prerecorded segments labelled, with a note on how this simplified test differs from a real migration

## 13. Success-criteria mapping

| Brief criterion | How ProcParity addresses it |
|---|---|
| Functional, checked output | End-to-end run on a reproducible sample database, with executed comparisons |
| Evidence of technical improvement | Parity, coverage, mutation score, manual fixes, against a stated baseline; failures reported |
| User and operational value | Reviewer time with and without evidence, cost and time per procedure, a pilot outline |
| Safe and reliable operation | Provenance, protected credentials, unverified and security flags, retry and failure handling |

## 14. Pilot outline (for the "larger codebase" question)

- **Tooling:** run in the customer's cloud project using Vertex AI, with the pipeline as a containerized job (Cloud Run job or batch).
- **Integration:** read procedures from a code repo or a database catalog export, write accepted services and tests as pull requests.
- **Scale:** process procedures in batches, triage by risk score so reviewers see the hardest ones first.
- **Data residency:** keep code and data in the approved region, confirm model data-handling terms.
- **Effort estimate (to be filled in from your measured numbers):** time and cost per procedure from the run log, extrapolated, with the uncertainty stated.
- **Not covered by the prototype:** performance equivalence, concurrency and locking semantics, permissions model, very large procedures, vendor-specific features.

## 15. Build plan

Adjust to your real number of days and people. The order matters more than the dates: get a thin end-to-end path working first, then widen.

| Phase | Goal | Done when |
|---|---|---|
| 0. Setup | Repo, Docker Postgres, schema and seed data, Gemini access, procedure set chosen | `docker compose up` works, one procedure runs |
| 1. Thin slice | One easy procedure: Gemini translates, runner compares on a handful of hand-written inputs | Parity table prints for one procedure |
| 2. Characterization | Gemini generates test inputs, validated, run against the original and recorded | Suite generated and stored for 3 procedures |
| 3. Baseline | Single-shot translation and the same suite | Baseline numbers for all procedures |
| 4. Repair loop | Feed failures back, cap retries, log attempts | Measurable improvement on medium tier |
| 5. Review UI | Side-by-side, evidence panel, accept, edit, reject | A reviewer can complete the flow without the terminal |
| 6. Evidence depth | Coverage, held-out set B, mutation score | Numbers computed for all procedures |
| 7. Hardening | Invalid input, API failures, sandbox, security flags | Failure demos work |
| 8. Evaluation and docs | Full runs (three repeats), results tables, README, limits | Reproducible with one command |
| 9. Demo | Script, rehearsal, backup recording | Under the time limit, rehearsed twice |

### Priority tiers
- **Must:** phases 0 to 3, a basic phase 5, phase 8 (README and results).
- **Should:** phase 4 (repair loop), held-out set, phase 7.
- **Stretch:** mutation score, instrumented coverage, Cloud Run deployment, second dialect.

### Suggested split for a team of three to four
- **A:** Gemini service, prompts, structured outputs, repair loop
- **B:** Database, runner, comparator, snapshots
- **C:** UI, review flow, export
- **D (or shared):** Evaluation script, baseline, metrics, README, demo

## 16. Repository layout

```
procparity/
  README.md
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
    static/                   # browser workspace (HTML, CSS, JS)
  eval/
    run_eval.py               # runs pipeline and baseline
    baseline.py
    testsets/                 # set A and set B
    results/                  # raw logs, CSV, summary
  docs/
    architecture.md
    limitations.md
    demo-script.md
```

## 17. Risks and mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Scope too large (two ideas in one) | Nothing finished | Build the thin slice first, keep mutation and coverage as stretch |
| Gemini free-tier rate limits | Slow runs, failed evaluation | Cache responses, batch work, plan runs early, do not rely on finalist credits |
| Flaky database state | Unreliable parity numbers | Fresh snapshot or rolled-back transaction per test |
| Non-deterministic model output | Results vary between runs | Three or more repeats, report spread, keep prompts versioned |
| Overfitting to its own tests | False assurance | Held-out set B, report both |
| Coverage inside PL/pgSQL is hard | Missing metric | Fall back to approximate coverage and label it |
| Equivalent mutants | Mutation score misleading | Call it a sensitivity indicator, inspect survivors |
| Weak legacy samples | Less convincing story | Include a few authored realistic procedures, labelled as such, plus public ones |
| Demo failure | Bad impression | Backup recording, clearly labelled, plus live invalid-input and API-failure demos |

## 18. Demo script (about 5 minutes, adjust to the limit)

1. **Problem (30s):** a procedure with subtle rounding. Show the baseline translation looking correct.
2. **Run the pipeline (60s):** upload, summary and risks, generated tests, characterization recorded.
3. **Catch (60s):** the baseline fails a rounding case, ProcParity fails the first attempt, the repair loop fixes it, parity passes.
4. **Evidence (45s):** parity table, coverage, mutation score, held-out result.
5. **Review (60s):** side-by-side with line map, a flagged security-sensitive block, reject one change, edit another, rerun tests, accept.
6. **Failure handling (30s):** malformed SQL and a simulated API failure with a clear message.
7. **Numbers (30s):** results table against the baseline, with a limitations slide.

## 19. Decisions to make early

1. Procedure dialect and database: PL/pgSQL on Postgres is the recommendation.
2. Target language: Python is the recommendation.
3. Gemini access path: Gemini API free tier first, Vertex AI optional.
4. Procedure set: which public sources, and how many authored ones.
5. UI stack: decided, a static HTML/CSS/JS workspace served by FastAPI.
6. Number of days and people, which sets how much of the stretch tier is realistic.

## 20. Open questions to confirm with the organisers

- Is a self-authored set of realistic procedures acceptable alongside public ones, if labelled?
- Which Gemini models are expected or allowed in each round?
- Is hosting required, or is local execution acceptable for the demo? (The brief says local is acceptable.)
- What are the final judging rules? The brief says no fixed scoring weights or thresholds are supplied.
