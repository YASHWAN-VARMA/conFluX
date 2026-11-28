"""HTTP API.

Two ways in, on purpose:

* **public demo** — no account. `/ask` uses the seeded `demo` tenant and the role
  the caller asks for. This is the path a judge uses; it must never be blocked.
* **signed in** — `/auth/signup` creates a company and its admin, `/auth/login`
  starts a session. When a session exists, the company *and* the role come from
  the session and the request body is ignored (no privilege escalation).

The UI is same-origin (served at `/ui`), so cookies work without CORS gymnastics.
"""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import (Cookie, FastAPI, File, HTTPException, Query,
                     Request, Response, UploadFile)
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from . import auth, mail
from . import bench as bench_mod
from .answers import answer_question
from .cli import log_query
from .config import DB_PATH, LLM, ROOT
from .ingest import connect
from . import compose, pipeline
from .nlu import narrate
from .samples import GROUPS

app = FastAPI(
    title="conFluX",
    description="Authoritative organisational answers with evidence, as-of time "
                "and role-based access.",
    version="1.1.0",
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"],
                   allow_headers=["*"])

DEMO = "demo"


# ─────────────────────────────────────────────────────────── principal
def _principal(session: str | None, body_role: str | None,
               preview: str | None = None, con=None) -> dict:
    """Who is asking, and for which company.

    Signed in → the session decides both. An admin may preview another role's
    view, and only an admin: the check is here, on the server, not in the UI.
    Not signed in → the public demo tenant, read-only.
    """
    con = con or connect()
    if session:
        s = auth.get_session(con, session)
        if s:
            role = s["viewer_role"]
            previewed = None
            if s["role"] == "admin" and preview:
                role, previewed = preview, preview
            return {"company_id": s["company_id"], "role": role,
                    "user_id": s["user_id"], "auth": "session",
                    "company_name": s["company_name"], "app_role": s["role"],
                    "preview_as": previewed}
    # Signed out: only the synthetic public demo workspace is reachable, never a
    # real company. The role here is a *simulation* for the jury demo and it can
    # only ever select among views of that synthetic dataset.
    role = body_role or "Staff"
    return {"company_id": DEMO, "role": role, "user_id": None, "auth": "demo",
            "company_name": "Atlas (demo workspace)", "app_role": None,
            "demo_simulation": True}


def _scoped_project(con, who: dict, project_id: str | None) -> None:
    """A project id must belong to the caller's own workspace. Applies to the
    signed-in company and to the public demo alike, so a signed-out caller
    cannot name a real company's project."""
    if not project_id:
        return
    owned = con.execute("SELECT 1 FROM project WHERE project_id=? AND company_id=?",
                        (project_id, who["company_id"])).fetchone()
    if not owned:
        raise HTTPException(404, "no such project in this workspace")


def _require_visible_project(con, who: dict, project_id: str | None) -> None:
    """Ownership *and* visibility, or the same 404 either way.

    Checking ownership alone still leaks: a restricted project returned 200 with
    a refusal while an unknown id returned 404, so a caller could enumerate which
    projects exist without ever reading one.
    """
    _scoped_project(con, who, project_id)
    if not project_id:
        return
    visible = {p["project_id"] for p in
               _visible_projects(con, who["company_id"], who["role"])}
    if project_id not in visible:
        raise HTTPException(404, "no such project in this workspace")


def _visible_projects(con, company_id: str, role: str) -> list[dict]:
    """Projects the viewer can read at least one record in, with counts of what
    they can read. Nothing here is derived from records above their access."""
    from .retrieve import allowed_levels
    levels = sorted(allowed_levels(con, company_id, role))
    if not levels:
        return []
    marks = ",".join("?" for _ in levels)
    rows = con.execute(
        f"""SELECT p.project_id, p.project_name, count(r.record_id) AS records
            FROM project p JOIN record r
              ON r.project_id = p.project_id AND r.company_id = p.company_id
             AND r.visibility IN ({marks})
            WHERE p.company_id = ?
            GROUP BY p.project_id, p.project_name ORDER BY p.project_id""",
        (*levels, company_id)).fetchall()
    return [dict(r) for r in rows]


