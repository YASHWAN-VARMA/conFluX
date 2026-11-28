"""Accounts, companies and sessions — standard library only.

No Auth0, no Clerk, no JWT library. A hackathon demo cannot depend on a third
party staying up, and `hashlib.scrypt` plus a random cookie is genuinely secure
at this scale.

Threat model we do cover:
  - passwords stored as scrypt hashes with a per-user salt, never plaintext
  - session tokens stored as SHA-256 hashes, so a database leak cannot be
    replayed as a session
  - HttpOnly + SameSite=Lax cookie, so page scripts cannot read it and
    cross-site POSTs do not carry it
  - every query is scoped to the session's company

What we do not cover (say so, don't pretend): rate limiting, password reset,
email verification, 2FA, account lockout.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import uuid
from datetime import datetime, timedelta

SESSION_COOKIE = "conflux_session"
SESSION_DAYS = 7

# app role → the viewer role the access gate understands
VIEWER_ROLE = {"admin": "Manager", "manager": "Manager",
               "staff": "Staff", "external": "External"}

ROLE_LABEL = {"admin": "Admin (workspace owner)", "manager": "Manager",
              "staff": "Staff", "external": "External"}


# ─────────────────────────────────────────────────────────── passwords
def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)
    return f"scrypt$16384$8$1${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt_hex, hash_hex = stored.split("$")
        if scheme != "scrypt":
            return False
        digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt_hex),
                                n=int(n), r=int(r), p=int(p), dklen=32)
        return hmac.compare_digest(digest.hex(), hash_hex)
    except (ValueError, AttributeError):
        return False


# ─────────────────────────────────────────────────────────── companies
def _slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return (s or "company")[:24]


def unique_slug(con: sqlite3.Connection, name: str) -> str:
    base = _slug(name)
    slug, n = base, 1
    while con.execute("SELECT 1 FROM company WHERE slug=?", (slug,)).fetchone():
        n += 1
        slug = f"{base}-{n}"
    return slug


def create_company(con: sqlite3.Connection, name: str,
                   created_by: str | None = None) -> dict:
    """Create a tenant. Its records will be stored with a `<slug>-` id prefix."""
    now = datetime.now().replace(microsecond=0).isoformat()
    company_id = f"co_{uuid.uuid4().hex[:10]}"
    slug = unique_slug(con, name)
    con.execute(
        "INSERT INTO company (company_id,name,slug,created_at,created_by,is_demo) "
        "VALUES (?,?,?,?,?,0)", (company_id, name.strip(), slug, now, created_by))
    con.commit()
    return {"company_id": company_id, "name": name.strip(), "slug": slug,
            "created_at": now}


def company(con: sqlite3.Connection, company_id: str) -> sqlite3.Row | None:
    return con.execute("SELECT * FROM company WHERE company_id=?", (company_id,)).fetchone()


# ─────────────────────────────────────────────────────────── users
def create_user(con: sqlite3.Connection, company_id: str, email: str, name: str,
                password: str, role: str = "staff") -> dict:
    if role not in VIEWER_ROLE:
        raise ValueError(f"unknown role {role!r}")
    email = email.strip().lower()
    if len(password) < 8:
        raise ValueError("password must be at least 8 characters")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ValueError("that does not look like an email address")
    if con.execute("SELECT 1 FROM app_user WHERE email=?", (email,)).fetchone():
        raise ValueError("an account with that email already exists")

    user_id = f"u_{uuid.uuid4().hex[:10]}"
    try:
        con.execute(
            """INSERT INTO app_user (user_id, company_id, email, name, password_hash,
                                     role, created_at) VALUES (?,?,?,?,?,?,?)""",
            (user_id, company_id, email, name.strip(), hash_password(password), role,
             datetime.now().replace(microsecond=0).isoformat()))
        con.commit()
    except sqlite3.IntegrityError as exc:
        # two signups can pass the check above at the same time; the database is
        # the authority, and losing that race means "already exists", not a 500
        con.rollback()
        raise ValueError("an account with that email already exists") from exc
    return {"user_id": user_id, "company_id": company_id, "email": email,
            "name": name.strip(), "role": role}


def authenticate(con: sqlite3.Connection, email: str, password: str) -> sqlite3.Row | None:
    row = con.execute("SELECT * FROM app_user WHERE email=?",
                      (email.strip().lower(),)).fetchone()
    if not row or not verify_password(password, row["password_hash"]):
        return None
    con.execute("UPDATE app_user SET last_login=? WHERE user_id=?",
                (datetime.now().replace(microsecond=0).isoformat(), row["user_id"]))
    con.commit()
    return row


# ─────────────────────────────────────────────────────────── sessions
def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(con: sqlite3.Connection, user: sqlite3.Row) -> str:
    token = secrets.token_urlsafe(32)
    now = datetime.now()
    con.execute(
        "INSERT INTO session (token_hash,user_id,company_id,created_at,expires_at) "
        "VALUES (?,?,?,?,?)",
        (_token_hash(token), user["user_id"], user["company_id"],
         now.replace(microsecond=0).isoformat(),
         (now + timedelta(days=SESSION_DAYS)).replace(microsecond=0).isoformat()))
    con.commit()
    return token


def get_session(con: sqlite3.Connection, token: str | None) -> dict | None:
    if not token:
        return None
    row = con.execute(
        """SELECT s.expires_at, u.user_id, u.company_id, u.email, u.name, u.role,
                  c.name AS company_name, c.slug
           FROM session s
           JOIN app_user u ON u.user_id = s.user_id
           JOIN company  c ON c.company_id = u.company_id
           WHERE s.token_hash=?""", (_token_hash(token),)).fetchone()
    if not row:
        return None
    if row["expires_at"] <= datetime.now().isoformat():
        end_session(con, token)
        return None
    return {"user_id": row["user_id"], "company_id": row["company_id"],
            "email": row["email"], "name": row["name"], "role": row["role"],
            "company_name": row["company_name"], "slug": row["slug"],
            "viewer_role": VIEWER_ROLE.get(row["role"], "Staff")}


def end_session(con: sqlite3.Connection, token: str) -> None:
    con.execute("DELETE FROM session WHERE token_hash=?", (_token_hash(token),))
    con.commit()


def purge_expired(con: sqlite3.Connection) -> int:
    cur = con.execute("DELETE FROM session WHERE expires_at <= ?",
                      (datetime.now().isoformat(),))
    con.commit()
    return cur.rowcount


# ─────────────────────────────────────────────────────────── demo tenant
DEMO_COMPANY_ID = "demo"


def ensure_demo_company(con: sqlite3.Connection) -> None:
    """The seeded corpus belongs to a company row so queries can name it."""
    if con.execute("SELECT 1 FROM company WHERE company_id=?", (DEMO_COMPANY_ID,)).fetchone():
        return
    con.execute(
        "INSERT INTO company (company_id,name,slug,created_at,is_demo) VALUES (?,?,?,?,1)",
        (DEMO_COMPANY_ID, "Atlas (demo workspace)", "demo",
         datetime.now().replace(microsecond=0).isoformat()))
    con.commit()


# ─────────────────────────────────────────────────────────── invites
INVITE_DAYS = 7
RESET_MINUTES = 60


def create_invite(con: sqlite3.Connection, company_id: str, email: str,
                  role: str, created_by: str | None) -> tuple[dict, str]:
    """Returns (invite, raw token). The token is never stored, only its hash."""
    email = email.strip().lower()
    if role not in VIEWER_ROLE:
        raise ValueError("unknown role")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ValueError("that does not look like an email address")
    if con.execute("SELECT 1 FROM app_user WHERE email=?", (email,)).fetchone():
        raise ValueError("that person already has an account")

    token = secrets.token_urlsafe(24)
    now = datetime.now()
    invite_id = f"inv_{uuid.uuid4().hex[:10]}"
    con.execute(
        """INSERT INTO invite (invite_id, company_id, email, role, token_hash,
                               created_by, created_at, expires_at)
           VALUES (?,?,?,?,?,?,?,?)""",
        (invite_id, company_id, email, role, _token_hash(token), created_by,
         now.replace(microsecond=0).isoformat(),
         (now + timedelta(days=INVITE_DAYS)).replace(microsecond=0).isoformat()))
    con.commit()
    return {"invite_id": invite_id, "email": email, "role": role,
            "expires_in_days": INVITE_DAYS}, token


def peek_invite(con: sqlite3.Connection, token: str) -> dict | None:
    row = con.execute(
        """SELECT i.*, c.name AS company_name FROM invite i
           JOIN company c ON c.company_id = i.company_id
           WHERE i.token_hash=?""", (_token_hash(token),)).fetchone()
    if not row or row["accepted_at"] or row["expires_at"] <= datetime.now().isoformat():
        return None
    return {"email": row["email"], "role": row["role"],
            "company_name": row["company_name"], "company_id": row["company_id"],
            "invite_id": row["invite_id"]}


def accept_invite(con: sqlite3.Connection, token: str, name: str,
                  password: str) -> dict:
    invite = peek_invite(con, token)
    if not invite:
        raise ValueError("that invitation is invalid or has expired")
    user = create_user(con, invite["company_id"], invite["email"], name,
                       password, invite["role"])
    con.execute("UPDATE invite SET accepted_at=? WHERE invite_id=?",
                (datetime.now().replace(microsecond=0).isoformat(), invite["invite_id"]))
    con.commit()
    return user


# ─────────────────────────────────────────────────────────── password reset
def create_reset(con: sqlite3.Connection, email: str) -> tuple[str | None, str | None]:
    """Returns (user_id, token) or (None, None). Callers must not reveal which."""
    row = con.execute("SELECT user_id FROM app_user WHERE email=?",
                      (email.strip().lower(),)).fetchone()
    if not row:
        return None, None
    token = secrets.token_urlsafe(24)
    now = datetime.now()
    con.execute("DELETE FROM reset WHERE user_id=?", (row["user_id"],))
    con.execute(
        "INSERT INTO reset (token_hash, user_id, created_at, expires_at) VALUES (?,?,?,?)",
        (_token_hash(token), row["user_id"],
         now.replace(microsecond=0).isoformat(),
         (now + timedelta(minutes=RESET_MINUTES)).replace(microsecond=0).isoformat()))
    con.commit()
    return row["user_id"], token


def peek_reset(con: sqlite3.Connection, token: str) -> dict | None:
    row = con.execute(
        """SELECT r.*, u.email FROM reset r JOIN app_user u ON u.user_id = r.user_id
           WHERE r.token_hash=?""", (_token_hash(token),)).fetchone()
    if not row or row["used_at"] or row["expires_at"] <= datetime.now().isoformat():
        return None
    return {"user_id": row["user_id"], "email": row["email"]}


def consume_reset(con: sqlite3.Connection, token: str, password: str) -> dict:
    target = peek_reset(con, token)
    if not target:
        raise ValueError("that reset link is invalid or has expired")
    if len(password) < 8:
        raise ValueError("password must be at least 8 characters")
    con.execute("UPDATE app_user SET password_hash=? WHERE user_id=?",
                (hash_password(password), target["user_id"]))
    con.execute("UPDATE reset SET used_at=? WHERE token_hash=?",
                (datetime.now().replace(microsecond=0).isoformat(), _token_hash(token)))
    con.execute("DELETE FROM session WHERE user_id=?", (target["user_id"],))
    con.commit()
    return target


def purge_expired_tokens(con: sqlite3.Connection) -> dict:
    now = datetime.now().isoformat()
    invites = con.execute("DELETE FROM invite WHERE expires_at <= ?", (now,)).rowcount
    resets = con.execute("DELETE FROM reset WHERE expires_at <= ?", (now,)).rowcount
    con.commit()
    return {"invites": invites, "resets": resets}
