# ProcParity final-round materials

ProcParity gives a migration engineer a reviewable record of how a PostgreSQL routine and a Python candidate behave on the same inputs and starting data. The [CodeRED organizer](https://codered26.vercel.app/) describes the Niveus modernization challenge as Gemini-powered and requiring executable verification. The detailed scope used here follows the [project plan](project-plan.md).

## Materials for judges

| Material | Where to find it |
| --- | --- |
| Runnable repository | [Setup and configuration](../README.md#getting-started) |
| Stage demo | `/showcase` on the running stack and the [three-minute script](demo-script.md#codered-stage-version) |
| Authored evaluation | [Summary](../eval/results/summary.md), [CSV](../eval/results/results.csv), [run history](../eval/results/runs.jsonl), [failure details](../eval/results/failures.json) |
| Independent replay | Download an accepted ZIP and follow the [replay instructions](../README.md#replay-a-review-export) |
| Implementation scope | [Architecture](architecture.md), [sample provenance](../LICENSES.md), [limitations](limitations.md) |

## Run of show

1. Start with the half-cent example. The original returns 0.01 and the authored baseline returns 0.00. Open the Impact Map to show that exact difference. The corrected candidate passes both suites.
2. Show the credentialed run from the migration workspace. Open Attempts and identify the model call records, the single-shot baseline and the held-out suite. Compare the recorded result with the baseline even if the baseline performs well.
3. Open Post payment and expand a write observation. Show how a missed audit insert appears next to the account update. Approve using a separate reviewer and open the evidence bundle.

## Mock panel

This rehearsal uses questions and objections from the [hackathon judge-simulator approach](https://www.skills.sh/bernieweb3/hackathon-ai-devkit/hackathon-judge-simulator), with the organizer's track description as the judging reference.

| Judge question | Evidence to put on screen |
| --- | --- |
| How do we know Gemini is doing meaningful work? | A credentialed run's Attempts view and model call records. The authored fallback shows the workflow and runs real checks. |
| Can the model grade its own answer? | PostgreSQL supplies the reference observations. The comparator checks return values, changed rows and SQLSTATE. The repair prompt sees Set A failures; Set B is run afterwards. |
| Is the baseline fair? | Both candidates use the same fixture, arguments and comparator. The live baseline uses one translation without characterization observations or repair. |
| What does passing actually mean? | Replay the bundle and show the observed inputs. Concurrency, production permissions and performance need separate tests. |
| Who can approve the release? | The release decision records reviewer, ticket and revision. The local workspace uses entered names. A shared deployment needs authenticated identity. |

## Checks before uploading

- Run `python3 eval/smoke_demo.py` against the stack on the presentation machine. Keep the authored showcase available if venue connectivity fails.
- Run a credentialed sample first, then run `make eval-live` to generate comparable live results. Keep both successful and failed attempts. If the provider is unavailable during the pitch, label any saved output or prerecorded segment.
- Confirm the presentation limit, artifact list and upload method from the finalist instructions before sending the package. The public event page lists the finale as 28–29 December 2026 and provides the track overview.