# ─────────────────────────────────────────────────────────── models
class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    # free-form: the tenant's access matrix decides which roles exist, so a
    # workbook may legitimately use Contributor / Lead / Executive.
    role: str = Field(default="Staff", max_length=40)
    as_of: str | None = None
    project_id: str | None = None
    attribute: str | None = None
    narrate: bool = False
    # honoured only for an admin session; ignored for everyone else
    preview_role: str | None = Field(default=None, max_length=40)


class SignupRequest(BaseModel):
    company_name: str = Field(min_length=2, max_length=80)
    name: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=5, max_length=120)
    password: str = Field(min_length=8, max_length=200)


class LoginRequest(BaseModel):
    email: str
    password: str


class ComposeRequest(BaseModel):
    project_id: str
    kind: str = Field(pattern="^(document|meeting|message)$")
    body: str = Field(min_length=10, max_length=20000)
    title: str = ""
    status: str | None = None
    visibility: str = "Internal"
    ts: str | None = None


class RoleRequest(BaseModel):
    role: str = Field(pattern="^(admin|manager|staff|external)$")


class ReviewClaimRequest(BaseModel):
    attribute: str = Field(min_length=2, max_length=60)
    value: str = Field(min_length=1, max_length=200)
    reason: str | None = None


class InviteRequest(BaseModel):
    email: str
    role: str = Field(default="staff", pattern="^(admin|manager|staff|external)$")


class AcceptInviteRequest(BaseModel):
    token: str = Field(min_length=8)
    name: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=8, max_length=200)


class ForgotRequest(BaseModel):
    email: str


class ResetRequest(BaseModel):
    token: str = Field(min_length=8)
    password: str = Field(min_length=8, max_length=200)


# ─────────────────────────────────────────────────────────── auth routes
def _set_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        auth.SESSION_COOKIE, token, max_age=auth.SESSION_DAYS * 86400,
        httponly=True, samesite="lax", secure=False, path="/")


@app.post("/auth/signup")
def signup(req: SignupRequest, response: Response,
           conflux_session: str | None = Cookie(default=None)) -> dict:
    """Create a company and its admin account, then sign in."""
    con = connect()
    try:
        company = auth.create_company(con, req.company_name)
        user = auth.create_user(con, company["company_id"], req.email, req.name,
                                req.password, role="admin")
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    con.execute("UPDATE company SET created_by=? WHERE company_id=?",
                (user["user_id"], company["company_id"]))
    con.commit()
    row = con.execute("SELECT * FROM app_user WHERE user_id=?", (user["user_id"],)).fetchone()
    token = auth.start_session(con, row)
    _set_cookie(response, token)
    return {"ok": True, "company": company, "user": user,
            "session": {"role": "admin", "viewer_role": "Manager"}}


@app.post("/auth/login")
def login(req: LoginRequest, response: Response) -> dict:
    con = connect()
    row = auth.authenticate(con, req.email, req.password)
    if not row:
        raise HTTPException(401, "wrong email or password")
    token = auth.start_session(con, row)
    _set_cookie(response, token)
    co = auth.company(con, row["company_id"])
    return {"ok": True, "user": {"user_id": row["user_id"], "email": row["email"],
                                 "name": row["name"], "role": row["role"]},
            "company": {"company_id": co["company_id"], "name": co["name"],
                        "slug": co["slug"]}}


@app.post("/auth/logout")
def logout(response: Response, conflux_session: str | None = Cookie(default=None)) -> dict:
    if conflux_session:
        auth.end_session(connect(), conflux_session)
    response.delete_cookie(auth.SESSION_COOKIE, path="/")
    return {"ok": True}


