# Architecture

```mermaid
flowchart LR
    UI[Browser workspace] --> API[FastAPI]
    API --> Audit[(SQLite run and review history)]
    API --> Pipeline[Migration pipeline]
    Pipeline --> Gemini[Gemini API or Vertex AI]
    Pipeline --> Fixture[(Dedicated PostgreSQL fixtures)]
    Pipeline --> Worker[Restricted Python worker]
    Worker --> Broker[Parameterized SQL broker]
    Broker --> Fixture
    Pipeline --> Audit
    API --> Export[Markdown or PDF ZIP export]
```

## A run

FastAPI validates the request and queues it for a background worker. The pipeline loads the schema, data and routine into a template database using a temporary PostgreSQL login. It validates test input types against the PostgreSQL signature. For each observation it clones the template, records the original routine's result, changed row multiset and SQLSTATE, and removes the clone. The same process runs the Python translation against a separate clone.

Gemini reads the routine and fixture. It summarizes the contract, proposes Set A inputs, translates, and repairs using Set A failures only. The baseline gets the same translation instructions and fixture with no characterization observations or repair. Set B is generated independently, deduplicated against A, and executed after repair. The translation, baseline, attempt evidence, model usage and decisions are persisted in SQLite.

Python translates to the `migrate(db, args)` interface. The worker receives credentials-free typed values over stdin and returns results over stdout. Its exposed database capability uses one parameterized SELECT, INSERT, UPDATE, or DELETE per request. It receives a fresh working directory, an empty application environment, a Python syntax allowlist, bounded broker I/O and execution time, and Linux filesystem and network syscall restrictions. A candidate error rolls back its writes before observation. SQL statements inside the PostgreSQL legacy routine run under the temporary fixture owner, with no access to the administrative login.

## Review

Each acceptance references a revision and records time, acknowledgments and a note. A successful edit creates a new revision and reruns both suites. Rejection and new edits revoke export eligibility until the current revision is accepted. The export ZIP carries the candidate, legacy SQL, seed, schema, cases, evidence, and review metadata.

## Change control

Live runs carry a change ticket and migration owner. Review decisions record the reviewer, revision, note and acknowledgments. The gate compares the reviewer to the owner and current editor, requires both parity suites to pass before approval, and ties export eligibility to the current revision. The release manifest records the approval and SHA-256 hashes of the exported files. Hashes support file integrity checks.

The local workspace uses names entered by the operator. A shared deployment needs authenticated identity and authorization from the organization’s identity provider, and a trusted store or signature for tamper-evident approvals. Change tickets are entered as references. This prototype leaves synchronization with a ticketing system to the deployment integration.
