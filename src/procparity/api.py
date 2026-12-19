import io
import logging
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import psycopg
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, model_validator

from .insights import insights, summarize
from . import repos as repo_tools
from . import access
from .contracts import TestInput
from .database import FixtureError, lock_shared_databases, validate_sources
from .execution import validate
from .export import bundle, export_ready
from .models import ModelFailure, configured
from .pipeline import run_pipeline, verify_edit
from .report import dashboard
from .samples import catalog, fixture
from .storage import Conflict, Store

STATIC = Path(__file__).with_name("static")
logger = logging.getLogger("procparity")


class CreateRun(BaseModel):
    mode: Literal["demo", "gemini"] = "demo"
    sample_id: str | None = None
    title: str = Field(default="Uploaded routine", min_length=1, max_length=120)
    source: str = Field(default="", max_length=120_000)
    schema_sql: str = Field(default="", max_length=120_000)
    seed: str = Field(default="", max_length=120_000)
    ordered: bool = False
    tests: list[TestInput] = Field(default_factory=list, max_length=18)
    mutations: bool = True
    owner: str = Field(default="", max_length=120)
    change_ticket: str = Field(default="", max_length=80)
    reviewer: str = Field(default="", max_length=120)


class CreateBatch(BaseModel):
    mode: Literal["demo", "gemini"] = "demo"
    sample_ids: list[str] = Field(default_factory=list, max_length=40)
    mutations: bool = True
    owner: str = Field(default="", max_length=120)
    change_ticket: str = Field(default="", max_length=80)
    reviewer: str = Field(default="", max_length=120)


class ImportRepo(BaseModel):
    url: str = Field(min_length=1, max_length=300)


class RepoRuns(BaseModel):
    keys: list[str] = Field(min_length=1, max_length=60)
    mode: Literal["demo", "gemini"] = "demo"
    mutations: bool = False
    owner: str = Field(default="", max_length=120)
    change_ticket: str = Field(default="", max_length=80)
    reviewer: str = Field(default="", max_length=120)


class Assign(BaseModel):
    reviewer: str = Field(min_length=1, max_length=120)
    actor: str = Field(default="", max_length=120)


class Review(BaseModel):
    action: Literal["accept", "edit", "reject"]
    revision: int = Field(ge=1)
    note: str = Field(default="", max_length=1000)
    actor: str = Field(default="", max_length=120)
    acknowledgments: list[str] = Field(default_factory=list, max_length=100)
    code: str | None = Field(default=None, max_length=50_000)

    @model_validator(mode="after")
    def edit_code(self):
        if self.action == "edit" and not self.code:
            raise ValueError("Provide edited Python")
        return self


def execute_job(store, run_id, function, *args, **kwargs):
    try:
        result = function(*args, emit=lambda event: store.event(run_id, event), **kwargs)
        store.finish(run_id, result)
    except (FixtureError, ModelFailure, SyntaxError) as exc:
        store.fail(run_id, str(exc)[:500])
    except psycopg.Error as exc:
        if exc.sqlstate:
            store.fail(run_id, f"PostgreSQL {exc.sqlstate}: {(exc.diag.message_primary or '')[:300]}")
        else:
            store.fail(run_id, "PostgreSQL connection failed. Check the dedicated fixture database configuration.")
    except Exception as exc:
        logger.error("Run %s failed (%s)", run_id, type(exc).__name__)
        store.fail(run_id, f"Run failed ({type(exc).__name__}).")


