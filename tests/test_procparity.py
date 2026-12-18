import io
import json
from hashlib import sha256
import os
import time
import zipfile
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from procparity.api import create_app
from procparity.contracts import CaseList, Interpretation, ReviewNotes, Translation
from procparity.database import FixtureError, broker_query
from procparity.execution import validate
from procparity.pipeline import run_pipeline
from procparity.samples import fixture
from procparity.storage import Store
from procparity.values import canonical, compare

requires_database = pytest.mark.skipif(
    not os.getenv("DATABASE_URL"), reason="Integration checks need a dedicated PostgreSQL instance"
)


def test_comparator_preserves_decimal_precision_and_multisets():
    assert canonical(Decimal("1234567890123456789012345678.11")) != canonical(
        Decimal("1234567890123456789012345678.12")
    )
    empty = {"shape": "rows", "result": None, "changes": {}, "error": "22023"}
    assert compare(empty, empty, ordered=False) == {}
    left = {"shape": "rows", "result": [[1], [1], [2]], "changes": {}, "error": None}
    right = {**left, "result": [[2], [1], [1]]}
    assert compare(left, right, ordered=False) == {}
    assert "result" in compare(left, right, ordered=True)
    assert "result" in compare(left, {**right, "result": [[2], [1]]}, ordered=False)


def test_restricted_candidate_and_broker_contracts():
    assert validate("def migrate(db, args):\n    return db.execute('SELECT %s', args)")
    with pytest.raises(ValueError, match="Import"):
        validate("def migrate(db, args):\n    import json")
    broker_query("SELECT coalesce(sum(amount), 0) FROM payments WHERE account_id = %s")
    with pytest.raises(FixtureError):
        broker_query("SELECT 1; SELECT 2")


def await_run(client, run_id):
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        row = client.get(f"/api/runs/{run_id}").json()
        if row["state"] not in ("queued", "running", "editing"):
            return row
        time.sleep(.05)
    pytest.fail("Run did not finish")


@requires_database
def test_review_edit_evidence_and_exports(tmp_path):
    with TestClient(create_app(Store(tmp_path / "runs.sqlite"))) as client:
        response = client.post("/api/runs", json={"sample_id": "post_payment", "mutations": False})
        assert response.status_code == 202, response.text
        run = response.json()["id"]
        base = f"/api/runs/{run}"
        record = await_run(client, run)
        assert record["state"] == "complete", record
        result = record["result"]
        assert all(item["passed"] for item in result["tests"])
        assert result["tests"][0]["actual"]["changes"].keys() == {"accounts", "audit_log"}
        assert result["attempts"][0]["parity"]["passed"] < result["attempts"][-1]["parity"]["passed"]
        kept_back = client.get(f"{base}/tests?group=B").json()
        assert [row["origin"] for row in kept_back][:2] == ["authored", "authored"]
        assert any(row["origin"] == "generated" for row in kept_back)
        assert client.get(f"{base}/export").status_code == 409
        assert client.post(f"{base}/review", json={"revision": 1, "action": "accept"}).status_code == 409
        flags = [item["id"] for item in result["flags"] if item["required"]]
        accepted = {"revision": 1, "action": "accept", "acknowledgments": flags}
        self_review = {**accepted, "actor": " DEMO Migration Engineer "}
        assert client.post(f"{base}/review", json=self_review).status_code == 409
        assert client.post(f"{base}/review", json=accepted).status_code == 200
        for format in ("md", "pdf"):
            export = client.get(f"{base}/export?format={format}")
            assert export.status_code == 200, export.text
            with zipfile.ZipFile(io.BytesIO(export.content)) as archive:
                assert {"migration.py", "procedure.sql", "schema.sql", "seed.sql", "tests.json", "cases.json",
                        "parity_values.py", "post_payment_migrated.py", "post_payment_sqlalchemy.py",
                        "test_post_payment_parity.py"} <= set(archive.namelist())
                compile(archive.read("post_payment_migrated.py"), "module", "exec")
                compile(archive.read("post_payment_sqlalchemy.py"), "module", "exec")
                compile(archive.read("test_post_payment_parity.py"), "replay", "exec")
                manifest = json.loads(archive.read("release.json"))
                assert manifest["revision"] == 1
                assert manifest["approval"]["actor"] == "Demo reviewer"
                for filename, digest in manifest["sha256"].items():
                    assert sha256(archive.read(filename)).hexdigest() == digest
                report = archive.read(f"evidence.{format}")
                assert report.startswith(b"%PDF-" if format == "pdf" else b"# ProcParity")
        edit = {"revision": 1, "action": "edit", "note": "Check edited candidate",
                "code": "def migrate(db, args):\n    return []"}
        assert client.post(f"{base}/review", json=edit).status_code == 200
        edited = await_run(client, run)["result"]
        assert edited["revision"] == 2
        assert edited["review"][-1]["action"] == "edit"
        assert edited["review"][-1]["note"] == edit["note"]
        assert any(not row["passed"] for row in edited["tests"])
        assert client.get(f"{base}/export").status_code == 409
        assert client.post(f"{base}/review", json=accepted).status_code == 409
        assert client.post(f"{base}/review", json={"action": "reject", "revision": 2}).status_code == 200
        summary = client.get("/api/insights").json()
        row = next(item for item in summary["runs"] if item["id"] == run)
        assert row["status"] == "rejected" and row["revision"] == 2 and row["differences"] > 0
        actions = [entry["action"] for entry in summary["audit"] if entry["run"] == run]
        assert {"started", "checked", "accepted", "edited", "rejected"} <= set(actions)
        assert summary["routines"][0]["readiness"] == "blocked" and summary["risk"]["score"] == 100


