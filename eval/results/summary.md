# Authored demonstration evaluation

The baseline and repairs are authored fixtures. These results measure the deterministic demo and PostgreSQL runner.

Completed runs: 24/24.

| Routine | Runs | Baseline parity | Pipeline parity | Held-out parity |
| --- | ---: | ---: | ---: | ---: |
| half_cent_fee | 3 | 83.3% (83.3–83.3%) | 100.0% (100.0–100.0%) | 100.0% (100.0–100.0%) |
| account_balance | 3 | 100.0% (100.0–100.0%) | 100.0% (100.0–100.0%) | 100.0% (100.0–100.0%) |
| split_units | 3 | 66.7% (66.7–66.7%) | 100.0% (100.0–100.0%) | 100.0% (100.0–100.0%) |
| monthly_payments | 3 | 66.7% (66.7–66.7%) | 100.0% (100.0–100.0%) | 100.0% (100.0–100.0%) |
| payment_bands | 3 | 66.7% (66.7–66.7%) | 100.0% (100.0–100.0%) | 100.0% (100.0–100.0%) |
| eligible_accounts | 3 | 66.7% (66.7–66.7%) | 100.0% (100.0–100.0%) | 100.0% (100.0–100.0%) |
| post_payment | 3 | 66.7% (66.7–66.7%) | 100.0% (100.0–100.0%) | 100.0% (100.0–100.0%) |
| audit_count | 3 | 83.3% (83.3–83.3%) | 100.0% (100.0–100.0%) | 100.0% (100.0–100.0%) |

Full parity without manual fixes: 24/24.
Perfect Set A with at least one Set B failure: 0.
Recorded failing comparisons: 36.
Mean easy/medium parity difference: +25.0 percentage points.

Reviewer effort requires a timed human review. Automated runs leave that field blank.
See `runs.jsonl` for attempts and `failures.json` for differences.