@app.get("/auth/me")
def me(conflux_session: str | None = Cookie(default=None)) -> dict:
    con = connect()
    s = auth.get_session(con, conflux_session)
    if not s:
        return {"authenticated": False, "demo": True,
                "company": {"company_id": DEMO, "name": "Atlas (demo workspace)"}}
    # teammates' emails and roles are admin business; everyone else gets none
    users = [dict(r) for r in con.execute(
        "SELECT user_id,email,name,role FROM app_user WHERE company_id=? ORDER BY created_at",
        (s["company_id"],))] if s["role"] == "admin" else []
    return {"authenticated": True, "user": s, "company": {
        "company_id": s["company_id"], "name": s["company_name"], "slug": s["slug"]},
        "team": users}


@app.post("/auth/invite")
def invite(req: InviteRequest, conflux_session: str | None = Cookie(default=None)) -> dict:
    """Admin picks a role; the invitee gets a single-use link to set their password."""
    con = connect()
    s = auth.get_session(con, conflux_session)
    if not s or s["role"] != "admin":
        raise HTTPException(403, "only an admin can invite people")
    try:
        inv, token = auth.create_invite(con, s["company_id"], req.email, req.role,
                                        s["user_id"])
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    link = mail.invite_link(token)
    sent = mail.send(req.email, f"You are invited to {s['company_name']} on conFluX",
                     mail.invite_body(s["company_name"], req.role, link))
    return {"ok": True, **inv, "link": link, "emailed": sent,
            "note": ("emailed to them" if sent else
                     "email is not configured, so here is the link to send yourself")}


@app.get("/auth/invite/{token}")
def invite_preview(token: str) -> dict:
    con = connect()
    inv = auth.peek_invite(con, token)
    if not inv:
        raise HTTPException(410, "that invitation is invalid or has expired")
    return inv


@app.post("/auth/accept-invite")
def accept_invite(req: AcceptInviteRequest, response: Response) -> dict:
    con = connect()
    try:
        user = auth.accept_invite(con, req.token, req.name, req.password)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    row = con.execute("SELECT * FROM app_user WHERE user_id=?", (user["user_id"],)).fetchone()
    _set_cookie(response, auth.start_session(con, row))
    return {"ok": True, "user": user}


@app.post("/auth/forgot")
def forgot(req: ForgotRequest) -> dict:
    """Always answers the same way, so it cannot be used to discover accounts."""
    con = connect()
    _uid, token = auth.create_reset(con, req.email)
    link = mail.reset_link(token) if token else None
    sent = mail.send(req.email, "Reset your conFluX password",
                     mail.reset_body(link)) if token else False
    body = {"ok": True,
            "message": "If that address has an account, a reset link is on its way."}
    # without SMTP there is no other way to deliver it; say so plainly
    if token and not sent:
        body["link"] = link
        body["message"] = ("Email is not configured in this build, so here is the "
                           "reset link — a real deployment would email it.")
    return body


@app.get("/auth/reset/{token}")
def reset_preview(token: str) -> dict:
    con = connect()
    target = auth.peek_reset(con, token)
    if not target:
        raise HTTPException(410, "that reset link is invalid or has expired")
    return {"email": target["email"]}


@app.post("/auth/reset")
def reset_password(req: ResetRequest, response: Response) -> dict:
    con = connect()
    try:
        auth.consume_reset(con, req.token, req.password)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    response.delete_cookie(auth.SESSION_COOKIE, path="/")
    return {"ok": True, "message": "Password updated. Sign in with the new one."}


# ─────────────────────────────────────────────────────────── upload
@app.post("/uploads")
async def upload_workbook(file: UploadFile = File(...),
                          conflux_session: str | None = Cookie(default=None)) -> dict:
    """Upload a workbook into the signed-in company. Replaces that company's data."""
    con = connect()
    s = auth.get_session(con, conflux_session)
    if not s:
        raise HTTPException(401, "sign in to upload — the demo workspace is read-only")
    if s["role"] not in ("admin", "manager"):
        raise HTTPException(403, "only an admin or manager can upload records")

    raw = await file.read()
    try:
        _, result = pipeline.store_upload(con, file, s["company_id"],
                                          s["user_id"], raw)
    except pipeline.WorkbookError as exc:
        raise HTTPException(400, str(exc)) from exc
    return result