@requires_database
def test_gemini_pipeline_keeps_held_out_cases_out_of_repair():
    sample = fixture("half_cent_fee")
    calls = []

    class Provider:
        main = "local-contract-test"

        def __init__(self, log):
            self.log = log

        def close(self):
            pass

        def ask(self, stage, instructions, payload, contract, **kwargs):
            calls.append((stage, payload))
            if contract is Interpretation:
                result = Interpretation(summary="Round a fee.", parameters=[], reads=[], writes=[], risks=[])
            elif contract is CaseList:
                args = ['["0.10"]', '["0"]'] if stage.endswith("A") else ['["0.30"]', '["0.10"]']
                result = CaseList(cases=[{"args_json": value, "purpose": "Rounding", "branch": "calculate"} for value in args])
            elif contract is Translation:
                mode = "ROUND_HALF_UP" if stage == "repair" else "ROUND_HALF_EVEN"
                result = Translation(code=f'def migrate(db, args):\n    return (args[0] * Decimal("0.05")).quantize(Decimal("0.01"), rounding={mode})',
                                     line_map=[{"sql_start": 1, "sql_end": 4, "python_start": 1, "python_end": 2,
                                                "explanation": "Fixture candidate"}], changes=[])
            else:
                result = ReviewNotes(notes=["Review numeric ties."])
            if kwargs.get("check"):
                kwargs["check"](result)
            return result

    result = run_pipeline(sample, "gemini", mutations=False, model_factory=Provider)
    assert [stage for stage, _ in calls] == ["summary", "test-generation-A", "baseline", "translation",
                                            "repair", "test-generation-B", "review-notes"]
    assert calls[4][1]["failures"][0]["args"] == ["0.10"]
    assert "characterization" not in calls[2][1]
    assert all(item["passed"] for item in result["tests"] if item["origin"] != "generated")
    # The fake translation ignores NULL and negative amounts; only the generated boundaries notice.
    missed = [row["args"] for row in result["tests"] if not row["passed"]]
    assert [None] in missed and ["-0.01"] in missed
    assert [row["args"] for row in result["tests"] if row["origin"] == "model" and row["group"] == "B"] == [["0.30"]]
    assert any(row["origin"] == "generated" for row in result["tests"])


