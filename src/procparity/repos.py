"""Import a public GitHub repository, find its legacy routines, and hand back the migrated files as a patch.

Only github.com URLs are accepted and only codeload.github.com is contacted. The archive is read in
memory; nothing from it is extracted to disk or executed outside the existing fixture sandbox.
"""
import io
import json
import re
import tarfile
import urllib.error
import urllib.request
from dataclasses import dataclass

import pglast
from pglast import ast

from .database import FixtureError, static_risks, statements, validate_sources
from .export import identifier, replay_files
from .samples import FIXTURES, fixture as sample_fixture

URL = re.compile(r"^(?:https?://)?(?:www\.)?github\.com/([A-Za-z0-9-]{1,39})/([A-Za-z0-9._-]{1,100}?)(?:\.git)?(?:/tree/([A-Za-z0-9._/-]{1,200}))?/?$")
SQL_FILES = (".sql", ".psql", ".pgsql")
MAX_ARCHIVE = 30 * 1024 * 1024
MAX_FILE = 1024 * 1024
MAX_FILES = 400
MAX_ROUTINES = 200
FOLDER = "procparity"
SCHEMA_TYPES = (ast.CreateStmt, ast.IndexStmt, ast.AlterTableStmt, ast.CreateSeqStmt, ast.CreateEnumStmt)
ROUTINE_NAME = re.compile(r"create\s+(?:or\s+replace\s+)?(?:function|procedure)\s+([\w.\"\[\]@]+)", re.I)
TSQL = re.compile(r"@\w+|\bnvarchar\b|^\s*go\s*$|\bbegin\s+tran|\bset\s+nocount\b", re.I | re.M)
ORACLE = re.compile(r"\bpackage\b|\bvarchar2\b|\bnumber\s*\(|\bdbms_\w+|\)\s*(?:return\s+\w+\s+)?(?:is|as)\s*\n", re.I)
CURSOR = re.compile(r"\bcursor\b|\bopen\s+\w+\s+for\b|\bfetch\b", re.I)
TEMP = re.compile(r"\bcreate\s+(?:local\s+|global\s+)?temp(?:orary)?\s+table\b", re.I)


class RepoError(ValueError):
    """A problem with the repository the person asked for, worded for them."""


@dataclass
class Repo:
    owner: str
    name: str
    ref: str | None

    @property
    def url(self):
        return f"https://github.com/{self.owner}/{self.name}"


def parse(url):
    match = URL.match((url or "").strip())
    if not match:
        raise RepoError("Enter a public GitHub repository link, like https://github.com/owner/repo.")
    owner, name, ref = match.groups()
    return Repo(owner, name, ref)


def download(repo, opener=urllib.request.urlopen):
    """The repository archive as bytes, from codeload.github.com only."""
    address = f"https://codeload.github.com/{repo.owner}/{repo.name}/tar.gz/{repo.ref or 'HEAD'}"
    request = urllib.request.Request(address, headers={"User-Agent": "procparity-repo-import"})
    try:
        with opener(request, timeout=20) as response:
            data = response.read(MAX_ARCHIVE + 1)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise RepoError("GitHub has no public repository or branch at that link. Check the spelling, and that the repository is public.") from None
        raise RepoError(f"GitHub refused the download (HTTP {exc.code}). Try again in a minute.") from None
    except (urllib.error.URLError, TimeoutError):
        raise RepoError("Could not reach GitHub. Check the server's internet access and try again.") from None
    if len(data) > MAX_ARCHIVE:
        raise RepoError("This repository is larger than 30 MB. Import a smaller repository or a branch with only the SQL.")
    return data


