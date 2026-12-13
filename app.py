"""Terras web app.

Flask replacement for the original Ursina desktop terrace configurator.
The existing SQLite database, pricing rules and Word export are reused.
"""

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

from flask import (
    Flask,
    jsonify,
    render_template,
    request,
    send_file,
    send_from_directory,
)

import setup_database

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

DEFAULT_SETTINGS = {
    "btw_rate": 21.0,
    "profit_margin": 20.0,
    "word_template_path": "",
    "word_save_directory": "",
}

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 32 * 1024 * 1024
app.json.sort_keys = False


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def money(value: float) -> float:
    return round(float(value) + 1e-9, 2)


def to_float(value: Any, default: float) -> float:
    try:
        number = float(str(value).replace(",", ".").strip())
        if math.isnan(number) or math.isinf(number):
            return default
        return number
    except (TypeError, ValueError):
        return default


def to_int(value: Any, default: int) -> int:
    try:
        return int(float(str(value).strip()))
    except (TypeError, ValueError):
        return default


def safe_filename(name: str, fallback: str = "Client") -> str:
    name = (name or "").strip() or fallback
    name = re.sub(r"[^\w\-. ]+", "", name, flags=re.UNICODE).strip()
    name = name.replace(" ", "_")
    return name[:80] or fallback


# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_schema(conn: sqlite3.Connection) -> None:
    columns = {row[1] for row in conn.execute("PRAGMA table_info(quotes)")}
    if "config_json" not in columns:
        conn.execute("ALTER TABLE quotes ADD COLUMN config_json TEXT")
    if "snapshot_path" not in columns:
        conn.execute("ALTER TABLE quotes ADD COLUMN snapshot_path TEXT")
    conn.commit()


def init_database() -> None:
    EXPORT_DIR.mkdir(exist_ok=True)
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)

    existing_tables: set[str] = set()
    if DB_PATH.exists():
        conn = connect()
        try:
            existing_tables = set(table_names(conn))
        finally:
            conn.close()

    if not {"quotes", "frame_colors", "roof_panes", "side_panes"}.issubset(
        existing_tables
    ):
        seed_connection = setup_database.create_and_populate_db(str(DB_PATH))
        seed_connection.close()

    conn = connect()
    try:
        ensure_schema(conn)
    finally:
        conn.close()


def table_names(conn: sqlite3.Connection) -> list[str]:
    return [
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )
    ]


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


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------


def load_settings() -> dict[str, Any]:
    settings = dict(DEFAULT_SETTINGS)
    try:
        if SETTINGS_PATH.exists() and SETTINGS_PATH.stat().st_size:
            with SETTINGS_PATH.open("r", encoding="utf-8") as handle:
                loaded = json.load(handle)
            if isinstance(loaded, dict):
                settings["btw_rate"] = max(0.0, to_float(loaded.get("btw_rate"), settings["btw_rate"]))
                settings["profit_margin"] = max(0.0, to_float(loaded.get("profit_margin"), settings["profit_margin"]))
                settings["word_template_path"] = str(loaded.get("word_template_path") or "")
                settings["word_save_directory"] = str(loaded.get("word_save_directory") or "")
    except (OSError, ValueError, json.JSONDecodeError):
        pass
    return settings


def save_settings(settings: dict[str, Any]) -> None:
    SETTINGS_PATH.write_text(
        json.dumps(settings, indent=2, ensure_ascii=False), encoding="utf-8"
    )


# ---------------------------------------------------------------------------
# Material catalogue
# ---------------------------------------------------------------------------


def frame_hex_from_option(option: str, colors: list[dict[str, Any]]) -> str:
    text = (option or "").lower()
    for color in colors:
        tokens = [
            str(color.get("color_name") or "").lower(),
            str(color.get("ral_code") or "").lower(),
            str(color.get("name") or "").lower(),
        ]
        for token in tokens:
            if token and token in text:
                return color["hex"]
    if "glas" in text or "glass" in text:
        return "#D0E8FF"
    if "polycarbonaat" in text:
        return "#EBEBEB"
    return "#383E42"


def build_catalog(conn: sqlite3.Connection) -> dict[str, Any]:
    colors: list[dict[str, Any]] = []
    for row in conn.execute(
        "SELECT id, ral_code, color_name, hex_code FROM frame_colors ORDER BY id"
    ):
        label = f"{row['color_name']} ({row['ral_code']})"
        colors.append(
            {
                "kind": "frame",
                "id": row["id"],
                "name": label,
                "label": label,
                "hex": row["hex_code"],
                "ral_code": row["ral_code"],
                "color_name": row["color_name"],
            }
        )

    roof_panes: list[dict[str, Any]] = []
    for row in conn.execute(
        "SELECT id, material, description, price_per_m2, cost_price_per_m2 "
        "FROM roof_panes ORDER BY id"
    ):
        label = f"{row['description']} ({row['material']})"
        is_glass = "glas" in (row["material"] or "").lower() or "glas" in (
            row["description"] or ""
        ).lower()
        roof_panes.append(
            {
                "kind": "roof",
                "id": row["id"],
                "name": label,
                "label": label,
                "hex": "#D0E8FF" if is_glass else "#EBEBEB",
                "material": row["material"],
                "description": row["description"],
                "price_per_m2": row["price_per_m2"],
                "cost_price_per_m2": row["cost_price_per_m2"],
            }
        )

    side_panes: list[dict[str, Any]] = []
    for row in conn.execute(
        "SELECT id, material, description, frame_color_option, price_per_m2, "
        "cost_price_per_m2 FROM side_panes ORDER BY id"
    ):
        label = (
            f"{row['material']} - {row['description']} "
            f"[{row['frame_color_option']}]"
        )
        side_panes.append(
            {
                "kind": "side",
                "id": row["id"],
                "name": label,
                "label": label,
                "hex": frame_hex_from_option(row["frame_color_option"], colors),
                "material": row["material"],
                "description": row["description"],
                "frame_color_option": row["frame_color_option"],
                "price_per_m2": row["price_per_m2"],
                "cost_price_per_m2": row["cost_price_per_m2"],
            }
        )

    top_side_options = list(roof_panes)
    for color in colors:
        top_side_options.append(
            {
                "kind": "frame_solid",
                "id": color["id"],
                "name": f"Panel - Solid {color['label']}",
                "label": f"Panel - Solid {color['label']}",
                "hex": color["hex"],
                "ral_code": color["ral_code"],
                "color_name": color["color_name"],
            }
        )

    accessories: list[dict[str, Any]] = []
    for row in conn.execute(
        "SELECT id, item_name, unit, price, cost_price FROM accessories ORDER BY id"
    ):
        accessories.append(
            {
                "id": row["id"],
                "name": row["item_name"],
                "unit": row["unit"],
                "price": row["price"],
                "cost_price": row["cost_price"],
            }
        )

    base_frames = [
        dict(row)
        for row in conn.execute(
            "SELECT id, prepared_for, width_cm, depth_cm, price_ex_btw, "
            "cost_price FROM base_frames ORDER BY prepared_for, width_cm, depth_cm"
        )
    ]

    return {
        "frame_colors": colors,
        "roof_panes": roof_panes,
        "side_panes": side_panes,
        "top_side_panes": top_side_options,
        "accessories": accessories,
        "base_frames": base_frames,
    }