def test_live_release_gate_checks_owner_note_and_bundle(tmp_path):
    from procparity.export import bundle, export_ready
    from procparity.storage import Conflict

    store = Store(tmp_path / "release.sqlite")
    store.initialize()
    run = store.create("Invoice fee", "gemini")
    store.finish(run, {
        "fixture": {"release": {"owner": "Priya", "ticket": "MIG-247"},
                    "source": "", "schema": "", "seed": ""},
        "mode": "gemini", "revision": 1, "review": [], "flags": [],
        "tests": [{"group": group, "passed": True} for group in "AB"], "baseline_tests": [],
        "routine": {"name": "fee"}, "candidate": {"origin": "Gemini", "model": "test", "code": ""},
        "coverage": {"method": "none", "exercised": [], "total": 0},
        "mutation": None, "model_calls": [],
    })
    with pytest.raises(Conflict, match="cannot review"):
        store.review(run, 1, "accept", [], "Checked", "PRIYA")
    with pytest.raises(Conflict, match="decision note"):
        store.review(run, 1, "accept", [], "", "Maya")
    approved = store.review(run, 1, "accept", [], "Checked both suites", "Maya")
    assert export_ready(approved)
    with zipfile.ZipFile(io.BytesIO(bundle(approved, "md"))) as archive:
        manifest = json.loads(archive.read("release.json"))
        assert manifest["approval"]["actor"] == "Maya"
        assert manifest["change"]["ticket"] == "MIG-247"
        assert all(sha256(archive.read(name)).hexdigest() == digest
                   for name, digest in manifest["sha256"].items())


def test_gemini_falls_back_to_next_key_on_quota_and_overload(monkeypatch):
    from types import SimpleNamespace

    from pydantic import BaseModel

    from procparity import models

    monkeypatch.setenv("GEMINI_API_KEY", "key-one")
    monkeypatch.setenv("GEMINI_API_KEYS", "key-two, key-one ,key-three")
    monkeypatch.setenv("GEMINI_MODEL", "test-model")
    monkeypatch.setattr(models.time, "sleep", lambda seconds: None)
    assert models.api_keys() == ["key-one", "key-two", "key-three"]

    class Answer(BaseModel):
        value: int

    class HttpError(Exception):
        def __init__(self, code):
            self.code = code

    calls = []

    def client(name, outcome):
        def generate_content(**kwargs):
            calls.append(name)
            if isinstance(outcome, int):
                raise HttpError(outcome)
            return SimpleNamespace(text=outcome, model_version=None, usage_metadata=None)
        return SimpleNamespace(models=SimpleNamespace(generate_content=generate_content), close=lambda: None)

    log = []
    gemini = models.Gemini.__new__(models.Gemini)
    gemini.types = SimpleNamespace(GenerateContentConfig=lambda **kwargs: kwargs)
    gemini.log, gemini.main, gemini.fast, gemini.slot = log.append, "test-model", "test-model", 0
    gemini.clients = [client("one", 429), client("two", 503), client("three", '{"value": 7}')]

    assert gemini.ask("stage", "", {}, Answer).value == 7
    assert calls == ["one", "two", "three"]
    assert [entry["key_slot"] for entry in log] == [1, 2, 3]
    assert all("key-" not in json.dumps(entry) for entry in log)

    # The working key stays selected for the next call.
    assert gemini.ask("stage", "", {}, Answer).value == 7
    assert calls[-1] == "three"

    # Every key failing ends in a bounded ModelFailure.
    gemini.clients = [client("one", 429), client("two", 503), client("three", 504)]
    gemini.slot = 0
    with pytest.raises(models.ModelFailure, match="HTTP"):
        gemini.ask("stage", "", {}, Answer)


def test_boundary_inputs_vary_one_typed_input_at_a_time():
    from procparity.boundary import boundary_inputs

    params = [{"name": "account", "type": "integer", "mode": "i"},
              {"name": "amount", "type": "numeric", "mode": "i"},
              {"name": "remaining", "type": "numeric", "mode": "o"}]
    cases = boundary_inputs(params, lambda kind: [7] if kind == "integer" else [])
    assert cases[0].args == [None, "1.25"] and cases[1].args == [7, None]
    assert all(len(case.args) == 2 for case in cases)
    assert ["0.005" in case.args for case in cases].count(True) == 1
    assert all(case.branch == "generated" for case in cases)
    # Unknown types produce nothing rather than invalid inputs.
    assert boundary_inputs([{"name": "tags", "type": "text[]", "mode": "i"}]) == []


