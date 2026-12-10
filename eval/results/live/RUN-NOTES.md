# Live run notes

- **Date:** 2026-12-10
- **Command:** `python eval/run_eval.py --mode gemini` (equivalent to `make eval-live`), 8 routines × 3 repeats
- **Model:** `gemini-3.5-flash-lite` for every stage (242 recorded calls). `gemini-3.5-flash` was the intended main model, but it was overloaded (HTTP 503) or slower than the 60 s timeout on every key at run time, and `gemini-3.1-pro-preview` has no free-tier quota.
- **Keys:** three Gemini API keys with automatic fallback (`GEMINI_API_KEYS`). Calls by key slot: 106 / 99 / 37. Logs record the slot, never the key.
- **Provider errors absorbed by retries and key fallback:** 57 HTTP 503 responses. 37 responses failed schema or code validation and were retried.

## Runs that did not complete (2 of 24)

| Routine | Repeat | Reason |
| --- | ---: | --- |
| monthly_payments | 2 | HTTP 503 on every key through all retries |
| half_cent_fee | 3 | The model returned translations that failed validation on every retry |

Both are kept in `runs.jsonl`. They are not hidden from `summary.md` (22/24 completed).

## Findings to note

- `account_balance` shows no held-out parity: after removing cases already in Set A, Set B was empty for this one-parameter routine.
- Two runs had perfect Set A parity and at least one Set B failure. This is the overfitting signal the held-out set exists to catch.
- `half_cent_fee` (the rounding demo) and `post_payment` (multi-table writes) remain below full parity with Flash-Lite. A rerun with a stronger model is needed before drawing conclusions about the pipeline versus the baseline on these.