def material_by_kind(
    catalog: dict[str, Any], kind: str, material_id: Any
) -> dict[str, Any] | None:
    try:
        material_id = int(material_id)
    except (TypeError, ValueError):
        return None

    if kind == "frame":
        source = catalog["frame_colors"]
    elif kind == "roof":
        source = catalog["roof_panes"]
    elif kind == "side":
        source = catalog["side_panes"]
    elif kind == "frame_solid":
        for color in catalog["frame_colors"]:
            if color["id"] == material_id:
                return {
                    **color,
                    "kind": "frame_solid",
                    "name": f"Panel - Solid {color['label']}",
                    "label": f"Panel - Solid {color['label']}",
                }
        return None
    else:
        return None

    for item in source:
        if item["id"] == material_id:
            return dict(item)
    return None


def default_material(catalog: dict[str, Any], key: str) -> dict[str, Any]:
    kind = DEFAULT_KINDS[key]
    if kind == "frame":
        source = catalog["frame_colors"]
    elif kind == "roof":
        source = catalog["roof_panes"]
    else:
        source = catalog["side_panes"]
    if not source:
        return {"kind": kind, "id": None, "name": "None", "label": "None", "hex": "#383E42"}
    return dict(source[0])


def default_config(catalog: dict[str, Any]) -> dict[str, Any]:
    materials = {key: default_material(catalog, key) for key in DEFAULT_KINDS}
    return {
        "dimensions": {"width": 306.0, "height": 200.0, "depth": 206.0},
        "elements": {
            "backpoles": False,
            "left_pane": False,
            "right_pane": False,
            "front_panel_left": False,
            "front_panel_right": False,
            "front_pane_no_pole": False,
        },
        "materials": materials,
        "accessories": {},
        "discount": 0.0,
        "show_cost_prices": False,
    }


def normalize_material(
    catalog: dict[str, Any], key: str, raw: Any
) -> dict[str, Any]:
    if not isinstance(raw, dict):
        return default_material(catalog, key)

    kind = str(raw.get("kind") or DEFAULT_KINDS[key])
    material_id = raw.get("id", raw.get("material_id"))
    material = material_by_kind(catalog, kind, material_id)

    if material is None:
        material = default_material(catalog, key)

    # The top side pane may be either a roof pane or a solid coloured panel.
    if key == "top_side_pane" and material.get("kind") == "frame":
        color = dict(material)
        material = {
            **color,
            "kind": "frame_solid",
            "name": f"Panel - Solid {color['label']}",
            "label": f"Panel - Solid {color['label']}",
        }

    return material


def normalize_config(raw: Any, catalog: dict[str, Any]) -> dict[str, Any]:
    raw = raw if isinstance(raw, dict) else {}
    defaults = default_config(catalog)

    dimensions_raw = raw.get("dimensions") if isinstance(raw.get("dimensions"), dict) else {}

    def limit_dimension(name: str, fallback: float) -> float:
        low, high = DIMENSION_LIMITS[name]
        return min(high, max(low, to_float(dimensions_raw.get(name), fallback)))

    width = limit_dimension("width", 306.0)
    height = limit_dimension("height", 200.0)
    depth = limit_dimension("depth", 206.0)

    elements_raw = raw.get("elements") if isinstance(raw.get("elements"), dict) else {}
    elements = {
        key: bool(elements_raw.get(key, defaults["elements"][key]))
        for key in defaults["elements"]
    }

    # A front panel with no poles is only possible for widths below 4 m.
    if width >= 400.0:
        elements["front_pane_no_pole"] = False
    if elements["front_pane_no_pole"]:
        elements["front_panel_left"] = False
        elements["front_panel_right"] = False
    if elements["front_panel_left"] or elements["front_panel_right"]:
        elements["front_pane_no_pole"] = False

    materials_raw = raw.get("materials") if isinstance(raw.get("materials"), dict) else {}
    materials = {
        key: normalize_material(catalog, key, materials_raw.get(key))
        for key in DEFAULT_KINDS
    }
    # Back poles and the middle front pole always follow the main frame colour.
    materials["backpoles"] = dict(materials["terrace"])
    materials["front_pole_mid"] = dict(materials["terrace"])

    accessories_raw = raw.get("accessories") if isinstance(raw.get("accessories"), dict) else {}
    accessories: dict[str, int] = {}
    valid_accessory_ids = {item["id"] for item in catalog["accessories"]}
    for key, value in accessories_raw.items():
        try:
            accessory_id = int(key)
            quantity = to_int(value, 0)
        except (TypeError, ValueError):
            continue
        if accessory_id in valid_accessory_ids and 0 < quantity <= 1000:
            accessories[str(accessory_id)] = quantity

    discount = max(0.0, to_float(raw.get("discount"), 0.0))

    return {
        "dimensions": {
            "width": round(width, 2),
            "height": round(height, 2),
            "depth": round(depth, 2),
        },
        "elements": elements,
        "materials": materials,
        "accessories": accessories,
        "discount": discount,
        "show_cost_prices": bool(raw.get("show_cost_prices", False)),
    }


# ---------------------------------------------------------------------------
# Pricing
# ---------------------------------------------------------------------------


def choose_base_frame(
    conn: sqlite3.Connection, prepared_for: str, width: float, depth: float
) -> sqlite3.Row | None:
    row = conn.execute(
        "SELECT * FROM base_frames WHERE prepared_for = ? "
        "ORDER BY ABS(width_cm - ?) + ABS(depth_cm - ?) ASC LIMIT 1",
        (prepared_for, width, depth),
    ).fetchone()
    if row is None:
        row = conn.execute("SELECT * FROM base_frames ORDER BY id LIMIT 1").fetchone()
    return row