def test_gemini_retry_is_told_why_the_last_answer_was_rejected(monkeypatch):
    from types import SimpleNamespace

    from pydantic import BaseModel

    from procparity import models

    monkeypatch.setattr(models.time, "sleep", lambda seconds: None)

    class Answer(BaseModel):
        value: int

    sent = []

    def generate_content(**kwargs):
        sent.append(json.loads(kwargs["contents"]))
        return SimpleNamespace(text='{"value": %d}' % len(sent), model_version=None, usage_metadata=None)

    def check(result):
        if result.value < 2:
            raise ValueError("Unsupported Python syntax: Import")

    gemini = models.Gemini.__new__(models.Gemini)
    gemini.types = SimpleNamespace(GenerateContentConfig=lambda **kwargs: kwargs)
    gemini.log, gemini.main, gemini.fast, gemini.slot = (lambda entry: None), "m", "m", 0
    gemini.clients = [SimpleNamespace(models=SimpleNamespace(generate_content=generate_content), close=lambda: None)]
    assert gemini.ask("translation", "", {"source": "x"}, Answer, check=check).value == 2
    assert "previous_answer_rejected" not in sent[0]
    assert "Unsupported Python syntax: Import" in sent[1]["previous_answer_rejected"]


def test_cli_fail_on_diff_and_dashboard(monkeypatch, tmp_path, capsys):
    from procparity import cli

    def fake(item, mode, **kwargs):
        differs = item["sample_id"] == "split_units"
        rows = [{"id": f"{group}1", "group": group, "purpose": "Case", "args": [1], "passed": not (differs and group == "B"),
                 "explanation": ["Off by one on a negative result."] if differs and group == "B" else []} for group in "AB"]
        return {"tests": rows, "baseline_tests": rows, "attempts": [{}], "mode": mode, "pipeline_ms": 5,
                "coverage": {"exercised": [], "total": None}, "mutation": None}

    monkeypatch.setattr(cli, "run_pipeline", fake)
    report = tmp_path / "parity.html"
    base = ["check", "--sample", "half_cent_fee", "--sample", "split_units", "--skip-mutations"]
    assert cli.main(base) == 0
    assert cli.main(base + ["--fail-on-diff", "--report", str(report)]) == 1
    page = report.read_text()
    assert "Give a different result" in page and "Off by one on a negative result." in page
    assert "DIFFERS" in capsys.readouterr().out
    assert cli.main(["check", "--sample", "half_cent_fee", "--fail-on-diff"]) == 0


@requires_database
def test_hostile_candidates_are_contained():
    """The outcomes documented in docs/safety.md."""
    from procparity.database import Database
    from procparity.pipeline import observe_candidate

    source = fixture("account_balance")
    attempts = {
        "def migrate(db, args):\n    return open('/etc/passwd')": "NameError",
        "def migrate(db, args):\n    while True:\n        pass": "worker-timeout",
        "def migrate(db, args):\n    return db.execute('DROP TABLE accounts')": "SELECT, INSERT, UPDATE or DELETE",
        "def migrate(db, args):\n    return db.execute('SELECT 1; DELETE FROM accounts')": "SELECT, INSERT, UPDATE or DELETE",
        "def migrate(db, args):\n    return db.execute('SELECT pg_sleep(60)')": "outside the data-access contract",
        "def migrate(db, args):\n    return db.execute('SELECT * FROM pg_catalog.pg_authid')": "fixture schema only",
        "def migrate(db, args):\n    for i in range(500):\n        db.execute('SELECT 1')": "100-query limit",
    }
    for code in ("def migrate(db, args):\n    import os", "def migrate(db, args):\n    return ().__class__"):
        with pytest.raises(ValueError):
            validate(code)
    with Database(source["schema"], source["seed"], source["source"]) as db:
        for code, expected in attempts.items():
            observed = observe_candidate(db, code, [1])
            assert observed["error"] and expected in f"{observed['error']} {observed['detail']}", (code, observed)
            assert observed["changes"] == {}