def create_app(store=None):
    store = store or Store()

    @asynccontextmanager
    async def lifespan(app):
        store.initialize()
        locked = lock_shared_databases()
        logger.info("Closed shared databases to run roles: %s", ", ".join(locked) or "none (no admin access)")
        with ThreadPoolExecutor(max_workers=2, thread_name_prefix="procparity") as executor:
            app.state.executor = executor
            yield

    app = FastAPI(title="ProcParity", version="0.1.0", lifespan=lifespan)
    gate = access.Gate()

    def allow_gemini(request):
        try:
            gate.check(request.headers.get(access.HEADER, ""), access.client_id(request))
        except access.Denied as exc:
            raise HTTPException(exc.status, str(exc)) from None
    app.mount("/assets", StaticFiles(directory=STATIC), name="assets")

    @app.middleware("http")
    async def revalidate_assets(request, call_next):
        # Revalidate pages and assets on each load (ETag keeps it cheap), so an update never shows stale styles.
        response = await call_next(request)
        if request.url.path.startswith("/assets/") or request.url.path in ("/", "/showcase", "/safety"):
            response.headers["Cache-Control"] = "no-cache"
        return response

    @app.get("/favicon.ico", include_in_schema=False)
    def favicon():  # browsers ask for this path on their own, outside the page's <link>
        return FileResponse(STATIC / "favicon.png", media_type="image/png")

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/showcase", include_in_schema=False)
    def showcase():
        return FileResponse(STATIC / "showcase.html")

    @app.get("/safety", include_in_schema=False)
    def safety():
        return FileResponse(STATIC / "safety.html")

    @app.get("/api/config")
    def config():
        return {"gemini_available": configured(), "gemini_password": access.required(), "samples": catalog()}

    @app.get("/api/samples/{sample_id}")
    def sample(sample_id: str):
        try:
            return fixture(sample_id)
        except KeyError:
            raise HTTPException(404, "Sample not found") from None

    @app.get("/api/runs")
    def list_runs():
        return store.list()

    @app.post("/api/runs", status_code=202)
    def start(payload: CreateRun, request: Request):
        if payload.mode == "gemini" and not configured():
            raise HTTPException(409, "Gemini configuration is required to run this mode.")
        if payload.mode == "gemini":
            allow_gemini(request)
        if payload.sample_id:
            try:
                selected = fixture(payload.sample_id)
            except KeyError:
                raise HTTPException(404, "Sample not found") from None
        else:
            if payload.mode != "gemini":
                raise HTTPException(422, "Uploaded fixtures require Gemini mode.")
            selected = {"name": payload.title, "source": payload.source, "schema": payload.schema_sql,
                        "seed": payload.seed, "ordered": payload.ordered}
        owner, ticket, reviewer = payload.owner.strip(), payload.change_ticket.strip(), payload.reviewer.strip()
        if payload.mode == "gemini" and (not owner or not ticket):
            raise HTTPException(422, "Enter the migration owner and change ticket.")
        if payload.mode == "gemini" and not reviewer:
            raise HTTPException(422, "Enter the reviewer who will accept or reject this change.")
        if reviewer and reviewer.casefold() == (owner or "Demo migration engineer").casefold():
            raise HTTPException(422, "Pick a reviewer other than the migration owner.")
        selected["release"] = {"owner": owner or "Demo migration engineer", "ticket": ticket or "DEMO-001"}
        selected["tests"] = [test.model_dump() for test in payload.tests]
        try:
            validate_sources(selected["schema"], selected["seed"], selected["source"])
        except FixtureError as exc:
            raise HTTPException(422, str(exc)) from None
        run_id = store.create(selected["name"], payload.mode, selected["release"]["owner"], selected["release"]["ticket"], reviewer)
        request.app.state.executor.submit(
            execute_job, store, run_id, run_pipeline, selected, payload.mode, mutations=payload.mutations
        )
        return store.get(run_id)

    @app.post("/api/batches", status_code=202)
    def start_batch(payload: CreateBatch, request: Request):
        """Start one run per sample (all samples when none are named); they share the run board."""
        ids = payload.sample_ids or [item["id"] for item in catalog()]
        unknown = [key for key in ids if key not in {item["id"] for item in catalog()}]
        if unknown:
            raise HTTPException(404, f"Unknown sample: {unknown[0]}")
        if payload.mode == "gemini":
            allow_gemini(request)
        return [start(CreateRun(mode=payload.mode, sample_id=key, mutations=payload.mutations,
                                owner=payload.owner, change_ticket=payload.change_ticket,
                                reviewer=payload.reviewer), request)
                for key in dict.fromkeys(ids)]

    @app.get("/api/batches/report", include_in_schema=False)
    def batch_report(ids: str = Query(default="", max_length=4000)):
        """A one-page dashboard of finished runs (the most recent 24 when no ids are given)."""
        chosen = [item for item in ids.split(",") if item] or [run["id"] for run in store.list()[:24]]
        runs = []
        for run_id in chosen:
            try:
                record = store.get(run_id)
            except KeyError:
                continue
            if record["result"]:
                runs.append({"name": record["title"], "result": record["result"]})
            elif record["state"] == "failed":
                runs.append({"name": record["title"], "error": record["error"] or "Run failed"})
        modes = {run["result"]["mode"] for run in runs if "result" in run}
        return Response(dashboard(runs, modes.pop() if len(modes) == 1 else "mixed"), media_type="text/html")

    @app.get("/api/insights")
    def insight_summary():
        """Risk counters, per-routine readiness and the audit trail across the most recent 100 runs."""
        records = []
        for run in store.list():
            try:
                records.append(store.get(run["id"]))
            except KeyError:
                continue
        return insights(records)

    @app.get("/api/runs/{run_id}")
    def read(run_id: str):
        try:
            return store.get(run_id)
        except KeyError:
            raise HTTPException(404, "Run not found") from None

    @app.get("/api/runs/{run_id}/tests")
    def tests(run_id: str, group: Literal["A", "B"] | None = None):
        result = read(run_id)["result"]
        if not result:
            return []
        return [row for row in result["tests"] if group is None or row["group"] == group]

    @app.post("/api/runs/{run_id}/review")
    def review(run_id: str, payload: Review, request: Request):
        try:
            run_id = store.resolve(run_id)
            if payload.action == "edit":
                validate(payload.code)
            previous = store.review(
                run_id, payload.revision, payload.action, payload.acknowledgments, payload.note, payload.actor
            )
        except KeyError:
            raise HTTPException(404, "Run not found") from None
        except Conflict as exc:
            raise HTTPException(409, str(exc)) from None
        except (SyntaxError, ValueError) as exc:
            raise HTTPException(422, str(exc)) from None
        if payload.action == "edit":
            request.app.state.executor.submit(
                execute_job, store, run_id, verify_edit, previous, payload.code, note=payload.note, actor=payload.actor.strip() or "Demo migration engineer"
            )
        return store.get(run_id)

    @app.post("/api/runs/{run_id}/assign")
    def assign(run_id: str, payload: Assign):
        try:
            return store.assign(run_id, payload.reviewer, payload.actor)
        except KeyError:
            raise HTTPException(404, "Run not found") from None
        except Conflict as exc:
            raise HTTPException(409, str(exc)) from None

    # ---------- repositories ----------
    imports = {}

    def repo_or_404(repo_id):
        try:
            return store.get_repo(repo_id)
        except KeyError:
            raise HTTPException(404, "Repository not found. Import it again from Repositories.") from None

    def repo_rows(repo, evidence=False):
        latest = store.repo_runs(repo["id"], evidence=evidence)
        rows = []
        for routine in repo["scan"]["routines"]:
            run = latest.get(routine["key"])
            row = {k: v for k, v in routine.items() if k != "source"} | {"run": None, "run_ref": None, "status": "not started",
                                                                           "decision": None, "same": None, "tests": None, "unseen": None, "unseen_same": None}
            if routine["readiness"] == "blocked" and not run:
                row["status"] = "blocked"
            if run:
                summary = summarize(run)
                row.update(run=run["id"], run_ref=run["ref"], status=summary["status"], decision=summary["decision"],
                           same=summary["same"], tests=summary["tests"], unseen=summary["unseen"], unseen_same=summary["unseen_same"])
                row["_result"] = run["result"]
            row["why"] = {"blocked": routine["reason"], "not started": "Not migrated yet.", "running": "Still running.",
                          "failed": "The run failed.", "differs": "The Python still differs from the SQL on some tests.",
                          "undecided": "Matches the SQL but nobody has accepted it yet.", "rejected": "A reviewer rejected it.",
                          "accepted": ""}.get(row["status"], "")
            rows.append(row)
        return rows

    def repo_view(repo):
        rows = repo_rows(repo)
        counts = {}
        for row in rows:
            counts[row["status"]] = counts.get(row["status"], 0) + 1
        return {key: repo[key] for key in ("id", "ref", "url", "owner", "name", "branch", "sha", "created")} | {
            "routines": [{k: v for k, v in row.items() if k != "_result"} for row in rows], "counts": counts,
            "skipped": repo["scan"]["skipped"], "tables": repo["scan"]["tables"], "files": repo["scan"]["files"],
            "branch_name": repo_tools.branch_name(repo), "commands": repo_tools.commands(repo)}

    def accepted_changes(repo):
        rows = repo_rows(repo, evidence=True)
        accepted = [(row, row["_result"]) for row in rows if row["status"] == "accepted" and row.get("_result")]
        return rows, repo_tools.changes(accepted)

    @app.post("/api/repos", status_code=201)
    def import_repo(payload: ImportRepo, request: Request):
        try:
            target = repo_tools.parse(payload.url)
        except repo_tools.RepoError as exc:
            raise HTTPException(422, str(exc)) from None
        client, now = access.client_id(request), time.monotonic()
        recent = [stamp for stamp in imports.get(client, []) if now - stamp < 60]
        if len(recent) >= 5:
            raise HTTPException(429, "Five imports a minute is the limit. Wait a minute and try again.")
        imports[client] = recent + [now]
        try:
            sha, files = repo_tools.sql_files(repo_tools.download(target))
            if not files:
                raise repo_tools.RepoError("This repository has no .sql files. ProcParity looks for PostgreSQL routines in .sql, .psql and .pgsql files.")
            scanned = repo_tools.scan(files)
        except repo_tools.RepoError as exc:
            raise HTTPException(422, str(exc)) from None
        repo_id = store.add_repo(target.url, target.owner, target.name, target.ref, sha, scanned)
        return repo_view(store.get_repo(repo_id))

    @app.get("/api/repos")
    def list_repos():
        return store.list_repos()

    @app.get("/api/repos/{repo_id}")
    def read_repo(repo_id: str):
        return repo_view(repo_or_404(repo_id))

    @app.post("/api/repos/{repo_id}/runs", status_code=202)
    def migrate_repo(repo_id: str, payload: RepoRuns, request: Request):
        repo = repo_or_404(repo_id)
        routines = {routine["key"]: routine for routine in repo["scan"]["routines"]}
        unknown = [key for key in payload.keys if key not in routines]
        if unknown:
            raise HTTPException(404, f"No routine {unknown[0]} in this repository. Scan it again.")
        chosen = [routines[key] for key in dict.fromkeys(payload.keys)]
        blocked = [routine for routine in chosen if routine["readiness"] == "blocked"]
        if blocked:
            raise HTTPException(422, f"{blocked[0]['name']} can't run yet: {blocked[0]['reason']}")
        if payload.mode == "demo":
            unprepared = [routine["name"] for routine in chosen if not routine.get("sample")]
            if unprepared:
                raise HTTPException(422, f"Prepared translations exist only for the built-in samples. Use Gemini mode for {', '.join(unprepared[:3])}.")
        started = []
        for routine in chosen:
            common = dict(mode=payload.mode, mutations=payload.mutations, owner=payload.owner,
                          change_ticket=payload.change_ticket, reviewer=payload.reviewer)
            if payload.mode == "demo":
                created = start(CreateRun(sample_id=routine["sample"], **common), request)
            else:
                item = repo_tools.fixture_for(routine, repo["scan"]["model"])
                created = start(CreateRun(title=item["name"], source=item["source"], schema_sql=item["schema"],
                                          seed=item["seed"], **common), request)
            store.tag(created["id"], repo["id"], routine["key"])
            started.append(created["id"])
        return {"runs": started, "repo": repo_view(store.get_repo(repo["id"]))}

    @app.get("/api/repos/{repo_id}/changes")
    def repo_changes(repo_id: str):
        repo = repo_or_404(repo_id)
        rows, files = accepted_changes(repo)
        return {"files": files, "pr": repo_tools.pr_body(repo, rows), "patch_bytes": len(repo_tools.patch(files).encode()) if files else 0}

    def download_name(repo, suffix):
        return {"Content-Disposition": f'attachment; filename="procparity-{repo["name"]}{suffix}"'}

    @app.get("/api/repos/{repo_id}/patch")
    def repo_patch(repo_id: str):
        repo = repo_or_404(repo_id)
        _, files = accepted_changes(repo)
        if not files:
            raise HTTPException(409, "Accept at least one routine from this repository to build the patch.")
        return Response(repo_tools.patch(files), media_type="text/x-diff", headers={"Content-Disposition": 'attachment; filename="procparity.patch"'})

    @app.get("/api/repos/{repo_id}/pr.md")
    def repo_pr(repo_id: str):
        repo = repo_or_404(repo_id)
        rows, _ = accepted_changes(repo)
        return Response(repo_tools.pr_body(repo, rows), media_type="text/markdown", headers={"Content-Disposition": 'attachment; filename="procparity-pr.md"'})

    @app.get("/api/repos/{repo_id}/changes.zip")
    def repo_zip(repo_id: str):
        repo = repo_or_404(repo_id)
        rows, files = accepted_changes(repo)
        if not files:
            raise HTTPException(409, "Accept at least one routine from this repository to download its files.")
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
            for path, content in files.items():
                archive.writestr(path, content)
            archive.writestr("procparity.patch", repo_tools.patch(files))
            archive.writestr("procparity-pr.md", repo_tools.pr_body(repo, rows))
        return Response(output.getvalue(), media_type="application/zip", headers=download_name(repo, ".zip"))

    @app.get("/api/runs/{run_id}/export")
    def export(run_id: str, format: Literal["md", "pdf"] = Query(default="md")):
        try:
            result = store.get(run_id, evidence=True)["result"]
        except KeyError:
            raise HTTPException(404, "Run not found") from None
        if not result or not export_ready(result):
            raise HTTPException(409, "Accept the current candidate before exporting.")
        data = bundle(result, format)
        filename = f"procparity-{result['routine']['name']}-r{result['revision']}.zip"
        return Response(data, media_type="application/zip", headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
        })

    return app


app = create_app()
