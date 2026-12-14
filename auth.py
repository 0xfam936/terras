from __future__ import annotations

import secrets
import sqlite3
from functools import wraps
from typing import Any, Callable

from flask import jsonify, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from db_store import connect

ROLES = ("admin", "verkoper")


def ensure_auth_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE COLLATE NOCASE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('admin','verkoper')),
            active INTEGER NOT NULL DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()

    row = conn.execute("SELECT COUNT(*) FROM users").fetchone()
    count = int(row[0]) if row else 0
    if count == 0:
        conn.execute(
            "INSERT INTO users (username, password_hash, role, active) VALUES (?, ?, ?, 1)",
            ("admin", generate_password_hash("password"), "admin"),
        )
        conn.commit()


def current_user() -> dict[str, Any] | None:
    user_id = session.get("user_id")
    if not user_id:
        return None
    conn = connect()
    try:
        row = conn.execute(
            "SELECT id, username, role, active FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        if not row or not row["active"]:
            session.clear()
            return None
        return {
            "id": row["id"],
            "username": row["username"],
            "role": row["role"],
            "active": bool(row["active"]),
        }
    finally:
        conn.close()


def login_user(username: str, password: str) -> dict[str, Any] | None:
    username = (username or "").strip()
    password = password or ""
    if not username or not password:
        return None
    conn = connect()
    try:
        row = conn.execute(
            "SELECT id, username, password_hash, role, active FROM users WHERE username = ? COLLATE NOCASE",
            (username,),
        ).fetchone()
        if not row or not row["active"]:
            return None
        if not check_password_hash(row["password_hash"], password):
            return None
        session.clear()
        session["user_id"] = row["id"]
        session["csrf"] = secrets.token_urlsafe(24)
        return {"id": row["id"], "username": row["username"], "role": row["role"]}
    finally:
        conn.close()


def logout_user() -> None:
    session.clear()


def login_required(view: Callable):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user():
            if request.path.startswith("/api/"):
                return jsonify({"error": "Niet ingelogd."}), 401
            return redirect(url_for("login_page"))
        return view(*args, **kwargs)

    return wrapped


def admin_required(view: Callable):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = current_user()
        if not user:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Niet ingelogd."}), 401
            return redirect(url_for("login_page"))
        if user["role"] != "admin":
            return jsonify({"error": "Geen toegang."}), 403
        return view(*args, **kwargs)

    return wrapped


def list_users(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT id, username, role, active, created_at FROM users ORDER BY id"
    ).fetchall()
    return [dict(r) for r in rows]


def create_user(conn: sqlite3.Connection, username: str, password: str, role: str) -> int:
    username = (username or "").strip()
    if len(username) < 3:
        raise ValueError("Gebruikersnaam moet minstens 3 tekens zijn.")
    if len(password or "") < 6:
        raise ValueError("Wachtwoord moet minstens 6 tekens zijn.")
    if role not in ROLES:
        raise ValueError("Ongeldige rol.")
    cur = conn.execute(
        "INSERT INTO users (username, password_hash, role, active) VALUES (?, ?, ?, 1)",
        (username, generate_password_hash(password), role),
    )
    conn.commit()
    return int(cur.lastrowid)


def update_user(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    username: str | None = None,
    password: str | None = None,
    role: str | None = None,
    active: bool | None = None,
) -> None:
    row = conn.execute("SELECT id, role, active FROM users WHERE id = ?", (user_id,)).fetchone()
    if not row:
        raise ValueError("Gebruiker niet gevonden.")

    # Prevent locking yourself out: keep at least one active admin.
    if role is not None and role not in ROLES:
        raise ValueError("Ongeldige rol.")
    new_role = role if role is not None else row["role"]
    new_active = bool(active) if active is not None else bool(row["active"])
    if row["role"] == "admin" and (new_role != "admin" or not new_active):
        admins = conn.execute(
            "SELECT COUNT(*) FROM users WHERE role='admin' AND active=1 AND id <> ?",
            (user_id,),
        ).fetchone()[0]
        if int(admins) == 0:
            raise ValueError("Er moet minstens één actieve admin blijven.")

    fields = []
    values: list[Any] = []
    if username is not None:
        username = username.strip()
        if len(username) < 3:
            raise ValueError("Gebruikersnaam moet minstens 3 tekens zijn.")
        fields.append("username = ?")
        values.append(username)
    if password:
        if len(password) < 6:
            raise ValueError("Wachtwoord moet minstens 6 tekens zijn.")
        fields.append("password_hash = ?")
        values.append(generate_password_hash(password))
    if role is not None:
        fields.append("role = ?")
        values.append(role)
    if active is not None:
        fields.append("active = ?")
        values.append(1 if active else 0)
    if not fields:
        return
    values.append(user_id)
    conn.execute(f"UPDATE users SET {', '.join(fields)} WHERE id = ?", values)
    conn.commit()


def delete_user(conn: sqlite3.Connection, user_id: int) -> None:
    row = conn.execute("SELECT id, role, active FROM users WHERE id = ?", (user_id,)).fetchone()
    if not row:
        raise ValueError("Gebruiker niet gevonden.")
    if row["role"] == "admin" and row["active"]:
        admins = conn.execute(
            "SELECT COUNT(*) FROM users WHERE role='admin' AND active=1 AND id <> ?",
            (user_id,),
        ).fetchone()[0]
        if int(admins) == 0:
            raise ValueError("Kan de laatste actieve admin niet verwijderen.")
    conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    conn.commit()