def sql_files(archive):
    """(commit sha, {path: text}) for the SQL files in a codeload tarball, read in memory."""
    files, sha = {}, ""
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        for member in tar:
            top, _, path = member.name.partition("/")
            if not sha and "-" in top:
                sha = top.rsplit("-", 1)[-1]
            if not member.isfile() or not path.lower().endswith(SQL_FILES) or member.size > MAX_FILE:
                continue
            if len(files) >= MAX_FILES:
                raise RepoError(f"This repository has more than {MAX_FILES} SQL files. Import a smaller repository.")
            handle = tar.extractfile(member)
            if handle:
                files[path] = handle.read().decode("utf-8", "replace")
        comment = (tar.pax_headers or {}).get("comment", "")  # git archive records the commit id here
    if re.fullmatch(r"[0-9a-f]{40}", comment or ""):
        sha = comment
    return (sha if re.fullmatch(r"[0-9a-f]{7,40}", sha or "") else ""), files


def _line(text, offset):
    return text.count("\n", 0, offset) + 1


def _table_of(node):
    relation = getattr(node, "relation", None)
    return relation.relname.lower() if relation is not None and getattr(relation, "relname", None) else None


def scan(files):
    """Tables, seed rows and routines across the repository, each routine with a readiness verdict."""
    tables, extras, seeds, routines, skipped = {}, {}, {}, [], []
    for path, text in sorted(files.items()):
        try:
            pieces = list(pglast.split(text, with_parser=True, only_slices=True))
        except Exception:  # pglast raises its own parse errors; any failure means "not PostgreSQL we can read"
            dialect, phase = ("T-SQL", "Phase 1") if TSQL.search(text) else ("Oracle PL/SQL", "Phase 1") if ORACLE.search(text) else (None, None)
            names = [(m.group(1).strip('"[]'), m.start()) for m in ROUTINE_NAME.finditer(text)]
            for name, offset in names:
                routines.append(_routine(path, _line(text, offset), name.split(".")[-1].lower(), text[offset:offset + 4000], "blocked",
                                         f"{dialect} is not supported yet." if dialect else "This file is not PostgreSQL that ProcParity can read.", phase))
            if not names:
                skipped.append({"path": path, "reason": f"{dialect} file" if dialect else "Not PostgreSQL that ProcParity can read"})
            continue
        for piece in pieces:
            chunk = text[piece.start:piece.stop].strip()
            try:
                parsed = statements(chunk)
            except FixtureError:
                continue
            if not parsed:
                continue
            node = parsed[0]
            if isinstance(node, ast.CreateStmt):
                name = _table_of(node)
                if name:
                    tables[name] = {"sql": chunk + ";", "path": path, "refs": sorted({ref.lower() for ref in re.findall(r"references\s+(?:public\.)?\"?(\w+)", chunk, re.I)} - {name})}
            elif isinstance(node, (ast.IndexStmt, ast.AlterTableStmt)):
                name = _table_of(node)
                if name:
                    extras.setdefault(name, []).append(chunk + ";")
            elif isinstance(node, (ast.CreateSeqStmt, ast.CreateEnumStmt)):
                extras.setdefault("", []).append(chunk + ";")
            elif isinstance(node, ast.InsertStmt):
                name = _table_of(node)
                if name:
                    seeds.setdefault(name, []).append(chunk + ";")
            elif isinstance(node, ast.CreateFunctionStmt):
                names = [part.sval for part in node.funcname]
                routines.append(_routine(path, _line(text, piece.start), names[-1].lower(), chunk + ";"))
        if len(routines) > MAX_ROUTINES:
            raise RepoError(f"This repository has more than {MAX_ROUTINES} routines. Import a smaller repository.")
    model = {"tables": tables, "extras": extras, "seeds": seeds}
    for routine in routines:
        if routine["readiness"] != "blocked":
            _judge(routine, model)
    return {"routines": routines, "skipped": skipped, "tables": sorted(tables), "files": len(files),
            "model": model}


def _routine(path, line, name, source, readiness="ready", reason="", phase=None):
    return {"path": path, "line": line, "name": name, "key": f"{path}#{name}", "source": source,
            "lines": source.count("\n") + 1, "tables": [], "readiness": readiness, "reason": reason, "phase": phase,
            "sample": None}