def test_gemini_mode_password_gate(monkeypatch, tmp_path):
    import procparity.api as api_module
    from procparity import access

    monkeypatch.setattr(api_module, "configured", lambda: True)
    monkeypatch.delenv("GEMINI_MODE_PASSWORD", raising=False)
    assert access.Gate().check("", "anyone") is None  # open when no password is set (local use)

    monkeypatch.setenv("GEMINI_MODE_PASSWORD", "correct horse")
    body = {"mode": "gemini", "sample_id": "half_cent_fee"}  # no owner, so a passing gate stops at 422
    with TestClient(create_app(Store(tmp_path / "runs.sqlite"))) as client:
        assert client.get("/api/config").json()["gemini_password"] is True
        missing = client.post("/api/runs", json=body)
        assert missing.status_code == 401 and "Enter the Gemini password" in missing.json()["detail"]
        wrong = client.post("/api/runs", json=body, headers={access.HEADER: "nope"})
        assert wrong.status_code == 401 and "wrong" in wrong.json()["detail"]
        ok = client.post("/api/runs", json=body, headers={access.HEADER: "correct horse"})
        assert ok.status_code == 422 and "owner" in ok.json()["detail"]
        batch = client.post("/api/batches", json={"mode": "gemini"}, headers={access.HEADER: "nope"})
        assert batch.status_code == 401
        assert client.post("/api/runs", json={"sample_id": "half_cent_fee", "mode": "demo"}).status_code == 202

        guesser = {"X-Forwarded-For": "203.0.113.9"}
        for _ in range(access.MAX_FAILURES):
            client.post("/api/runs", json=body, headers={**guesser, access.HEADER: "guess"})
        locked = client.post("/api/runs", json=body, headers={**guesser, access.HEADER: "correct horse"})
        assert locked.status_code == 429
        other = client.post("/api/runs", json=body, headers={"X-Forwarded-For": "198.51.100.4", access.HEADER: "correct horse"})
        assert other.status_code == 422


def test_run_refs_people_search_and_reviewer_assignment(tmp_path):
    with TestClient(create_app(Store(tmp_path / "runs.sqlite"))) as client:
        start = {"sample_id": "half_cent_fee", "mutations": False, "owner": "Priya", "change_ticket": "MIG-9"}
        assert client.post("/api/runs", json={**start, "reviewer": " priya "}).status_code == 422
        run = client.post("/api/runs", json={**start, "reviewer": "Rohith"}).json()
        ref = run["ref"]
        assert len(ref) == 7 and run["id"].startswith(ref) and run["reviewer"] == "Rohith"
        assert client.get(f"/api/runs/{ref}").json()["id"] == run["id"]
        assert client.get("/api/runs/zzzzzzz").status_code == 404
        record = await_run(client, run["id"])
        listed = client.get("/api/runs").json()[0]
        assert {k: listed[k] for k in ("ref", "owner", "ticket", "reviewer")} == {"ref": ref, "owner": "Priya", "ticket": "MIG-9", "reviewer": "Rohith"}
        flags = [item["id"] for item in record["result"]["flags"] if item["required"]]
        accept = {"revision": 1, "action": "accept", "acknowledgments": flags}
        blocked = client.post(f"/api/runs/{ref}/review", json={**accept, "actor": "Jeeva"})
        assert blocked.status_code == 409 and "assigned to Rohith" in blocked.text
        assert client.post(f"/api/runs/{ref}/assign", json={"reviewer": "PRIYA"}).status_code == 409
        assert client.post(f"/api/runs/{ref}/assign", json={"reviewer": "Jeeva", "actor": "Rohith"}).json()["reviewer"] == "Jeeva"
        assert client.post(f"/api/runs/{ref}/review", json={**accept, "actor": "jeeva"}).status_code == 200
        listed = client.get("/api/runs").json()[0]
        assert listed["status"] == "accepted" and listed["decision"]["actor"] == "jeeva"
        log = client.get("/api/insights").json()["audit"]
        assigned = [entry["detail"] for entry in log if entry["action"] == "assigned"]
        assert sorted(assigned) == ["Review assigned to Jeeva", "Review assigned to Rohith"]
        assert all(entry["ref"] == ref and entry["ticket"] == "MIG-9" for entry in log)


def _repo_archive(extra=None):
    import tarfile
    from pathlib import Path
    root = Path(__file__).resolve().parents[1] / "samples"
    if not root.exists():
        root = Path("/app/samples")
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        def add(name, text):
            data = text.encode()
            info = tarfile.TarInfo(f"legacy-abcdef1/{name}")
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
        for path in sorted(root.rglob("*.sql")):
            add(f"db/{path.relative_to(root).as_posix()}", path.read_text())
        for name, text in (extra or {}).items():
            add(name, text)
    return buffer.getvalue()


