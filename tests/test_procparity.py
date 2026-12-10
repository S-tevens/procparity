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
        assert len(client.get(f"{base}/tests?group=B").json()) == 2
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
                assert {"migration.py", "procedure.sql", "schema.sql", "seed.sql", "tests.json"} <= set(archive.namelist())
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
    assert all(item["passed"] for item in result["tests"])
    assert [row["args"] for row in result["tests"] if row["group"] == "B"] == [["0.30"]]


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