def touched(source, tables):
    body = source.lower()
    return sorted(name for name in tables if re.search(rf"\b{re.escape(name)}\b", body))


def _with_references(names, tables):
    found, queue = [], list(names)
    while queue:
        name = queue.pop(0)
        if name in found or name not in tables:
            continue
        found.append(name)
        queue.extend(tables[name]["refs"])
    return found


def fixture_for(routine, model):
    """The same fixture an upload sends: the routine, the tables it touches (and what they reference), their rows."""
    tables = model["tables"]
    used = _with_references(touched(routine["source"], tables), tables)
    order = [name for name in tables if name in used]  # keep the repository's own order so references resolve
    schema = model["extras"].get("", []) + [tables[name]["sql"] for name in order] + [sql for name in order for sql in model["extras"].get(name, [])]
    seed = [sql for name in order for sql in model["seeds"].get(name, [])]
    return {"name": routine["name"].replace("_", " ").capitalize(), "source": routine["source"],
            "schema": "\n".join(schema), "seed": "\n".join(seed), "ordered": False}


def _judge(routine, model):
    source = routine["source"]
    routine["tables"] = touched(source, model["tables"])
    if CURSOR.search(source):
        routine.update(readiness="blocked", reason="Uses a cursor. Cursors arrive in Phase 2.", phase="Phase 2")
        return
    if TEMP.search(source):
        routine.update(readiness="blocked", reason="Creates a temporary table. Temp tables arrive in Phase 2.", phase="Phase 2")
        return
    mentioned = {word.lower() for word in re.findall(r"\b(?:from|join|into|update)\s+(?:only\s+)?(?:public\.)?\"?(\w+)", source, re.I)}
    missing = sorted(mentioned - set(model["tables"]) - {"new", "old"} - {routine["name"]})
    if missing and not routine["tables"]:
        routine.update(readiness="blocked", reason=f"The repository has no CREATE TABLE for {', '.join(missing)}. Add it to a .sql file.", phase=None)
        return
    item = fixture_for(routine, model)
    try:
        validate_sources(item["schema"], item["seed"], item["source"])
    except FixtureError as exc:
        routine.update(readiness="blocked", reason=str(exc), phase=None)
        return
    sample = FIXTURES.get(routine["name"]) and sample_fixture(routine["name"])
    bare = lambda text: text.strip().rstrip(";").strip()
    if sample and bare(sample["source"]) == bare(source):
        routine["sample"] = routine["name"]  # identical to a built-in sample, so its prepared translation can run
    risks = static_risks(source)
    if risks:
        routine.update(readiness="review", reason=" ".join(risk["text"] for risk in risks))


def public(scan_result):
    """The scan without the parsed model, for the browser."""
    return {key: value for key, value in scan_result.items() if key != "model"} | {
        "routines": [{k: v for k, v in routine.items() if k != "source"} for routine in scan_result["routines"]]}


# ---------- what goes back into the repository ----------

def routine_folder(routine):
    return f"{FOLDER}/{identifier(routine['name'])}"


def changes(accepted):
    """{path: text} of new files for each accepted routine: modules, replay tests, cases and the SQL they replay."""
    files = {}
    for routine, result in accepted:
        folder = routine_folder(routine)
        for name, content in replay_files(result).items():
            files[f"{folder}/{name}"] = content
        files[f"{folder}/schema.sql"] = result["fixture"]["schema"]
        files[f"{folder}/seed.sql"] = result["fixture"]["seed"]
        files[f"{folder}/procedure.sql"] = result["fixture"]["source"]
    if files:
        files[f"{FOLDER}/README.md"] = readme(accepted)
    return dict(sorted(files.items()))


