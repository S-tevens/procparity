# Live run notes: gemini-3.5-flash

- **Date:** 2026-12-12
- **Command:** `python eval/run_eval.py --mode gemini --repeats 3 --skip-mutations` with
  `GEMINI_MODEL=gemini-3.5-flash`, `GEMINI_TIMEOUT_SECONDS=120`, 13 routines.
- **Completed:** 10 of 39 runs: repeat 1 of the first ten routines. After that every key returned
  HTTP 429 (free-tier daily quota) through all retries, so `top_payments`, `apply_interest`,
  `transfer_funds` and repeats 2–3 did not run. They are kept in `results.csv` as failed runs.
- **Latency:** 9–25 s per call; 60–240 s per routine for ProcParity, 17–41 s for the one-shot.
- **Cost:** estimated from recorded tokens at $1.50 / $9.00 per million input / output tokens
  (list price reported by third-party trackers in Dec 2026; output includes reasoning tokens).
  Free-tier keys were not billed.

## Findings

- ProcParity reached full parity on 10/10 completed runs; the one-shot on 9/10.
- The one-shot `split_units` failed every test: it used `^` (bitwise XOR) for the sign, which the
  sandbox's syntax allowlist rejects, so each test raised `python-error`. ProcParity's translation is
  validated before it runs and was rewritten without it.
- No run had an empty kept-back set (generated boundary inputs now guarantee one), and none passed
  Set A while failing Set B.
- Flash needed no repairs on these routines, so this run does not exercise the repair loop.
  The earlier Flash-Lite run (`eval/results/live/`) does: it needed repairs and still missed cases.
- One repeat per routine gives no spread; rerun with a paid key or on later days for three repeats.

See `comparison.md` for the per-routine table, `runs.jsonl` for every model call.
