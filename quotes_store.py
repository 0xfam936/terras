from __future__ import annotations

import json
import re
from typing import Any

from db_store import connect, money
from pricing import build_catalog, default_config, normalize_config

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
        "backpoles_buy_price": (items.get("backpoles") or {}).get("cost", 0.0),
        "backpoles_sell_price": (items.get("backpoles") or {}).get("sell", 0.0),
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


def quote_summary(row) -> dict[str, Any]:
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


def list_quotes(conn) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT id, client_name, address, created_at, frame_width_cm, "
        "frame_depth_cm, frame_type, frame_color, discount_amount, "
        "total_sell_price, btw_price FROM quotes ORDER BY id DESC"
    ).fetchall()
    return [quote_summary(row) for row in rows]