def readme(accepted):
    lines = ["# Migrated by ProcParity", "",
             "Each folder holds one PostgreSQL routine migrated to Python, with a pytest file that replays",
             "every comparison ProcParity recorded against the original SQL.", "",
             "Run them against a disposable PostgreSQL database:", "",
             "```", "PROCPARITY_TEST_DATABASE_URL=postgresql://user:pass@localhost/scratch pytest procparity", "```", "",
             "| Routine | Original | Python module |", "| --- | --- | --- |"]
    for routine, _ in accepted:
        name = identifier(routine["name"])
        lines.append(f"| {name} | `{routine['path']}` | `{routine_folder(routine)}/{name}_migrated.py` |")
    return "\n".join(lines) + "\n"


def patch(files):
    """A git-style diff that adds every file; `git apply` accepts it in any clone."""
    out = []
    for path, content in files.items():
        lines = content.splitlines()
        out += [f"diff --git a/{path} b/{path}", "new file mode 100644", "--- /dev/null", f"+++ b/{path}",
                f"@@ -0,0 +1,{len(lines)} @@" if lines else "@@ -0,0 +0,0 @@"]
        out += [f"+{line}" for line in lines]
        if content and not content.endswith("\n"):
            out.append("\\ No newline at end of file")
    return "\n".join(out) + "\n"


def branch_name(repo):
    return f"procparity/migrate-{(repo.get('sha') or repo['ref'])[:7]}"


def commands(repo):
    branch = branch_name(repo)
    return [
        ["Clone the repository (skip if you have it)", f"git clone {repo['url']}.git && cd {repo['name']}"],
        ["Start a branch", f"git checkout -b {branch}"],
        ["Add the migrated files", "git apply procparity.patch"],
        ["Commit them", f'git add {FOLDER} && git commit -m "Migrate PostgreSQL routines to Python, verified by ProcParity"'],
        ["Push the branch", f"git push -u origin {branch}"],
        ["Open the pull request", 'gh pr create --title "Migrate PostgreSQL routines to Python (ProcParity)" --body-file procparity-pr.md'],
    ]


def pr_body(repo, rows):
    included = [row for row in rows if row["status"] == "accepted"]
    left = [row for row in rows if row["status"] != "accepted"]
    lines = ["## Migrate PostgreSQL routines to Python", "",
             f"ProcParity ran each routine and its Python translation on the same inputs and starting data, on fresh databases, "
             f"for `{repo['owner']}/{repo['name']}` at `{(repo.get('sha') or 'HEAD')[:7]}`. "
             f"{len(included)} routine{' matched' if len(included) == 1 else 's matched'} the SQL on every test and "
             f"{'was' if len(included) == 1 else 'were'} accepted by a reviewer.", "",
             "| Routine | Original | Run | Tests same | Kept back until the end | Accepted by | Note |", "| --- | --- | --- | --- | --- | --- | --- |"]
    for row in included:
        decision = row.get("decision") or {}
        lines.append(f"| `{row['name']}` | `{row['path']}` | `{row['run_ref']}` | {row['same']}/{row['tests']} | "
                     f"{row['unseen_same']}/{row['unseen']} | {decision.get('actor', '—')} | {(decision.get('note') or '—').replace('|', '/')} |")
    if left:
        lines += ["", "### Not in this pull request", ""]
        for row in left:
            lines.append(f"- `{row['name']}` ({row['path']}): {row['why']}")
    lines += ["", "### How to check it", "",
              "Each routine has a folder under `procparity/` with the Python module, the original SQL, and a pytest file",
              "that replays every recorded comparison against a real PostgreSQL database:", "",
              "```", "PROCPARITY_TEST_DATABASE_URL=postgresql://user:pass@localhost/scratch pytest procparity", "```", "",
              "Run IDs refer to the evidence in ProcParity, where each run's tests, differences and decision history are recorded."]
    return "\n".join(lines) + "\n"


def to_json(value):
    return json.dumps(value, ensure_ascii=False)