@app.get("/uploads")
def list_uploads(conflux_session: str | None = Cookie(default=None)) -> dict:
    con = connect()
    s = auth.get_session(con, conflux_session)
    if not s:
        return {"uploads": [], "note": "sign in to see upload history"}
    if s["role"] not in ("admin", "manager"):
        return {"uploads": [], "note": "upload history is for admins and managers"}
    return {"uploads": pipeline.uploads_for(con, s["company_id"])}


# ─────────────────────────────────────────────────────────── team management
def _require_admin(conflux_session: str | None, con):
    s = auth.get_session(con, conflux_session)
    if not s:
        raise HTTPException(401, "sign in first")
    if s["role"] != "admin":
        raise HTTPException(403, "only an admin can manage the team")
    return s


@app.patch("/auth/users/{user_id}")
def change_role(user_id: str, req: RoleRequest,
                conflux_session: str | None = Cookie(default=None)) -> dict:
    con = connect()
    s = _require_admin(conflux_session, con)
    target = con.execute("SELECT * FROM app_user WHERE user_id=? AND company_id=?",
                         (user_id, s["company_id"])).fetchone()
    if not target:
        raise HTTPException(404, "no such user in this workspace")
    if target["role"] == "admin" and req.role != "admin":
        admins = con.execute("SELECT count(*) FROM app_user WHERE company_id=? AND role='admin'",
                             (s["company_id"],)).fetchone()[0]
        if admins <= 1:
            raise HTTPException(400, "this is the only admin — promote someone else first")
    con.execute("UPDATE app_user SET role=? WHERE user_id=?", (req.role, user_id))
    con.commit()
    return {"ok": True, "user_id": user_id, "role": req.role}


@app.delete("/auth/users/{user_id}")
def remove_user(user_id: str,
                conflux_session: str | None = Cookie(default=None)) -> dict:
    con = connect()
    s = _require_admin(conflux_session, con)
    if user_id == s["user_id"]:
        raise HTTPException(400, "you cannot remove your own account")
    target = con.execute("SELECT * FROM app_user WHERE user_id=? AND company_id=?",
                         (user_id, s["company_id"])).fetchone()
    if not target:
        raise HTTPException(404, "no such user in this workspace")
    if target["role"] == "admin":
        admins = con.execute("SELECT count(*) FROM app_user WHERE company_id=? AND role='admin'",
                             (s["company_id"],)).fetchone()[0]
        if admins <= 1:
            raise HTTPException(400, "this is the only admin")
    con.execute("DELETE FROM session WHERE user_id=?", (user_id,))
    con.execute("DELETE FROM app_user WHERE user_id=?", (user_id,))
    con.commit()
    return {"ok": True, "user_id": user_id}


# ─────────────────────────────────────────────────────────── composer
@app.post("/records")
def add_record(req: ComposeRequest,
               conflux_session: str | None = Cookie(default=None)) -> dict:
    """Add a meeting note, document or message to the workspace by hand."""
    con = connect()
    s = auth.get_session(con, conflux_session)
    if not s:
        raise HTTPException(401, "sign in to add records")
    if s["role"] not in ("admin", "manager", "staff"):
        raise HTTPException(403, "your role cannot add records")
    status, visibility = req.status, req.visibility
    if s["role"] == "staff":
        # Authority is decided on the server. A contributor can add evidence but
        # cannot mint it: no ratified minutes, no approved document, no Restricted.
        if req.kind == "meeting":
            raise HTTPException(403, "only a manager or admin can record ratified minutes")
        if visibility != "Internal":
            raise HTTPException(403, "only a manager or admin can restrict a record")
        if req.kind == "document":
            status = status or "Draft"
            if status not in ("Draft", "Reference", "Unapproved"):
                raise HTTPException(403, "only a manager or admin can approve a document")
        if req.project_id not in {p["project_id"] for p in
                                  _visible_projects(con, s["company_id"], s["viewer_role"])}:
            raise HTTPException(404, "no such project in this workspace")
    try:
        return compose.add_record(
            con, s["company_id"], s["slug"], project_id=req.project_id,
            kind=req.kind, body=req.body, title=req.title, status=status,
            visibility=visibility, ts=req.ts)
    except compose.ComposeError as exc:
        raise HTTPException(400, str(exc)) from exc


