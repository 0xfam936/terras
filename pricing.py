from __future__ import annotations

import json
import re
from typing import Any

from db_store import DEFAULT_KINDS, DIMENSION_LIMITS, SIDE_KEYS, connect, load_settings, money, to_float, to_int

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
        if not str(row["material"] or "").strip() or not str(row["description"] or "").strip():
            continue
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
        if not str(row["material"] or "").strip() or not str(row["description"] or "").strip():
            continue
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


def _sell(cost: float, margin: float) -> float:
    return cost * (1.0 + margin / 100.0)


def calculate_quote(
    conn: sqlite3.Connection, settings: dict[str, Any], config: dict[str, Any]
) -> dict[str, Any]:
    """Calculate a quote using real dimensions (width x depth x height).

    Pricing model (all cost prices excl. BTW, configurable in settings):
      - Frame/structure: fixed base + per-m2 footprint + height surcharge above 200cm
      - Back poles: per pole (2 when enabled), scaled by height
      - Front middle pole: per pole (1 when width >= 400cm), scaled by height
      - Roof/side panels: per m2 (area derived from width/depth/height) + material cost/m2
      - Accessories: unit cost x quantity
    Sell price = cost * (1 + profit_margin%). VAT is applied on the discounted total.
    """
    width = float(config["dimensions"]["width"])
    height = float(config["dimensions"]["height"])
    depth = float(config["dimensions"]["depth"])
    margin = float(settings["profit_margin"])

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

    area_m2 = (width / 100.0) * (depth / 100.0)
    height_factor = height / 200.0  # 200cm is the reference height
    height_extra_cm = max(0.0, height - 200.0)

    items: list[dict[str, Any]] = []

    # 1) Aluminium frame / structure (dimension-based).
    frame_base = float(settings.get("frame_base_cost", 0.0))
    frame_area_cost = float(settings.get("frame_cost_per_m2", 0.0)) * area_m2
    frame_height_cost = float(settings.get("frame_height_surcharge_per_cm", 0.0)) * height_extra_cm
    base_cost = frame_base + frame_area_cost + frame_height_cost
    items.append(
        {
            "key": "base",
            "label": (
                f"Aluminium frame {width:g} x {depth:g} cm, hoogte {height:g} cm "
                f"({area_m2:.2f} m2)"
            ),
            "cost": money(base_cost),
            "sell": money(_sell(base_cost, margin)),
            "meta": {
                "prepared_for": prepared_for,
                "area_m2": round(area_m2, 3),
                "height_cm": height,
                "base_cost": frame_base,
                "area_cost": money(frame_area_cost),
                "height_cost": money(frame_height_cost),
            },
        }
    )

    # 2) Roof panel (area = width x depth).
    roof_cost_m2 = float(roof_row["cost_price_per_m2"] or 0.0) if roof_row else 0.0
    roof_cost = roof_cost_m2 * area_m2
    items.append(
        {
            "key": "roof",
            "label": f"Dak: {roof_description} ({area_m2:.2f} m2)",
            "cost": money(roof_cost),
            "sell": money(_sell(roof_cost, margin)),
            "meta": {
                "material": roof_material.get("material"),
                "description": roof_description,
                "area_m2": round(area_m2, 3),
                "cost_price_per_m2": roof_cost_m2,
            },
        }
    )

    # 3) Side/front panels (area derived from dimensions).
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
        items.append(
            {
                "key": key,
                "label": (
                    f"{panel_labels[key]}: {row['description']} "
                    f"[{row['frame_color_option']}] ({pane_area:.2f} m2)"
                ),
                "material_name": material.get("name", ""),
                "cost": money(pane_cost),
                "sell": money(_sell(pane_cost, margin)),
                "meta": {
                    "material": row["material"],
                    "description": row["description"],
                    "frame_color_option": row["frame_color_option"],
                    "area_m2": round(pane_area, 3),
                    "cost_price_per_m2": cost_m2,
                },
            }
        )

    # 4) Structure extras: back poles and automatic front middle pole.
    if config["elements"].get("backpoles"):
        pole_unit = float(settings.get("back_pole_cost_each", 0.0)) * height_factor
        quantity = 2
        pole_cost = pole_unit * quantity
        items.append(
            {
                "key": "backpoles",
                "label": f"Achterpalen ({quantity} stuks, hoogte {height:g} cm)",
                "cost": money(pole_cost),
                "sell": money(_sell(pole_cost, margin)),
                "meta": {"quantity": quantity, "unit_cost": money(pole_unit), "height_cm": height},
            }
        )

    if width >= 400.0:
        pole_unit = float(settings.get("front_pole_cost_each", 0.0)) * height_factor
        quantity = 1
        pole_cost = pole_unit * quantity
        items.append(
            {
                "key": "front_pole_mid",
                "label": f"Middenpaal voorzijde ({quantity} stuk, breedte >= 400 cm)",
                "cost": money(pole_cost),
                "sell": money(_sell(pole_cost, margin)),
                "meta": {"quantity": quantity, "unit_cost": money(pole_unit), "height_cm": height},
            }
        )

    # 5) Accessories.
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
            unit_sell = _sell(unit_cost, margin)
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
    discount = min(float(config.get("discount", 0.0)), subtotal_excl_btw)
    total_excl_btw = max(0.0, subtotal_excl_btw - discount)
    btw_amount = total_excl_btw * (float(settings["btw_rate"]) / 100.0)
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
        "dimensions": {"width": width, "height": height, "depth": depth, "area_m2": round(area_m2, 3)},
    }




def quote_payload(conn, config: dict[str, Any], settings: dict[str, Any] | None = None) -> dict[str, Any]:
    settings = settings or load_settings()
    catalog = build_catalog(conn)
    normalized = normalize_config(config, catalog)
    calc = calculate_quote(conn, settings, normalized)
    return {"config": normalized, "calculation": calc, "settings": settings}