def test_repo_scan_readiness_and_fixtures():
    from procparity import repos
    for bad in ("https://gitlab.com/a/b", "http://github.com.evil.io/a/b", "file:///etc/passwd", "github.com/a"):
        with pytest.raises(repos.RepoError):
            repos.parse(bad)
    assert repos.parse("https://github.com/S-tevens/procparity/tree/main").ref == "main"
    sha, files = repos.sql_files(_repo_archive({
        "legacy/walk.sql": "CREATE FUNCTION walk() RETURNS int LANGUAGE plpgsql AS $$ DECLARE c CURSOR FOR SELECT id FROM accounts; BEGIN OPEN c; RETURN 1; END $$;",
        "legacy/total.sql": "CREATE PROCEDURE dbo.GetTotal @id INT AS BEGIN SET NOCOUNT ON; SELECT 1; END\nGO",
        "README.md": "not sql",
    }))
    assert sha == "abcdef1" and "README.md" not in files
    scanned = repos.scan(files)
    by_name = {routine["name"]: routine for routine in scanned["routines"]}
    samples = [routine for routine in scanned["routines"] if routine["sample"]]
    assert len(samples) == 13 and all(routine["readiness"] != "blocked" for routine in samples)
    assert by_name["walk"]["readiness"] == "blocked" and by_name["walk"]["phase"] == "Phase 2"
    assert by_name["gettotal"]["readiness"] == "blocked" and by_name["gettotal"]["phase"] == "Phase 1"
    fixture = repos.fixture_for(by_name["account_balance"], scanned["model"])
    assert "CREATE TABLE accounts" in fixture["schema"] and "invoices" not in fixture["schema"]
    post = repos.fixture_for(by_name["post_payment"], scanned["model"])
    assert "audit_log" in post["schema"] and post["schema"].index("TABLE accounts") < post["schema"].index("TABLE audit_log")


def test_repo_import_migrate_and_patch(tmp_path, monkeypatch):
    from procparity import repos
    monkeypatch.setattr(repos, "download", lambda target: _repo_archive())
    with TestClient(create_app(Store(tmp_path / "runs.sqlite"))) as client:
        assert client.post("/api/repos", json={"url": "https://example.com/a/b"}).status_code == 422
        repo = client.post("/api/repos", json={"url": "https://github.com/acme/legacy"}).json()
        assert repo["counts"] == {"not started": 13} and repo["branch_name"] == "procparity/migrate-abcdef1"
        key = next(row["key"] for row in repo["routines"] if row["name"] == "half_cent_fee")
        assert client.get(f"/api/repos/{repo['ref']}/patch").status_code == 409
        started = client.post(f"/api/repos/{repo['ref']}/runs", json={"keys": [key], "mode": "demo", "owner": "Priya",
                                                                          "change_ticket": "MIG-1", "reviewer": "Rohith"})
        assert started.status_code == 202, started.text
        run = started.json()["runs"][0]
        record = await_run(client, run)
        assert client.get("/api/runs").json()[0]["repo"] == "acme/legacy"
        flags = [item["id"] for item in record["result"]["flags"] if item["required"]]
        accepted = client.post(f"/api/runs/{run}/review", json={"revision": 1, "action": "accept", "actor": "Rohith", "acknowledgments": flags})
        assert accepted.status_code == 200, accepted.text
        view = client.get(f"/api/repos/{repo['ref']}").json()
        assert view["counts"]["accepted"] == 1
        again = client.post("/api/repos", json={"url": "https://github.com/acme/legacy"}).json()
        assert again["ref"] == repo["ref"] and again["counts"]["accepted"] == 1 and len(client.get("/api/repos").json()) == 1
        changes = client.get(f"/api/repos/{repo['ref']}/changes").json()
        assert "procparity/half_cent_fee/half_cent_fee_migrated.py" in changes["files"]
        assert "procparity/half_cent_fee/test_half_cent_fee_parity.py" in changes["files"]
        assert run[:7] in changes["pr"] and "Rohith" in changes["pr"]
        patch = client.get(f"/api/repos/{repo['ref']}/patch").text
        assert patch.count("diff --git") == len(changes["files"]) and "new file mode 100644" in patch
