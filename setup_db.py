#!/usr/bin/env python3
"""Setup/reset the Terras database.

Usage:
  python setup_db.py init    Create DB if missing, ensure schema, settings and default admin.
  python setup_db.py reset   Delete and recreate DB (keeps no data). Adds default admin
                             and seeds seller details/quote terms in the settings table.

Default admin account (created only when there are no users):
  username: admin
  password: password
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
from pathlib import Path

from werkzeug.security import generate_password_hash

import setup_database
from settings_defaults import DEFAULT_SETTINGS

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "terras.db"
SETTINGS_PATH = BASE_DIR / "app_settings.json"


def ensure_schema(conn: sqlite3.Connection) -> None:
    cols = {row[1] for row in conn.execute("PRAGMA table_info(quotes)")}
    if "config_json" not in cols:
        conn.execute("ALTER TABLE quotes ADD COLUMN config_json TEXT")
    if "snapshot_path" not in cols:
        conn.execute("ALTER TABLE quotes ADD COLUMN snapshot_path TEXT")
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


def ensure_default_admin(conn: sqlite3.Connection) -> None:
    count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if int(count) == 0:
        conn.execute(
            "INSERT INTO users (username, password_hash, role, active) VALUES (?, ?, 'admin', 1)",
            ("admin", generate_password_hash("password")),
        )
        conn.commit()
        print("Created default admin user: admin / password")
    else:
        print(f"Users already exist ({count}); no default admin created.")


def ensure_settings() -> None:
    if not SETTINGS_PATH.exists():
        SETTINGS_PATH.write_text(
            json.dumps(DEFAULT_SETTINGS, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        print(f"Created settings: {SETTINGS_PATH.name}")

    # Keep the database settings table aligned with the JSON file.
    try:
        values = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
        if not isinstance(values, dict):
            raise ValueError("settings must be an object")
        conn = sqlite3.connect(DB_PATH)
        try:
            for key, value in values.items():
                if key not in DEFAULT_SETTINGS:
                    continue
                conn.execute(
                    "INSERT INTO settings (key, value) VALUES (?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (key, json.dumps(value, ensure_ascii=False)),
                )
            conn.commit()
        finally:
            conn.close()
    except (OSError, ValueError, sqlite3.Error) as error:
        print(f"Kon instellingen niet synchroniseren: {error}")


def init_db() -> None:
    created = not DB_PATH.exists()
    conn = setup_database.create_and_populate_db(str(DB_PATH))
    conn.close()
    conn = sqlite3.connect(DB_PATH)
    try:
        ensure_schema(conn)
        ensure_default_admin(conn)
    finally:
        conn.close()
    ensure_settings()
    print(("Created" if created else "Initialized") + f" database: {DB_PATH}")


def reset_db(force: bool) -> None:
    if DB_PATH.exists() and not force:
        raise SystemExit("Refusing to reset existing database without --yes")
    if DB_PATH.exists():
        DB_PATH.unlink()
        print(f"Deleted {DB_PATH.name}")
    # also remove snapshot references? keep files; db is source of truth
    init_db()


def main() -> None:
    parser = argparse.ArgumentParser(description="Setup or reset Terras database.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init", help="Create/initialize database and default admin if needed")
    p_reset = sub.add_parser("reset", help="Delete and recreate the database")
    p_reset.add_argument("--yes", action="store_true", help="Confirm destructive reset")
    args = parser.parse_args()

    if args.cmd == "init":
        init_db()
    elif args.cmd == "reset":
        reset_db(force=args.yes)


if __name__ == "__main__":
    main()