# ─────────────────────────────────────────────────────────── review queue
@app.get("/review")
def review_queue(conflux_session: str | None = Cookie(default=None)) -> dict:
    con = connect()
    s = auth.get_session(con, conflux_session)
    if not s:
        return {"records": [], "note": "sign in to see the review queue"}
    return {"records": compose.list_review(con, s["company_id"])}


@app.post("/review/{record_id}")
def review_resolve(record_id: str, req: ReviewClaimRequest,
                   conflux_session: str | None = Cookie(default=None)) -> dict:
    con = connect()
    s = auth.get_session(con, conflux_session)
    if not s or s["role"] not in ("admin", "manager", "staff"):
        raise HTTPException(403, "you cannot resolve review items")
    try:
        return compose.resolve_review(con, s["company_id"], record_id,
                                      attribute=req.attribute, value=req.value,
                                      reason=req.reason)
    except compose.ComposeError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.delete("/review/{record_id}")
def review_dismiss(record_id: str,
                   conflux_session: str | None = Cookie(default=None)) -> dict:
    con = connect()
    s = auth.get_session(con, conflux_session)
    if not s or s["role"] not in ("admin", "manager"):
        raise HTTPException(403, "you cannot dismiss review items")
    return compose.dismiss_review(con, s["company_id"], record_id)


# ─────────────────────────────────────────────────────────── ask
@app.post("/ask")
def ask(req: AskRequest, conflux_session: str | None = Cookie(default=None)) -> dict:
    who = _principal(conflux_session, req.role, req.preview_role)
    con = connect()

    _scoped_project(con, who, req.project_id)

    try:
        answer = answer_question(con, req.question, who["role"], as_of=req.as_of,
                                 project_id=req.project_id, attribute=req.attribute,
                                 company_id=who["company_id"])
    except Exception as exc:                                   # noqa: BLE001
        raise HTTPException(500, f"resolution failed: {exc}") from exc

    if req.narrate:
        polished = narrate(answer)
        if polished:
            answer.text = polished

    log_query(con, answer, company_id=who["company_id"], user_id=who["user_id"])
    payload = answer.public_dict()        # no withheld counts, no visibility classes
    payload["principal"] = {"auth": who["auth"], "role": who["role"],
                            "company": who["company_name"],
                            "app_role": who["app_role"],
                            "demo_simulation": bool(who.get("demo_simulation"))}
    return payload


# ─────────────────────────────────────────────────────────── read routes
@app.get("/search")
def search_records(
    q: str = Query(min_length=2, max_length=300),
    role: str = Query("Staff", max_length=40),
    as_of: str | None = None,
    project_id: str | None = None,
    k: int = Query(8, ge=1, le=20),
    preview_role: str | None = Query(None, max_length=40),
    conflux_session: str | None = Cookie(default=None),
) -> dict:
    """Related records for a question — retrieval only.

    This is the retrieval arm on its own: it never decides a value, it never
    widens access, and it costs nothing (no model call). `POST /ask` remains the
    only route that produces an answer.
    """
    from .retrieve import search as retrieve_search

    con = connect()
    who = _principal(conflux_session, role, preview_role)

    _scoped_project(con, who, project_id)

    hits = retrieve_search(con, q, who["role"], company_id=who["company_id"],
                           as_of=as_of, project_id=project_id, limit=k)
    for h in hits:
        h.pop("score", None)          # ranking is internal; the snippet is the product
    return {"query": q, "role": who["role"], "count": len(hits), "hits": hits}


