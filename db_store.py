from __future__ import annotations

import base64
import io
import json
import math
import os
import re
import sqlite3
import tempfile
import time
from pathlib import Path
from typing import Any

import setup_database
from settings_defaults import DEFAULT_SETTINGS

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "terras.db"
SETTINGS_PATH = BASE_DIR / "app_settings.json"
EXPORT_DIR = BASE_DIR / "exports"
SNAPSHOT_DIR = EXPORT_DIR / "snapshots"

MAX_IMAGE_BYTES = 16 * 1024 * 1024

# Hard dimension limits in centimetres. Keep in sync with app.js/viewer.js.
DIMENSION_LIMITS = {
    "width": (100.0, 600.0),
    "height": (100.0, 300.0),
    "depth": (100.0, 400.0),
}

SIDE_KEYS = (
    "left_pane",
    "right_pane",
    "front_panel_left",
    "front_panel_right",
    "front_pane_no_pole",
)

DEFAULT_KINDS = {
    "terrace": "frame",
    "backpoles": "frame",
    "front_pole_mid": "frame",
    "terrace_top": "roof",
    "top_side_pane": "roof",
    "left_pane": "side",
    "right_pane": "side",
    "front_panel_left": "side",
    "front_panel_right": "side",
    "front_pane_no_pole": "side",
}

def money(value: float) -> float:
    return round(float(value) + 1e-9, 2)


def to_float(value: Any, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return float(default)


def to_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return int(default)


def safe_filename(name: str, fallback: str = "Client") -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", (name or "").strip()).strip("._")
    return cleaned or fallback


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def ensure_schema(conn: sqlite3.Connection) -> None:
    # Base schema comes from the legacy/setup script.
    setup_database.create_and_populate_db(str(DB_PATH))
    # Add columns required by the app.
    columns = {row[1] for row in conn.execute("PRAGMA table_info(quotes)")}
    if "config_json" not in columns:
        conn.execute("ALTER TABLE quotes ADD COLUMN config_json TEXT")
    if "snapshot_path" not in columns:
        conn.execute("ALTER TABLE quotes ADD COLUMN snapshot_path TEXT")
    conn.commit()


def init_database() -> None:
    conn = connect()
    try:
        ensure_schema(conn)
    finally:
        conn.close()


def table_names(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    return [row[0] for row in rows]


def table_columns(conn: sqlite3.Connection, table: str) -> list[dict[str, Any]]:
    return [
        {
            "name": row[1],
            "type": row[2] or "TEXT",
            "notnull": bool(row[3]),
            "default": row[4],
            "pk": bool(row[5]),
        }
        for row in conn.execute(f'PRAGMA table_info("{table}")')
    ]


def valid_table(conn: sqlite3.Connection, table: str) -> bool:
    return table in table_names(conn)


def _sanitize_setting(key: str, value: Any, default: Any) -> Any:
    numeric_limits = {
        "btw_rate": (0.0, 100.0),
        "profit_margin": (0.0, 500.0),
        "quote_valid_days": (0.0, 365.0),
        "deposit_percentage": (0.0, 100.0),
        "deposit_days": (0.0, 365.0),
        "payment_days": (0.0, 365.0),
        "frame_base_cost": (0.0, 50000.0),
        "frame_cost_per_m2": (0.0, 5000.0),
        "frame_height_surcharge_per_cm": (0.0, 100.0),
        "back_pole_cost_each": (0.0, 5000.0),
        "front_pole_cost_each": (0.0, 5000.0),
    }
    if key in numeric_limits:
        low, high = numeric_limits[key]
        return min(high, max(low, to_float(value, float(default))))
    text_keys = (
        "word_template_path",
        "word_save_directory",
        "company_name",
        "company_address",
        "company_phone",
        "company_email",
        "company_iban",
        "quote_notes",
    )
    if key in text_keys:
        return value.strip() if isinstance(value, str) else str(default)
    return default


def _decode_db_setting(raw: Any, default: Any) -> Any:
    if raw is None:
        return default
    try:
        return json.loads(str(raw))
    except (ValueError, TypeError):
        return raw


def load_settings() -> dict[str, Any]:
    """Load settings with DB as source of truth, JSON as legacy fallback."""
    settings = dict(DEFAULT_SETTINGS)
    try:
        if SETTINGS_PATH.exists() and SETTINGS_PATH.stat().st_size:
            with SETTINGS_PATH.open("r", encoding="utf-8") as handle:
                loaded = json.load(handle)
            if isinstance(loaded, dict):
                for key, default in DEFAULT_SETTINGS.items():
                    if key in loaded:
                        settings[key] = _sanitize_setting(key, loaded.get(key), default)
    except (OSError, ValueError):
        pass

    try:
        conn = connect()
        try:
            rows = conn.execute("SELECT key, value FROM settings").fetchall()
        finally:
            conn.close()
        for row in rows:
            key = row["key"]
            if key in DEFAULT_SETTINGS:
                settings[key] = _sanitize_setting(
                    key,
                    _decode_db_setting(row["value"], DEFAULT_SETTINGS[key]),
                    DEFAULT_SETTINGS[key],
                )
    except sqlite3.Error:
        pass
    return settings


def save_settings(settings: dict[str, Any]) -> None:
    cleaned = {
        key: _sanitize_setting(key, settings.get(key), default)
        for key, default in DEFAULT_SETTINGS.items()
    }
    # Keep the JSON file for backwards compatibility and easy inspection.
    SETTINGS_PATH.write_text(
        json.dumps(cleaned, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    # Store the same values in the database so setup/reset owns the defaults.
    try:
        conn = connect()
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS settings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    key TEXT NOT NULL UNIQUE,
                    value TEXT NOT NULL
                )
                """
            )
            for key, value in cleaned.items():
                conn.execute(
                    "INSERT INTO settings (key, value) VALUES (?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (key, json.dumps(value, ensure_ascii=False)),
                )
            conn.commit()
        finally:
            conn.close()
    except sqlite3.Error:
        pass