def row_for_material(
    conn: sqlite3.Connection, material: dict[str, Any]
) -> sqlite3.Row | None:
    kind = material.get("kind")
    material_id = material.get("id")
    if material_id is None:
        return None
    if kind in ("frame", "frame_solid"):
        return conn.execute(
            "SELECT * FROM frame_colors WHERE id = ?", (material_id,)
        ).fetchone()
    if kind == "roof":
        return conn.execute(
            "SELECT * FROM roof_panes WHERE id = ?", (material_id,)
        ).fetchone()
    if kind == "side":
        return conn.execute(
            "SELECT * FROM side_panes WHERE id = ?", (material_id,)
        ).fetchone()
    return None


def calculate_quote(
    conn: sqlite3.Connection, settings: dict[str, Any], config: dict[str, Any]
) -> dict[str, Any]:
    width = config["dimensions"]["width"]
    height = config["dimensions"]["height"]
    depth = config["dimensions"]["depth"]
    margin = settings["profit_margin"]

    roof_material = config["materials"]["terrace_top"]
    roof_row = row_for_material(conn, roof_material)
    roof_material_name = (roof_material.get("material") or roof_material.get("name") or "")
    roof_description = (
        roof_material.get("description") or roof_material.get("name") or "Dakpaneel"
    )
    is_glass = "glas" in str(roof_material_name).lower() or "glas" in str(
        roof_description
    ).lower()
    prepared_for = "Glas" if is_glass else "Polycarbonaat"

    base_frame = choose_base_frame(conn, prepared_for, width, depth)
    base_cost = float(base_frame["cost_price"] or 0.0) if base_frame else 0.0
    base_sell = base_cost * (1.0 + margin / 100.0)

    items: list[dict[str, Any]] = [
        {
            "key": "base",
            "label": f"Basis frame ({prepared_for}, "
            f"{base_frame['width_cm'] if base_frame else '-'} x "
            f"{base_frame['depth_cm'] if base_frame else '-'} cm)",
            "cost": money(base_cost),
            "sell": money(base_sell),
            "meta": dict(base_frame) if base_frame else {},
        }
    ]

    area_m2 = (width / 100.0) * (depth / 100.0)
    roof_cost_m2 = float(roof_row["cost_price_per_m2"] or 0.0) if roof_row else 0.0
    roof_cost = roof_cost_m2 * area_m2
    roof_sell = (roof_cost_m2 * (1.0 + margin / 100.0)) * area_m2
    items.append(
        {
            "key": "roof",
            "label": f"Dak: {roof_description} ({area_m2:.2f} m2)",
            "cost": money(roof_cost),
            "sell": money(roof_sell),
            "meta": {
                "material": roof_material.get("material"),
                "description": roof_description,
                "area_m2": round(area_m2, 3),
                "cost_price_per_m2": roof_cost_m2,
            },
        }
    )

    panel_labels = {
        "left_pane": "Links paneel",
        "right_pane": "Rechter paneel",
        "front_panel_left": "Voorpaneel links",
        "front_panel_right": "Voorpaneel rechts",
        "front_pane_no_pole": "Voorpaneel (zonder palen)",
    }

    for key in SIDE_KEYS:
        if not config["elements"].get(key):
            continue
        material = config["materials"][key]
        row = row_for_material(conn, material)
        if not row:
            continue
        cost_m2 = float(row["cost_price_per_m2"] or 0.0)
        if key in ("left_pane", "right_pane"):
            pane_area = (height / 100.0) * (depth / 100.0)
        else:
            pane_area = (height / 100.0) * (width / 100.0)
        pane_cost = cost_m2 * pane_area
        pane_sell = (cost_m2 * (1.0 + margin / 100.0)) * pane_area
        items.append(
            {
                "key": key,
                "label": (
                    f"{panel_labels[key]}: {row['description']} "
                    f"[{row['frame_color_option']}] ({pane_area:.2f} m2)"
                ),
                "material_name": material.get("name", ""),
                "cost": money(pane_cost),
                "sell": money(pane_sell),
                "meta": {
                    "material": row["material"],
                    "description": row["description"],
                    "frame_color_option": row["frame_color_option"],
                    "area_m2": round(pane_area, 3),
                    "cost_price_per_m2": cost_m2,
                },
            }
        )

    accessory_rows: list[dict[str, Any]] = []
    if config["accessories"]:
        identifiers = [int(key) for key in config["accessories"]]
        placeholders = ",".join("?" for _ in identifiers)
        rows = conn.execute(
            f"SELECT id, item_name, unit, price, cost_price FROM accessories "
            f"WHERE id IN ({placeholders})",
            identifiers,
        ).fetchall()
        for row in rows:
            quantity = config["accessories"][str(row["id"])]
            unit_cost = float(row["cost_price"] or 0.0)
            unit_sell = unit_cost * (1.0 + margin / 100.0)
            accessory = {
                "id": row["id"],
                "name": row["item_name"],
                "unit": row["unit"],
                "quantity": quantity,
                "unit_cost": money(unit_cost),
                "unit_sell": money(unit_sell),
                "cost": money(unit_cost * quantity),
                "sell": money(unit_sell * quantity),
            }
            accessory_rows.append(accessory)
            items.append(
                {
                    "key": f"accessory_{row['id']}",
                    "label": f"{quantity}x {row['item_name']}",
                    "cost": accessory["cost"],
                    "sell": accessory["sell"],
                    "meta": accessory,
                }
            )

    subtotal_excl_btw = sum(item["sell"] for item in items)
    total_cost = sum(item["cost"] for item in items)
    discount = min(config["discount"], subtotal_excl_btw)
    total_excl_btw = max(0.0, subtotal_excl_btw - discount)
    btw_amount = total_excl_btw * (settings["btw_rate"] / 100.0)
    total_incl_btw = total_excl_btw + btw_amount
    profit_percentage = (
        ((total_excl_btw - total_cost) / total_cost * 100.0) if total_cost > 0 else 0.0
    )

    return {
        "prepared_for": prepared_for,
        "items": items,
        "accessory_rows": accessory_rows,
        "subtotal_excl_btw": money(subtotal_excl_btw),
        "discount": money(discount),
        "total_excl_btw": money(total_excl_btw),
        "btw_rate": settings["btw_rate"],
        "btw_amount": money(btw_amount),
        "total_incl_btw": money(total_incl_btw),
        "total_cost": money(total_cost),
        "profit_percentage": round(profit_percentage, 2),
        "settings": settings,
    }


