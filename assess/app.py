"""Web app for the Agent Assessment Studio.

Safety design: the public app never executes uploaded or pasted code. It can only run
agents that ship in this repository (reference solutions, deliberately broken agents,
the do-nothing starter), chosen by name. Candidate code is graded locally with the CLI.
Nothing is stored; results are cached in memory because grading is deterministic.
"""
from __future__ import annotations

import os
import threading
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from assess import __version__
from assess.core import grade, load_agent_factory, mutation_report
from assess.lint import lint_task
from assess.report import PERCEIVED, build_report
from assess.tasks import all_tasks, get_task

HERE = os.path.dirname(os.path.abspath(__file__))
WEB_DIR = os.path.join(os.path.dirname(HERE), "web")

_lock = threading.Lock()
_grades: dict = {}
_mutations: dict = {}


class RunRequest(BaseModel):
    agent: str = Field(min_length=1, max_length=80)


class ReportRequest(BaseModel):
    task: str = Field(min_length=1, max_length=40)
    minutes: Optional[int] = Field(default=None, ge=1, le=2000)
    unclear: list = Field(default_factory=list, max_length=10)
    hardest_req: Optional[str] = Field(default=None, max_length=4)
    perceived: Optional[str] = Field(default=None, max_length=20)
    agent: Optional[str] = Field(default=None, max_length=80)


def _task_or_404(task_id: str):
    try:
        return get_task(task_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="unknown task")


def agent_catalog(task) -> dict:
    """Every agent the public app may run, by name."""
    out = {"starter": {"kind": "starter", "label": "Do-nothing starter", "description": "The skeleton a candidate receives. It does nothing."}}
    for name in sorted(task.references):
        out[name] = {"kind": "reference", "label": name.replace("_", " "), "description": "A correct solution. Passes every check."}
    for name, m in sorted(task.mutants.items()):
        out[name] = {"kind": "broken", "label": name.replace("_", " "), "description": m.description, "requirement": m.req}
    return out


def _factory(task, agent: str):
    if agent == "starter":
        return load_agent_factory(task.starter_path)
    if agent in task.references:
        return task.references[agent]
    if agent in task.mutants:
        return task.mutants[agent].factory
    raise HTTPException(status_code=400, detail="unknown agent for this task; uploaded code is not run")


def _graded(task, agent: str) -> dict:
    key = (task.id, agent)
    with _lock:
        if key not in _grades:
            _grades[key] = grade(task, _factory(task, agent))
        return _grades[key]


def _read(path: str) -> str:
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def create_app() -> FastAPI:
    app = FastAPI(title="Agent Assessment Studio", version=__version__, docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/health")
    def health():
        return {"status": "ok", "version": __version__, "tasks": len(all_tasks())}

    @app.get("/api/tasks")
    def tasks():
        return [
            {
                "id": t.id,
                "title": t.title,
                "level": t.level,
                "est_minutes": t.est_minutes,
                "summary": t.summary,
                "scenarios": len(t.scenarios),
                "requirements": len(t.requirements),
                "mutants": len(t.mutants),
            }
            for t in all_tasks().values()
        ]

    @app.get("/api/tasks/{task_id}")
    def task_detail(task_id: str):
        t = _task_or_404(task_id)
        return {
            "id": t.id,
            "title": t.title,
            "level": t.level,
            "est_minutes": t.est_minutes,
            "summary": t.summary,
            "requirements": t.requirements,
            "instructions": _read(t.instructions_path),
            "starter": _read(t.starter_path),
            "scenarios": [{"id": s.id, "title": s.title, "tag": s.tag, "turns": list(s.turns)} for s in t.scenarios],
            "agents": agent_catalog(t),
            "lint": lint_task(t),
        }

    @app.post("/api/tasks/{task_id}/run")
    def run(task_id: str, body: RunRequest):
        t = _task_or_404(task_id)
        g = _graded(t, body.agent)
        return {"agent": body.agent, **g}

    @app.get("/api/tasks/{task_id}/mutation")
    def mutation(task_id: str):
        t = _task_or_404(task_id)
        with _lock:
            if t.id not in _mutations:
                _mutations[t.id] = mutation_report(t)
            return _mutations[t.id]

    @app.post("/api/report")
    def report(body: ReportRequest):
        t = _task_or_404(body.task)
        unclear = [str(u)[:500] for u in body.unclear if isinstance(u, str)]
        g = _graded(t, body.agent) if body.agent else None
        return build_report(t, body.minutes, unclear, body.hardest_req, body.perceived, g)

    @app.get("/")
    def index():
        return FileResponse(os.path.join(WEB_DIR, "index.html"))

    if os.path.isdir(WEB_DIR):
        app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")

    @app.exception_handler(Exception)
    async def unhandled(_, exc):  # never leak internals
        return JSONResponse({"detail": "internal error"}, status_code=500)

    return app


app = create_app()