@app.get("/health")
def health(role: str = Query("Staff", max_length=40),
           preview_role: str | None = Query(None, max_length=40),
           conflux_session: str | None = Cookie(default=None)) -> dict:
    from .retrieve import allowed_levels
    who = _principal(conflux_session, role, preview_role)
    con = connect()
    levels = sorted(allowed_levels(con, who["company_id"], who["role"]))
    if levels:
        marks = ",".join("?" for _ in levels)
        row = con.execute(
            f"SELECT count(*) FROM record WHERE company_id=? AND visibility IN ({marks})",
            (who["company_id"], *levels)).fetchone()[0]
        claims = con.execute(
            f"SELECT count(*) FROM claim WHERE company_id=? AND visibility IN ({marks})",
            (who["company_id"], *levels)).fetchone()[0]
        window = con.execute(
            f"""SELECT MIN(ts) AS first_ts, MAX(ts) AS last_ts FROM record
                WHERE company_id=? AND visibility IN ({marks})""",
            (who["company_id"], *levels)).fetchone()
    else:
        row = claims = 0
        window = {"first_ts": None, "last_ts": None}
    return {"ok": True, "records": row, "claims": claims,
            "model": LLM.attempts()[0][2] if LLM.usable else "(offline: template mode)",
            "fallback_model": (
                LLM.model2 if LLM.backup_ok
                else (LLM.fallbacks[0] if LLM.fallbacks else None)) if LLM.usable else None,
            "fallback_provider": ("secondary" if LLM.backup_ok else
                                  ("primary" if LLM.fallbacks else None)),
            "company": who["company_name"], "auth": who["auth"], "db": DB_PATH.name,
            "demo_simulation": bool(who.get("demo_simulation")),
            # the reader must not have to guess a date: a workspace whose records
            # start in October has nothing to say "as of" a hard-coded August day
            "as_of_default": (window["last_ts"] or "")[:10] or None,
            "first_record": (window["first_ts"] or "")[:10] or None}


@app.get("/projects")
def projects(role: str = Query("Staff", max_length=40),
             preview_role: str | None = Query(None, max_length=40),
             conflux_session: str | None = Cookie(default=None)) -> dict:
    """Only projects the viewer can read, with counts of the records they can read.

    Project names are not treated as public: a role that may read nothing (the
    workbook's External) gets an empty list, the same as a project that does not
    exist, so no card, count or name hints at what sits above their access.
    """
    who = _principal(conflux_session, role, preview_role)
    con = connect()
    return {"projects": _visible_projects(con, who["company_id"], who["role"]),
            "company": who["company_name"]}


@app.get("/bench")
def bench() -> dict:
    """Always the demo tenant — this is the organiser benchmark, not a tenant view."""
    result = bench_mod.run(connect())
    return {"summary": result["summary"],
            "rows": [{"query_id": r["query_id"], "role": r["role"],
                      "as_of": r["as_of"], "verdict": str(r["answer"].verdict),
                      "value": r["answer"].value, "score": r["result"]["score"]}
                     for r in result["rows"]]}


@app.get("/log")
def log(limit: int = Query(20, ge=1, le=100),
        preview_role: str | None = Query(None, max_length=40),
        conflux_session: str | None = Cookie(default=None)) -> dict:
    """Search history. Your own questions only; an admin sees the workspace's.

    History stores answers, so it is held to the same rule as the records the
    answers came from. It never returns another person's question or value to a
    viewer, and the public demo has no shared history at all.
    """
    who = _principal(conflux_session, None, preview_role)
    con = connect()
    if who["auth"] != "session":
        return {"entries": [], "note": "sign in to keep a search history"}
    admin_view = who["app_role"] == "admin" and not who.get("preview_as")
    if admin_view:
        rows = con.execute(
            "SELECT * FROM query_log WHERE company_id=? ORDER BY id DESC LIMIT ?",
            (who["company_id"], limit)).fetchall()
    else:
        rows = con.execute(
            "SELECT * FROM query_log WHERE company_id=? AND user_id=? "
            "ORDER BY id DESC LIMIT ?",
            (who["company_id"], who["user_id"], limit)).fetchall()
    entries = []
    for r in rows:
        e = dict(r)
        e.pop("withheld", None)            # audit-only, never sent to a client
        if not admin_view and e.get("role") != who["role"]:
            # asked under a wider role earlier (admin preview): keep the question,
            # drop the answer so history cannot widen today's view
            e["value"] = None
            e["citations"] = "[]"
        entries.append(e)
    return {"entries": entries}