# ---------------------------------------------------------------------------
# Legacy quote -> configuration
# ---------------------------------------------------------------------------


def fuzzy_pick(
    options: list[dict[str, Any]], text: str, fields: tuple[str, ...]
) -> dict[str, Any] | None:
    text = (text or "").strip().lower()
    if not text or text in {"geen", "none", "n/a"}:
        return None
    for option in options:
        haystack = " ".join(str(option.get(field) or "") for field in fields).lower()
        if text in haystack or haystack in text:
            return option
    for option in options:
        haystack = " ".join(str(option.get(field) or "") for field in fields).lower()
        if any(part and part in haystack for part in text.split() if len(part) > 3):
            return option
    return None


def legacy_config(
    conn: sqlite3.Connection, quote: sqlite3.Row, catalog: dict[str, Any]
) -> dict[str, Any]:
    config = default_config(catalog)

    config["dimensions"] = {
        "width": float(quote["frame_width_cm"] or 306),
        "height": 200.0,
        "depth": float(quote["frame_depth_cm"] or 206),
    }
    config["discount"] = float(quote["discount_amount"] or 0.0)

    frame = fuzzy_pick(
        catalog["frame_colors"],
        str(quote["frame_color"] or ""),
        ("label", "name", "ral_code", "color_name"),
    )
    if frame:
        config["materials"]["terrace"] = dict(frame)

    roof = fuzzy_pick(
        catalog["roof_panes"],
        str(quote["pane_description"] or ""),
        ("description", "material", "label"),
    )
    if roof is None:
        roof = fuzzy_pick(
            catalog["roof_panes"],
            str(quote["pane_material"] or ""),
            ("material",),
        )
    if roof:
        config["materials"]["terrace_top"] = dict(roof)
        config["materials"]["top_side_pane"] = dict(roof)

    for key, column in (
        ("left_pane", "left_panel_type"),
        ("right_pane", "right_panel_type"),
    ):
        panel = fuzzy_pick(
            catalog["side_panes"],
            str(quote[column] or ""),
            ("description", "frame_color_option", "label"),
        )
        if panel:
            config["materials"][key] = dict(panel)
            config["elements"][key] = True

    for key in ("left_pane", "right_pane", "front_panel_left", "front_panel_right"):
        if not config["elements"].get(key) and key in ("front_panel_left", "front_panel_right"):
            config["materials"][key] = dict(config["materials"]["left_pane"])

    config["elements"]["backpoles"] = bool(quote["backpoles"])

    accessories_text = str(quote["accessories_data"] or "")
    if accessories_text and accessories_text.lower() != "geen accessoires":
        for quantity_text, name in re.findall(
            r"(\d+)x\s+(.+?)\s+\(Inkoop:", accessories_text
        ):
            accessory = fuzzy_pick(
                catalog["accessories"], name, ("name",)
            )
            if accessory:
                config["accessories"][str(accessory["id"])] = int(quantity_text)

    return normalize_config(config, catalog)


# ---------------------------------------------------------------------------
# Quote persistence
# ---------------------------------------------------------------------------


QUOTE_COLUMNS = (
    "client_name",
    "address",
    "phone_number",
    "email",
    "frame_type",
    "frame_width_cm",
    "frame_depth_cm",
    "frame_color",
    "frame_buy_price",
    "frame_sell_price",
    "pane_description",
    "pane_material",
    "pane_buy_price",
    "pane_sell_price",
    "left_panel_type",
    "left_panel_buy_price",
    "left_panel_sell_price",
    "right_panel_type",
    "right_panel_buy_price",
    "right_panel_sell_price",
    "backpoles",
    "backpoles_buy_price",
    "backpoles_sell_price",
    "accessories_data",
    "accessories_buy_price",
    "accessories_sell_price",
    "subtotal_sell_price",
    "discount_amount",
    "total_buy_price",
    "total_sell_price",
    "profit_percentage",
    "btw_price",
    "config_json",
    "snapshot_path",
)


def build_quote_values(
    config: dict[str, Any],
    calc: dict[str, Any],
    client: dict[str, Any],
    snapshot_path: str | None = None,
) -> dict[str, Any]:
    items = {item["key"]: item for item in calc["items"]}
    base = items.get("base", {"cost": 0.0, "sell": 0.0, "meta": {}})
    roof = items.get("roof", {"cost": 0.0, "sell": 0.0, "meta": {}})
    left = items.get("left_pane")
    right = items.get("right_pane")

    accessories = calc["accessory_rows"]
    accessory_data = (
        " | ".join(
            f"{row['quantity']}x {row['name']} (Inkoop: EUR {row['unit_cost']:.2f}, "
            f"Verkoop: EUR {row['unit_sell']:.2f})"
            for row in accessories
        )
        if accessories
        else "Geen accessoires"
    )

    return {
        "client_name": client.get("name", "").strip(),
        "address": client.get("address", "").strip(),
        "phone_number": client.get("phone", "").strip(),
        "email": client.get("email", "").strip(),
        "frame_type": calc["prepared_for"],
        "frame_width_cm": int(round(config["dimensions"]["width"])),
        "frame_depth_cm": int(round(config["dimensions"]["depth"])),
        "frame_color": config["materials"]["terrace"].get("name", ""),
        "frame_buy_price": base["cost"],
        "frame_sell_price": base["sell"],
        "pane_description": roof["meta"].get("description", ""),
        "pane_material": roof["meta"].get("material", ""),
        "pane_buy_price": roof["cost"],
        "pane_sell_price": roof["sell"],
        "left_panel_type": left["material_name"] if left else "Geen",
        "left_panel_buy_price": left["cost"] if left else 0.0,
        "left_panel_sell_price": left["sell"] if left else 0.0,
        "right_panel_type": right["material_name"] if right else "Geen",
        "right_panel_buy_price": right["cost"] if right else 0.0,
        "right_panel_sell_price": right["sell"] if right else 0.0,
        "backpoles": 1 if config["elements"].get("backpoles") else 0,
        "backpoles_buy_price": 0.0,
        "backpoles_sell_price": 0.0,
        "accessories_data": accessory_data,
        "accessories_buy_price": money(sum(row["cost"] for row in accessories)),
        "accessories_sell_price": money(sum(row["sell"] for row in accessories)),
        "subtotal_sell_price": calc["subtotal_excl_btw"],
        "discount_amount": calc["discount"],
        "total_buy_price": calc["total_cost"],
        "total_sell_price": calc["total_excl_btw"],
        "profit_percentage": calc["profit_percentage"],
        "btw_price": calc["btw_amount"],
        "config_json": json.dumps(config, ensure_ascii=False),
        "snapshot_path": snapshot_path,
    }


