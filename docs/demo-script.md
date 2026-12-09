# Five-minute ProcParity demo

1. **0:00–0:40 · Show the migration problem.** Select Half-cent fee and start the authored demo or the configured Gemini path. PostgreSQL returns 0.01 for an input of 0.10. A plausible half-even translation returns 0.00.
2. **0:40–1:40 · Inspect the evidence.** Open Test evidence and select Baseline. Expand the half-cent failure. Switch to Set B and show independent inputs. Open Attempts to show the first failure and repair.
3. **1:40–2:40 · Show the review workflow.** Compare SQL and Python in Migration. Reject a revision, open the editor, and rerun after a change. A new revision requires its own review.
4. **2:40–3:30 · Show a write case.** Run Post payment. Expand a passing comparison to show both the account debit and the audit insert. Review the financial flag, accept and export the bundle.
5. **3:30–4:20 · Show failure handling.** With Gemini configured, upload malformed SQL and observe the validation message. To demonstrate provider failure without consuming quota, use a nonexistent model in a separately configured demo instance and show the failed call and run history.
6. **4:20–5:00 · Report the evaluation.** Open the summary and explain the authored and live modes. Show actual live figures if available. Mention that independent test results support only the observed inputs.

For the challenge submission, rehearse with the exact instance and dataset. If using a recorded segment, label it on screen.

## Reviewer timing protocol

Give each reviewer two comparably sized routines during a timed session. Alternate the order across reviewers. For one routine provide SQL and candidate Python, and for the other also provide the evidence panel. Record minutes from the start of review to the decision, decision accuracy, and any manual fixes. Report the sample size and individual timings.

### Show the change-control handoff

In the workspace, give a migration a ticket such as `MIG-247` and enter a migration owner. After the tests pass, demonstrate the owner’s blocked approval. Enter a different reviewer name, record why the evidence is sufficient, and approve the revision. Open `release.json` inside the bundle to show the ticket, reviewer, revision and file hashes. A subsequent edit creates a new revision and requires a fresh approval.