@app.get("/cost")
def cost() -> dict:
    """How much model budget is left. The demo runs on templates, so this stays flat."""
    from .llm import spend
    return spend()


@app.get("/questions")
def questions(
    role: str = Query("Staff", max_length=40),
    preview_role: str | None = Query(None, max_length=40),
    conflux_session: str | None = Cookie(default=None),
) -> dict:
    """Suggested questions, filtered to projects this caller can actually read.

    The list is static, so without filtering it advertises a restricted project
    by name — a leak in the prompt itself, and a suggestion that can only end in
    a refusal.
    """
    who = _principal(conflux_session, role, preview_role)
    con = connect()

    visible_projects = _visible_projects(con, who["company_id"], who["role"])
    if not visible_projects:
        # nothing readable: suggesting questions would only invite refusals
        return {"groups": [], "role": who["role"]}
    visible = {p["project_name"].lower() for p in visible_projects}
    hidden = {r["project_name"].lower() for r in con.execute(
        "SELECT project_name FROM project WHERE company_id=?",
        (who["company_id"],))} - visible

    groups = []
    for group in GROUPS:
        items = [i for i in group.get("items", [])
                 if not any(h and h in i["q"].lower() for h in hidden)]
        if items:
            groups.append({**group, "items": items})
    return {"groups": groups, "role": who["role"]}


@app.get("/projects/{project_id}")
def project(project_id: str, role: str = "Staff",
            as_of: str | None = None,
            preview_role: str | None = Query(None, max_length=40),
            conflux_session: str | None = Cookie(default=None)) -> dict:
    """One project, its records and its decision history, access-filtered."""
    from .answers import project_detail

    con = connect()
    who = _principal(conflux_session, role, preview_role)
    _require_visible_project(con, who, project_id)
    if project_id not in {p["project_id"] for p in
                          _visible_projects(con, who["company_id"], who["role"])}:
        raise HTTPException(404, "no such project in this workspace")
    got = project_detail(con, project_id, who["role"], who["company_id"], as_of)
    if not got.get("ok"):
        raise HTTPException(404, "no such project in this workspace")
    return got


@app.get("/timeline/{project_id}")
def timeline(project_id: str, role: str = "Staff", as_of: str | None = None,
             preview_role: str | None = Query(None, max_length=40),
             conflux_session: str | None = Cookie(default=None)) -> dict:
    who = _principal(conflux_session, role, preview_role)
    con = connect()
    _require_visible_project(con, who, project_id)
    ans = answer_question(con, f"when did it change for {project_id}", who["role"],
                          as_of=as_of, project_id=project_id,
                          company_id=who["company_id"])
    return {"project_id": project_id, "verdict": str(ans.verdict),
            "timeline": ans.timeline, "text": ans.text}


# ─────────────────────────────────────────────────────────── static UI
_DIST = ROOT / "web" / "dist"
if (_DIST / "assets").exists():
    from fastapi.staticfiles import StaticFiles
    app.mount("/ui/assets", StaticFiles(directory=_DIST / "assets"), name="assets")


@app.get("/ui/{path:path}", include_in_schema=False)
def spa(path: str):
    """Serve the single-page app for any /ui/* route (login, join, reset …)."""
    from fastapi.responses import FileResponse, RedirectResponse
    if not _DIST.exists():
        return RedirectResponse("/")
    candidate = _DIST / path
    if path and candidate.is_file():
        return FileResponse(candidate)
    return FileResponse(_DIST / "index.html")


@app.get("/")
def index():
    if _DIST.exists():
        from fastapi.responses import RedirectResponse
        return RedirectResponse("/ui/")
    return {"service": "conflux",
            "docs": "/docs",
            "ui": "run `make ui` to build the interface at /ui",
            "try": "POST /ask {'question': 'What is the current approved release "
                    "window for Atlas checkout, and why did it change?', 'role': 'Staff'}"}