def insert_quote(conn: sqlite3.Connection, values: dict[str, Any]) -> int:
    columns = list(QUOTE_COLUMNS)
    sql = (
        f"INSERT INTO quotes ({', '.join(columns)}) "
        f"VALUES ({', '.join('?' for _ in columns)})"
    )
    cursor = conn.execute(sql, [values.get(column) for column in columns])
    conn.commit()
    return int(cursor.lastrowid)


def update_quote_record(
    conn: sqlite3.Connection, quote_id: int, values: dict[str, Any]
) -> None:
    columns = [column for column in QUOTE_COLUMNS if column != "snapshot_path"]
    assignments = ", ".join(f"{column} = ?" for column in columns)
    conn.execute(
        f"UPDATE quotes SET {assignments} WHERE id = ?",
        [values.get(column) for column in columns] + [quote_id],
    )
    if values.get("snapshot_path") is not None:
        conn.execute(
            "UPDATE quotes SET snapshot_path = ? WHERE id = ?",
            (values["snapshot_path"], quote_id),
        )
    conn.commit()


# ---------------------------------------------------------------------------
# Images and exports
# ---------------------------------------------------------------------------


def decode_image_data(data: Any) -> bytes | None:
    if not isinstance(data, str) or not data.startswith("data:image/"):
        return None
    header, _, encoded = data.partition(",")
    if not encoded:
        return None
    try:
        binary = base64.b64decode(encoded, validate=False)
    except (ValueError, TypeError):
        return None
    if not binary or len(binary) > MAX_IMAGE_BYTES:
        return None
    return binary


def save_snapshot(image_bytes: bytes, quote_id: int | None = None) -> str:
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    identifier = quote_id if quote_id is not None else "draft"
    filename = f"quote_{identifier}_{int(time.time())}.png"
    path = SNAPSHOT_DIR / filename
    path.write_bytes(image_bytes)
    return str(path.relative_to(BASE_DIR))


def resolve_snapshot(quote: sqlite3.Row) -> Path | None:
    raw = quote["snapshot_path"] if "snapshot_path" in quote.keys() else None
    if not raw:
        return None
    path = Path(raw)
    if not path.is_absolute():
        path = BASE_DIR / path
    return path if path.exists() else None


def export_goods_lines(
    config: dict[str, Any], calc: dict[str, Any]
) -> list[str]:
    width = config["dimensions"]["width"]
    height = config["dimensions"]["height"]
    depth = config["dimensions"]["depth"]
    lines = [
        f"Terras overkapping: {width:g} cm breed x {depth:g} cm diep x {height:g} cm hoog",
        f"Frame: {config['materials']['terrace'].get('name', '-')}",
        f"Dakpaneel: {config['materials']['terrace_top'].get('name', '-')}",
        f"Top side pane: {config['materials']['top_side_pane'].get('name', '-')}",
    ]

    panel_labels = {
        "left_pane": "Links paneel",
        "right_pane": "Rechter paneel",
        "front_panel_left": "Voorpaneel links",
        "front_panel_right": "Voorpaneel rechts",
        "front_pane_no_pole": "Voorpaneel (zonder palen)",
    }
    for key in SIDE_KEYS:
        if config["elements"].get(key):
            lines.append(
                f"{panel_labels[key]}: {config['materials'][key].get('name', '-')}"
            )

    if config["elements"].get("backpoles"):
        lines.append("Achterpalen: Ja")

    for accessory in calc["accessory_rows"]:
        lines.append(
            f"Accessoire: {accessory['quantity']}x {accessory['name']} - "
            f"EUR {accessory['sell']:.2f}"
        )

    lines.extend(
        [
            f"Prijs excl. BTW: EUR {calc['subtotal_excl_btw']:.2f}",
            f"Korting: EUR {calc['discount']:.2f}",
            f"BTW ({calc['btw_rate']:g}%): EUR {calc['btw_amount']:.2f}",
            f"Totaal incl. BTW: EUR {calc['total_incl_btw']:.2f}",
        ]
    )
    return lines


def default_word_document(
    client: dict[str, Any],
    config: dict[str, Any],
    calc: dict[str, Any],
    image_bytes: bytes | None,
) -> io.BytesIO:
    from docx import Document
    from docx.shared import Inches

    document = Document()
    document.add_heading("Terras Overkapping Offerte", 0)

    if image_bytes:
        document.add_picture(io.BytesIO(image_bytes), width=Inches(6.0))

    document.add_heading("Klantgegevens", level=1)
    client_table = document.add_table(rows=4, cols=2)
    client_table.style = "Table Grid"
    for row, (label, value) in zip(
        client_table.rows,
        (
            ("Naam", client.get("name", "")),
            ("Adres", client.get("address", "")),
            ("Telefoon", client.get("phone", "")),
            ("E-mail", client.get("email", "")),
        ),
    ):
        row.cells[0].text = label
        row.cells[1].text = value or "-"

    document.add_heading("Configuratie", level=1)
    for line in export_goods_lines(config, calc):
        if line.startswith(("Prijs", "Korting", "BTW", "Totaal")):
            continue
        document.add_paragraph(line, style="List Bullet")

    document.add_heading("Prijsopgave (excl. BTW)", level=1)
    table = document.add_table(rows=1, cols=2)
    table.style = "Table Grid"
    headers = table.rows[0].cells
    headers[0].text = "Omschrijving"
    headers[1].text = "Verkoopprijs"
    for item in calc["items"]:
        cells = table.add_row().cells
        cells[0].text = item["label"]
        cells[1].text = f"EUR {item['sell']:.2f}"

    document.add_paragraph()
    totals = [
        ("Subtotaal excl. BTW", calc["subtotal_excl_btw"]),
        ("Korting", calc["discount"]),
        ("Totaal excl. BTW", calc["total_excl_btw"]),
        (f"BTW ({calc['btw_rate']:g}%)", calc["btw_amount"]),
        ("Totaal incl. BTW", calc["total_incl_btw"]),
    ]
    for label, value in totals:
        paragraph = document.add_paragraph()
        run = paragraph.add_run(f"{label}: ")
        run.bold = True
        paragraph.add_run(f"EUR {value:.2f}")

    output = io.BytesIO()
    document.save(output)
    output.seek(0)
    return output


