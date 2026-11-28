"""HTTP API. Small on purpose — the interface is the answer object, not a chat box.

    POST /ask    {"question": "...", "role": "Staff", "as_of": "2026-08-12"}
    GET  /health, /projects, /bench, /log
"""
from __future__ import annotations

import json
from datetime import datetime

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from . import bench as bench_mod
from .cli import log_query
from pathlib import Path

from .config import DB_PATH, LLM, ROOT
from .ingest import connect
from .nlu import narrate
from .answers import answer_question
from .samples import GROUPS

app = FastAPI(title="conFluX",
              description="Authoritative organisational answers with evidence, "
                          "as-of time and access control.",
              version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"],
                   allow_headers=["*"])


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    role: str = Field(default="Staff", pattern="^(External|Staff|Manager)$")
    as_of: str | None = None
    project_id: str | None = None
    attribute: str | None = None
    narrate: bool = False


@app.get("/health")
def health() -> dict:
    con = connect()
    return {
        "ok": True,
        "records": con.execute("SELECT count(*) FROM record").fetchone()[0],
        "claims": con.execute("SELECT count(*) FROM claim").fetchone()[0],
        "model": LLM.model if LLM.usable else "(offline: template mode)",
        "db": str(DB_PATH.name),
    }


@app.post("/ask")
def ask(req: AskRequest) -> dict:
    con = connect()
    try:
        answer = answer_question(con, req.question, req.role, as_of=req.as_of,
                                 project_id=req.project_id, attribute=req.attribute)
    except Exception as exc:                              # noqa: BLE001
        raise HTTPException(500, f"resolution failed: {exc}") from exc

    if req.narrate:
        polished = narrate(answer)
        if polished:
            answer.text = polished

    log_query(con, answer)
    return answer.to_dict()


@app.get("/projects")
def projects() -> dict:
    con = connect()
    rows = con.execute(
        """SELECT p.project_id, p.project_name,
                  (SELECT count(*) FROM record r WHERE r.project_id=p.project_id) AS records,
                  (SELECT count(*) FROM record r WHERE r.project_id=p.project_id
                     AND r.visibility='Restricted') AS restricted
           FROM project p ORDER BY p.project_id""").fetchall()
    return {"projects": [dict(r) for r in rows]}


@app.get("/bench")
def bench() -> dict:
    result = bench_mod.run(connect())
    return {"summary": result["summary"],
            "rows": [{"query_id": r["query_id"], "role": r["role"],
                      "as_of": r["as_of"], "verdict": str(r["answer"].verdict),
                      "value": r["answer"].value, "score": r["result"]["score"]}
                     for r in result["rows"]]}


@app.get("/log")
def log(limit: int = 20) -> dict:
    con = connect()
    rows = con.execute("SELECT * FROM query_log ORDER BY id DESC LIMIT ?", (limit,))
    return {"entries": [dict(r) for r in rows]}


@app.get("/questions")
def questions() -> dict:
    """Curated real questions, grouped by what the person is trying to do."""
    return {"groups": GROUPS}


@app.get("/timeline/{project_id}")
def timeline(project_id: str, role: str = "Staff", as_of: str | None = None) -> dict:
    con = connect()
    from .answers import answer_question as aq
    ans = aq(con, f"when did it change for {project_id}", role, as_of=as_of,
             project_id=project_id)
    return {"project_id": project_id, "verdict": str(ans.verdict),
            "timeline": ans.timeline, "text": ans.text}


# ── built UI, if `npm run build` has been run ────────────────────────────────
_DIST = ROOT / "web" / "dist"
if _DIST.exists():
    from fastapi.staticfiles import StaticFiles
    app.mount("/ui", StaticFiles(directory=_DIST, html=True), name="ui")


@app.get("/")
def index():
    if _DIST.exists():
        from fastapi.responses import RedirectResponse
        return RedirectResponse("/ui/")
    return {"service": "conFlux",
            "docs": "/docs",
            "ui": "run `npm run build` in web/ to serve the interface at /ui",
            "try": "POST /ask {'question': 'What is the current approved release "
                    "window for Atlas checkout, and why did it change?', 'role': 'Staff'}"}
