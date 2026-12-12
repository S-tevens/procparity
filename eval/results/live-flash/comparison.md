# One-shot vs ProcParity (gemini-3.5-flash)

10 of 39 runs completed; figures are means over completed repeats. One-shot is the model's first translation, written with no tests and never repaired. ProcParity is the same model with characterization tests and up to three repairs. Both are scored on the same tests, including the kept-back set and generated boundaries.

| Routine | Tier | Runs | One-shot parity | ProcParity parity | Kept-back parity | Full parity runs | Repairs | One-shot time | ProcParity time | One-shot cost | ProcParity cost |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| half_cent_fee | easy | 1 | 100% | 100% | 100% | 1/1 | 0.0 | 17 s | 83 s | $0.0269 | $0.0651 |
| account_balance | easy | 1 | 100% | 100% | 100% | 1/1 | 0.0 | 31 s | 129 s | $0.0183 | $0.0567 |
| split_units | easy | 1 | 0% | 100% | 100% | 1/1 | 0.0 | 29 s | 77 s | $0.0210 | $0.0633 |
| monthly_payments | medium | 1 | 100% | 100% | 100% | 1/1 | 0.0 | 41 s | 86 s | $0.0317 | $0.0884 |
| payment_bands | medium | 1 | 100% | 100% | 100% | 1/1 | 0.0 | 21 s | 61 s | $0.0256 | $0.0743 |
| eligible_accounts | medium | 1 | 100% | 100% | 100% | 1/1 | 0.0 | 25 s | 76 s | $0.0165 | $0.0560 |
| post_payment | hard | 1 | 100% | 100% | 100% | 1/1 | 0.0 | 23 s | 110 s | $0.0334 | $0.1158 |
| audit_count | hard | 1 | 100% | 100% | 100% | 1/1 | 0.0 | 21 s | 70 s | $0.0210 | $0.0597 |
| average_discount | medium | 1 | 100% | 100% | 100% | 1/1 | 0.0 | 20 s | 74 s | $0.0238 | $0.0739 |
| days_overdue | medium | 1 | 100% | 100% | 100% | 1/1 | 0.0 | 35 s | 242 s | $0.0376 | $0.0988 |

- **Full parity:** ProcParity 10/10 runs, one-shot 9/10.
- **Mean parity:** one-shot 90%, ProcParity 100%.
- **Perfect on the tests used while writing, but a kept-back test failed:** 0 run(s). These are the cases a review of Set A alone would have passed.
- **Runs with an empty kept-back set:** 0.
- **Estimated cost for all completed runs:** one-shot $0.2558, ProcParity $0.7520 (list price reported by third-party trackers, Dec 2026: $1.5 / $9.0 per million input / output tokens).

Runs that did not complete:

- top_payments #1: Gemini returned HTTP 429.
- apply_interest #1: Gemini returned HTTP 429.
- transfer_funds #1: Gemini returned HTTP 429.
- half_cent_fee #2: Gemini returned HTTP 429.
- account_balance #2: Gemini returned HTTP 429.
- split_units #2: Gemini returned HTTP 429.
- monthly_payments #2: Gemini returned HTTP 429.
- payment_bands #2: Gemini returned HTTP 429.
- eligible_accounts #2: Gemini returned HTTP 429.
- post_payment #2: Gemini returned HTTP 429.
- audit_count #2: Gemini returned HTTP 429.
- average_discount #2: Gemini returned HTTP 429.
- days_overdue #2: Gemini returned HTTP 429.
- top_payments #2: Gemini returned HTTP 429.
- apply_interest #2: Gemini returned HTTP 429.
- transfer_funds #2: Gemini returned HTTP 429.
- half_cent_fee #3: Gemini returned HTTP 429.
- account_balance #3: Gemini returned HTTP 429.
- split_units #3: Gemini returned HTTP 429.
- monthly_payments #3: Gemini returned HTTP 429.
- payment_bands #3: Gemini returned HTTP 429.
- eligible_accounts #3: Gemini returned HTTP 429.
- post_payment #3: Gemini returned HTTP 429.
- audit_count #3: Gemini returned HTTP 429.
- average_discount #3: Gemini returned HTTP 429.
- days_overdue #3: Gemini returned HTTP 429.
- top_payments #3: Gemini returned HTTP 429.
- apply_interest #3: Gemini returned HTTP 429.
- transfer_funds #3: Gemini returned HTTP 429.