def template_word_document(
    template_path: Path,
    client: dict[str, Any],
    config: dict[str, Any],
    calc: dict[str, Any],
    image_bytes: bytes | None,
) -> io.BytesIO:
    import docx
    from docx.shared import Inches

    document = docx.Document(str(template_path))
    replacements = {
        "[name]": client.get("name", ""),
        "[address]": client.get("address", ""),
        "[phone]": client.get("phone", ""),
        "[email]": client.get("email", ""),
    }

    def replace_text(paragraph) -> None:
        for key, value in replacements.items():
            if key in paragraph.text:
                paragraph.text = paragraph.text.replace(key, value)

    def paragraphs_in_document():
        for paragraph in document.paragraphs:
            yield paragraph
        for table in document.tables:
            for row in table.rows:
                for cell in row.cells:
                    for paragraph in cell.paragraphs:
                        yield paragraph

    for paragraph in paragraphs_in_document():
        replace_text(paragraph)

    goods_lines = export_goods_lines(config, calc)

    for paragraph in list(paragraphs_in_document()):
        if "[image]" in paragraph.text:
            paragraph.text = paragraph.text.replace("[image]", "")
            if image_bytes:
                paragraph.add_run().add_picture(
                    io.BytesIO(image_bytes), width=Inches(5.5)
                )
        if "[goods]" in paragraph.text:
            paragraph.text = paragraph.text.replace("[goods]", "")
            for line in reversed(goods_lines):
                paragraph.insert_paragraph_before(line)

    output = io.BytesIO()
    document.save(output)
    output.seek(0)
    return output


def build_word_export(
    settings: dict[str, Any],
    client: dict[str, Any],
    config: dict[str, Any],
    calc: dict[str, Any],
    image_bytes: bytes | None,
) -> io.BytesIO:
    template = Path(settings.get("word_template_path") or "").expanduser()
    if template.is_file() and template.suffix.lower() == ".docx":
        try:
            return template_word_document(template, client, config, calc, image_bytes)
        except Exception:
            # A broken template should never block the export.
            pass
    return default_word_document(client, config, calc, image_bytes)


def _pdf_text(value: str) -> str:
    return str(value).encode("latin-1", "replace").decode("latin-1")


