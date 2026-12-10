# Live Gemini evaluation

Completed runs: 22/24.

| Routine | Runs | Baseline parity | Pipeline parity | Held-out parity |
| --- | ---: | ---: | ---: | ---: |
| half_cent_fee | 2 | 70.0% (60.0–80.0%) | 85.0% (80.0–90.0%) | 70.8% (66.7–75.0%) |
| account_balance | 3 | 100.0% (100.0–100.0%) | 100.0% (100.0–100.0%) | — |
| split_units | 3 | 89.6% (80.0–100.0%) | 93.3% (80.0–100.0%) | 77.8% (33.3–100.0%) |
| monthly_payments | 2 | 100.0% (100.0–100.0%) | 100.0% (100.0–100.0%) | 100.0% (100.0–100.0%) |
| payment_bands | 3 | 91.7% (90.0–92.9%) | 100.0% (100.0–100.0%) | 100.0% (100.0–100.0%) |
| eligible_accounts | 3 | 100.0% (100.0–100.0%) | 100.0% (100.0–100.0%) | 100.0% (100.0–100.0%) |
| post_payment | 3 | 57.3% (20.0–76.9%) | 92.3% (76.9–100.0%) | 86.7% (60.0–100.0%) |
| audit_count | 3 | 100.0% (100.0–100.0%) | 100.0% (100.0–100.0%) | 100.0% (100.0–100.0%) |

Full parity without manual fixes: 15/22.
Perfect Set A with at least one Set B failure: 2.
Recorded failing comparisons: 34.
Mean easy/medium parity difference: +4.1 percentage points.

Reviewer effort requires a timed human review. Automated runs leave that field blank.
See `runs.jsonl` for attempts and `failures.json` for differences.
