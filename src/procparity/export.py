import io
import json
import zipfile
from hashlib import sha256
from html import escape

from .evidence import parity


def export_ready(result):
    decisions = [row for row in result["review"] if row["revision"] == result["revision"]]
    return bool(decisions and decisions[-1]["action"] == "accept")


def report(result):
    suites = {group: parity([row for row in result["tests"] if row["group"] == group]) for group in "AB"}
    release = result["fixture"].get("release", {})
    lines = [
        "# ProcParity evidence", "", f"Routine: {result['routine']['name']}",
        f"Change ticket: {release.get('ticket', '—')}", f"Migration owner: {release.get('owner', '—')}",
        f"Mode: {result['mode']}", f"Revision: {result['revision']}",
        f"Python provenance: {result['candidate']['origin']}",
        f"Model: {result['candidate']['model'] or '—'}", "",
        "## Executed comparisons", "",
        f"- Set A: {suites['A']['passed']}/{suites['A']['total']}",
        f"- Set B: {suites['B']['passed']}/{suites['B']['total']}",
        f"- Baseline: {parity(result['baseline_tests'])['passed']}/{len(result['baseline_tests'])}",
        f"- Branch coverage: {result['coverage']['method']}. "
        f"Reached {len(result['coverage']['exercised'])} marker(s) of {result['coverage']['total']}.",
    ]
    if result["mutation"]:
        lines.append(f"- Mutations killed: {result['mutation']['killed']}/{result['mutation']['total']}")
    lines += ["", "## Flags", ""]
    lines.extend(f"- {item['text']} ({item['source']})" for item in result["flags"])
    lines += ["", "## Review history", ""]
    lines.extend(f"- {item['time']} · r{item['revision']} · {item['action']} · {item.get('actor', '—')} · {item['note']}"
                 for item in result["review"])
    lines += ["", "## Limits", "",
              "These comparisons apply to executed cases in isolated PostgreSQL fixtures. "
              "Concurrency, permissions, performance, and untested inputs require separate assessment.", ""]
    return "\n".join(lines)


def pdf(markdown):
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    output = io.BytesIO()
    styles = getSampleStyleSheet()
    story = []
    for line in markdown.splitlines():
        if line.startswith("# "):
            story.append(Paragraph(escape(line[2:]), styles["Title"]))
        elif line.startswith("## "):
            story.append(Paragraph(escape(line[3:]), styles["Heading2"]))
        elif line:
            story.append(Paragraph(escape(line), styles["BodyText"]))
        else:
            story.append(Spacer(1, 8))
    SimpleDocTemplate(output).build(story)
    return output.getvalue()


def bundle(result, format):
    output = io.BytesIO()
    evidence = report(result)
    fixture = result["fixture"]
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("migration.py", result["candidate"]["code"])
        archive.writestr("procedure.sql", fixture["source"])
        archive.writestr("schema.sql", fixture["schema"])
        archive.writestr("seed.sql", fixture["seed"])
        archive.writestr("tests.json", json.dumps(result["tests"], indent=2, ensure_ascii=False))
        archive.writestr("metadata.json", json.dumps({
            key: result[key] for key in ("routine", "coverage", "mutation", "model_calls", "review")
        }, indent=2, ensure_ascii=False))
        archive.writestr("evidence.pdf" if format == "pdf" else "evidence.md",
                         pdf(evidence) if format == "pdf" else evidence)
        decision = result["review"][-1]
        archive.writestr("release.json", json.dumps({
            "revision": result["revision"],
            "change": fixture.get("release"),
            "approval": decision,
            "sha256": {name: sha256(archive.read(name)).hexdigest() for name in archive.namelist()},
        }, indent=2))
    return output.getvalue()