def build_pdf_export(
    client: dict[str, Any],
    config: dict[str, Any],
    calc: dict[str, Any],
    image_bytes: bytes | None,
) -> bytes:
    from fpdf import FPDF

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 17)
    pdf.cell(0, 10, "TERRAS OVERKAPPING OFFERTE", new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 6, "Offerte & project specificatie", new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(4)

    if image_bytes:
        temporary = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
        try:
            temporary.write(image_bytes)
            temporary.close()
            pdf.image(temporary.name, x=20, w=170)
            pdf.ln(4)
        finally:
            try:
                os.unlink(temporary.name)
            except OSError:
                pass

    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Klantgegevens", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    for label, value in (
        ("Naam", client.get("name", "")),
        ("Adres", client.get("address", "")),
        ("Telefoon", client.get("phone", "")),
        ("E-mail", client.get("email", "")),
    ):
        pdf.cell(0, 6, _pdf_text(f"{label}: {value or '-'}"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Configuratie", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    for line in export_goods_lines(config, calc):
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(pdf.epw, 5, _pdf_text(line))
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Prijsopgave (excl. BTW)", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    for item in calc["items"]:
        pdf.cell(160, 6, _pdf_text(item["label"]), border=1)
        pdf.cell(30, 6, f"EUR {item['sell']:.2f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    pdf.set_font("Helvetica", "B", 10)
    for label, value in (
        ("Subtotaal excl. BTW", calc["subtotal_excl_btw"]),
        ("Korting", calc["discount"]),
        ("Totaal excl. BTW", calc["total_excl_btw"]),
        (f"BTW ({calc['btw_rate']:g}%)", calc["btw_amount"]),
        ("Totaal incl. BTW", calc["total_incl_btw"]),
    ):
        pdf.cell(155, 7, _pdf_text(label), border=1)
        pdf.cell(35, 7, f"EUR {value:.2f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")

    return bytes(pdf.output())


# ---------------------------------------------------------------------------
# Bootstrap payload
# ---------------------------------------------------------------------------


def quote_summary(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "client_name": row["client_name"],
        "address": row["address"],
        "created_at": row["created_at"],
        "width": row["frame_width_cm"],
        "depth": row["frame_depth_cm"],
        "frame_type": row["frame_type"],
        "frame_color": row["frame_color"],
        "discount": row["discount_amount"],
        "total_excl_btw": row["total_sell_price"],
        "btw": row["btw_price"],
    }


def list_quotes(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT id, client_name, address, created_at, frame_width_cm, "
        "frame_depth_cm, frame_type, frame_color, discount_amount, "
        "total_sell_price, btw_price FROM quotes ORDER BY id DESC"
    ).fetchall()
    return [quote_summary(row) for row in rows]


def bootstrap_payload(conn: sqlite3.Connection) -> dict[str, Any]:
    catalog = build_catalog(conn)
    settings = load_settings()
    return {
        "settings": settings,
        "catalog": catalog,
        "defaults": default_config(catalog),
        "quotes": list_quotes(conn),
        "tables": table_names(conn),
    }


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.route("/")
def index():
    return render_template("index.html")


@app.get("/api/health")
def health():
    return jsonify({"ok": True, "app": "terras", "version": "web-1.0"})


@app.get("/api/bootstrap")
def api_bootstrap():
    conn = connect()
    try:
        return jsonify(bootstrap_payload(conn))
    finally:
        conn.close()


@app.post("/api/quote/calculate")
def api_calculate():
    payload = request.get_json(silent=True) or {}
    conn = connect()
    try:
        catalog = build_catalog(conn)
        config = normalize_config(payload.get("config", payload), catalog)
        calc = calculate_quote(conn, load_settings(), config)
        return jsonify({"config": config, "calculation": calc})
    finally:
        conn.close()


@app.get("/api/quotes")
def api_quotes():
    conn = connect()
    try:
        return jsonify({"quotes": list_quotes(conn)})
    finally:
        conn.close()


@app.get("/api/quotes/<int:quote_id>")
def api_quote(quote_id: int):
    conn = connect()
    try:
        row = conn.execute("SELECT * FROM quotes WHERE id = ?", (quote_id,)).fetchone()
        if row is None:
            return jsonify({"error": "Offerte niet gevonden."}), 404
        catalog = build_catalog(conn)
        config = None
        try:
            if row["config_json"]:
                config = normalize_config(json.loads(row["config_json"]), catalog)
        except (ValueError, TypeError, json.JSONDecodeError):
            config = None
        if config is None:
            config = legacy_config(conn, row, catalog)

        snapshot = resolve_snapshot(row)
        snapshot_url = None
        if snapshot:
            try:
                snapshot_url = f"/snapshots/{snapshot.relative_to(SNAPSHOT_DIR).as_posix()}"
            except ValueError:
                snapshot_url = None
        quote = {key: row[key] for key in row.keys() if key != "config_json"}
        return jsonify(
            {
                "quote": quote,
                "config": config,
                "snapshot_url": snapshot_url,
            }
        )
    finally:
        conn.close()


@app.post("/api/quotes")
def api_save_quote():
    payload = request.get_json(silent=True) or {}
    client = payload.get("client") if isinstance(payload.get("client"), dict) else {}
    client_name = str(client.get("name") or "").strip()
    if not client_name:
        return jsonify({"error": "Klantnaam is verplicht."}), 400

    conn = connect()
    try:
        catalog = build_catalog(conn)
        config = normalize_config(payload.get("config", payload), catalog)
        calc = calculate_quote(conn, load_settings(), config)
        values = build_quote_values(config, calc, client)

        snapshot_path = None
        image_bytes = decode_image_data(payload.get("image_data"))
        quote_id = insert_quote(conn, values)
        if image_bytes:
            snapshot_path = save_snapshot(image_bytes, quote_id)
            conn.execute(
                "UPDATE quotes SET snapshot_path = ? WHERE id = ?",
                (snapshot_path, quote_id),
            )
            conn.commit()

        row = conn.execute("SELECT * FROM quotes WHERE id = ?", (quote_id,)).fetchone()
        return jsonify(
            {
                "id": quote_id,
                "quote": {key: row[key] for key in row.keys() if key != "config_json"},
                "config": config,
                "calculation": calc,
            }
        ), 201
    finally:
        conn.close()


@app.put("/api/quotes/<int:quote_id>")
def api_update_quote(quote_id: int):
    payload = request.get_json(silent=True) or {}
    client = payload.get("client") if isinstance(payload.get("client"), dict) else {}
    client_name = str(client.get("name") or "").strip()
    if not client_name:
        return jsonify({"error": "Klantnaam is verplicht."}), 400

    conn = connect()
    try:
        existing = conn.execute(
            "SELECT * FROM quotes WHERE id = ?", (quote_id,)
        ).fetchone()
        if existing is None:
            return jsonify({"error": "Offerte niet gevonden."}), 404

        catalog = build_catalog(conn)
        config = normalize_config(payload.get("config", payload), catalog)
        calc = calculate_quote(conn, load_settings(), config)

        image_bytes = decode_image_data(payload.get("image_data"))
        previous_snapshot = resolve_snapshot(existing)
        snapshot_path = existing["snapshot_path"] if "snapshot_path" in existing.keys() else None
        if image_bytes:
            snapshot_path = save_snapshot(image_bytes, quote_id)

        values = build_quote_values(config, calc, client, snapshot_path)
        update_quote_record(conn, quote_id, values)

        if image_bytes and previous_snapshot:
            new_snapshot = resolve_snapshot(
                conn.execute("SELECT * FROM quotes WHERE id = ?", (quote_id,)).fetchone()
            )
            if new_snapshot is None or previous_snapshot != new_snapshot:
                try:
                    previous_snapshot.unlink()
                except OSError:
                    pass

        row = conn.execute("SELECT * FROM quotes WHERE id = ?", (quote_id,)).fetchone()
        return jsonify(
            {
                "id": quote_id,
                "quote": {key: row[key] for key in row.keys() if key != "config_json"},
                "config": config,
                "calculation": calc,
            }
        )
    finally:
        conn.close()


@app.delete("/api/quotes/<int:quote_id>")
def api_delete_quote(quote_id: int):
    conn = connect()
    try:
        row = conn.execute(
            "SELECT id, snapshot_path FROM quotes WHERE id = ?", (quote_id,)
        ).fetchone()
        if row is None:
            return jsonify({"error": "Offerte niet gevonden."}), 404
        conn.execute("DELETE FROM quotes WHERE id = ?", (quote_id,))
        conn.commit()
        if row["snapshot_path"]:
            snapshot = resolve_snapshot(row)
            if snapshot:
                try:
                    snapshot.unlink()
                except OSError:
                    pass
        return jsonify({"ok": True})
    finally:
        conn.close()


@app.post("/api/export/<file_format>")
def api_export(file_format: str):
    if file_format not in ("docx", "pdf"):
        return jsonify({"error": "Onbekend exportformaat."}), 400

    payload = request.get_json(silent=True) or {}
    client = payload.get("client") if isinstance(payload.get("client"), dict) else {}
    if not str(client.get("name") or "").strip():
        client["name"] = "Client"

    conn = connect()
    try:
        catalog = build_catalog(conn)
        config = normalize_config(payload.get("config", payload), catalog)
        settings = load_settings()
        calc = calculate_quote(conn, settings, config)

        image_bytes = decode_image_data(payload.get("image_data"))
        quote_id = payload.get("quote_id")
        if image_bytes is None and quote_id:
            try:
                row = conn.execute(
                    "SELECT * FROM quotes WHERE id = ?", (int(quote_id),)
                ).fetchone()
            except (TypeError, ValueError):
                row = None
            if row is not None:
                snapshot = resolve_snapshot(row)
                if snapshot:
                    try:
                        image_bytes = snapshot.read_bytes()
                    except OSError:
                        image_bytes = None

        safe_name = safe_filename(
            str(payload.get("filename") or client.get("name") or "Client")
        )
        filename = f"Offerte_{safe_name}.{file_format}"

        if file_format == "docx":
            try:
                output = build_word_export(
                    settings, client, config, calc, image_bytes
                )
            except ImportError:
                return (
                    jsonify(
                        {
                            "error": "python-docx is niet geinstalleerd. "
                            "Voer `pip install -r requirements.txt` uit."
                        }
                    ),
                    503,
                )
            mimetype = (
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            )
        else:
            try:
                output = io.BytesIO(build_pdf_export(client, config, calc, image_bytes))
            except ImportError:
                return (
                    jsonify(
                        {
                            "error": "fpdf2 is niet geinstalleerd. "
                            "Voer `pip install -r requirements.txt` uit."
                        }
                    ),
                    503,
                )
            mimetype = "application/pdf"

        # Optional local copy for users who configured a save folder.
        save_directory_setting = str(
            settings.get("word_save_directory") or ""
        ).strip()
        if save_directory_setting:
            save_directory = Path(save_directory_setting).expanduser()
            if save_directory.is_dir():
                try:
                    (save_directory / filename).write_bytes(output.getvalue())
                except OSError:
                    pass

        output.seek(0)
        return send_file(
            output,
            mimetype=mimetype,
            as_attachment=True,
            download_name=filename,
        )
    finally:
        conn.close()


@app.get("/api/settings")
def api_settings():
    return jsonify({"settings": load_settings()})


@app.post("/api/settings")
def api_save_settings():
    payload = request.get_json(silent=True) or {}
    current = load_settings()
    updated = {
        "btw_rate": max(0.0, to_float(payload.get("btw_rate"), current["btw_rate"])),
        "profit_margin": max(
            0.0, to_float(payload.get("profit_margin"), current["profit_margin"])
        ),
        "word_template_path": str(
            payload.get("word_template_path", current["word_template_path"]) or ""
        ).strip(),
        "word_save_directory": str(
            payload.get("word_save_directory", current["word_save_directory"]) or ""
        ).strip(),
    }
    save_settings(updated)
    return jsonify({"settings": updated})


# ---------------------------------------------------------------------------
# Generic database manager
# ---------------------------------------------------------------------------


@app.get("/api/db/tables")
def api_db_tables():
    conn = connect()
    try:
        return jsonify({"tables": table_names(conn)})
    finally:
        conn.close()


@app.get("/api/db/<table>")
def api_db_rows(table: str):
    conn = connect()
    try:
        if not valid_table(conn, table):
            return jsonify({"error": "Onbekende tabel."}), 404
        columns = table_columns(conn, table)
        order = "id" if any(column["pk"] for column in columns) else ""
        rows = conn.execute(
            f'SELECT * FROM "{table}"' + (f" ORDER BY {order}" if order else "")
        ).fetchall()
        return jsonify(
            {
                "table": table,
                "columns": columns,
                "rows": [dict(row) for row in rows],
                "total": len(rows),
            }
        )
    finally:
        conn.close()


@app.post("/api/db/<table>")
def api_db_create(table: str):
    payload = request.get_json(silent=True) or {}
    fields = payload.get("fields") if isinstance(payload.get("fields"), dict) else {}
    conn = connect()
    try:
        if not valid_table(conn, table):
            return jsonify({"error": "Onbekende tabel."}), 404
        columns = table_columns(conn, table)
        editable = [column["name"] for column in columns if not column["pk"]]
        values = [fields.get(name) for name in editable]
        placeholders = ", ".join("?" for _ in editable)
        cursor = conn.execute(
            f'INSERT INTO "{table}" ({", ".join(editable)}) VALUES ({placeholders})',
            values,
        )
        conn.commit()
        row = conn.execute(
            f'SELECT * FROM "{table}" WHERE rowid = ?', (cursor.lastrowid,)
        ).fetchone()
        return jsonify({"ok": True, "row": dict(row) if row else None}), 201
    except sqlite3.Error as error:
        conn.rollback()
        return jsonify({"error": str(error)}), 400
    finally:
        conn.close()


@app.put("/api/db/<table>/<int:row_id>")
def api_db_update(table: str, row_id: int):
    payload = request.get_json(silent=True) or {}
    fields = payload.get("fields") if isinstance(payload.get("fields"), dict) else {}
    conn = connect()
    try:
        if not valid_table(conn, table):
            return jsonify({"error": "Onbekende tabel."}), 404
        columns = table_columns(conn, table)
        editable = [column["name"] for column in columns if not column["pk"]]
        assignments = ", ".join(f'"{name}" = ?' for name in editable)
        cursor = conn.execute(
            f'UPDATE "{table}" SET {assignments} WHERE id = ?',
            [fields.get(name) for name in editable] + [row_id],
        )
        if cursor.rowcount == 0:
            conn.rollback()
            return jsonify({"error": "Record niet gevonden."}), 404
        conn.commit()
        row = conn.execute(
            f'SELECT * FROM "{table}" WHERE id = ?', (row_id,)
        ).fetchone()
        return jsonify({"ok": True, "row": dict(row) if row else None})
    except sqlite3.Error as error:
        conn.rollback()
        return jsonify({"error": str(error)}), 400
    finally:
        conn.close()


@app.delete("/api/db/<table>/<int:row_id>")
def api_db_delete(table: str, row_id: int):
    conn = connect()
    try:
        if not valid_table(conn, table):
            return jsonify({"error": "Onbekende tabel."}), 404
        cursor = conn.execute(f'DELETE FROM "{table}" WHERE id = ?', (row_id,))
        if cursor.rowcount == 0:
            conn.rollback()
            return jsonify({"error": "Record niet gevonden."}), 404
        conn.commit()
        return jsonify({"ok": True})
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Static files
# ---------------------------------------------------------------------------


@app.get("/assets/models/<path:filename>")
def model_asset(filename: str):
    return send_from_directory(BASE_DIR / "assets" / "models", filename, max_age=3600)


@app.get("/snapshots/<path:filename>")
def snapshot_asset(filename: str):
    return send_from_directory(SNAPSHOT_DIR, filename, max_age=0)


@app.errorhandler(413)
def payload_too_large(_error):
    return jsonify({"error": "Afbeelding of verzoek is te groot."}), 413


@app.errorhandler(404)
def not_found(_error):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Niet gevonden."}), 404
    return render_template("index.html"), 404


init_database()


if __name__ == "__main__":
    app.run(
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "5000")),
        debug=os.environ.get("FLASK_DEBUG", "0") == "1",
    )
