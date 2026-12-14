from __future__ import annotations

import base64
import io
import os
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from db_store import BASE_DIR, EXPORT_DIR, MAX_IMAGE_BYTES, SNAPSHOT_DIR, SIDE_KEYS

try:
    from PIL import ImageFont
except ImportError:  # Pillow is optional; exports still work without the drawing.
    ImageFont = None


# ---------------------------------------------------------------------------
# Helpers shared by Word, PDF and the generated 2D presentation
# ---------------------------------------------------------------------------


def euro(value: Any) -> str:
    """Dutch euro formatting: € 1.234,56."""
    number = float(value or 0.0)
    return "€ " + f"{number:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _plain_number(value: Any, digits: int = 0) -> str:
    number = float(value or 0.0)
    text = f"{number:,.{digits}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return text.split(",")[0] if digits == 0 else text


def decode_image_data(data: Any) -> bytes | None:
    if not isinstance(data, str) or not data.startswith("data:image/"):
        return None
    _, _, encoded = data.partition(",")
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


def resolve_snapshot(quote) -> Path | None:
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
        f"Terrasoverkapping: {_plain_number(width)} cm breed × "
        f"{_plain_number(depth)} cm diep × {_plain_number(height)} cm hoog",
        f"Framekleur: {config['materials']['terrace'].get('name', '-')}",
        f"Dakpaneel: {config['materials']['terrace_top'].get('name', '-')}",
        f"Bovenste zijpaneel: {config['materials']['top_side_pane'].get('name', '-')}",
    ]

    panel_labels = {
        "left_pane": "Linkerpaneel",
        "right_pane": "Rechterpaneel",
        "front_panel_left": "Voorpaneel links",
        "front_panel_right": "Voorpaneel rechts",
        "front_pane_no_pole": "Voorpaneel (zonder middenpaal)",
    }
    for key in SIDE_KEYS:
        if config["elements"].get(key):
            lines.append(
                f"{panel_labels[key]}: {config['materials'][key].get('name', '-')}"
            )

    if config["elements"].get("backpoles"):
        lines.append("Achterpalen: ja (2 stuks)")
    if float(width) >= 400.0:
        lines.append("Middenpaal voorzijde: ja (automatisch bij ≥ 400 cm)")

    for accessory in calc["accessory_rows"]:
        lines.append(
            f"Accessoire: {accessory['quantity']}× {accessory['name']} — "
            f"{euro(accessory['sell'])}"
        )

    lines.extend(
        [
            f"Subtotaal excl. btw: {euro(calc['subtotal_excl_btw'])}",
            f"Korting: {euro(calc['discount'])}",
            f"BTW ({calc['btw_rate']:g}%): {euro(calc['btw_amount'])}",
            f"Totaal incl. btw: {euro(calc['total_incl_btw'])}",
        ]
    )
    return lines


def build_export_context(
    client: dict[str, Any],
    config: dict[str, Any],
    calc: dict[str, Any],
    settings: dict[str, Any],
    quote_number: Any = None,
) -> dict[str, str]:
    now = datetime.now()
    valid_days = int(round(float(settings.get("quote_valid_days", 30) or 30)))
    valid_until = now + timedelta(days=valid_days)
    deposit_percentage = float(settings.get("deposit_percentage", 40) or 0.0)
    deposit_days = int(round(float(settings.get("deposit_days", 14) or 14)))
    payment_days = int(round(float(settings.get("payment_days", 14) or 14)))

    total = float(calc["total_incl_btw"])
    deposit = total * deposit_percentage / 100.0
    remaining = max(0.0, total - deposit)

    number = (
        f"{int(quote_number):05d}"
        if quote_number not in (None, "", 0)
        else f"CONCEPT-{now:%Y%m%d}"
    )

    company_name = str(settings.get("company_name") or "Terras Builder").strip()
    company_address = str(settings.get("company_address") or "").strip()
    company_phone = str(settings.get("company_phone") or "").strip()
    company_email = str(settings.get("company_email") or "").strip()
    iban = str(settings.get("company_iban") or "").strip()
    notes = str(settings.get("quote_notes") or "").strip()

    payment_terms = (
        f"Voorschot: {deposit_percentage:g}% van het totaalbedrag "
        f"({euro(deposit)}), te voldoen binnen {deposit_days} dagen na "
        f"ondertekening van deze offerte. Het restant van {euro(remaining)} "
        f"wordt binnen {payment_days} dagen na levering en factuur betaald."
    )
    if iban:
        payment_terms += (
            f" Betaling uitsluitend op IBAN {iban} op naam van {company_name}, "
            f"onder vermelding van offertenummer {number}."
        )

    dimensions = config["dimensions"]
    area = calc.get("dimensions", {}).get("area_m2", 0.0)
    materials = config["materials"]

    return {
        "[name]": str(client.get("name") or "Client"),
        "[address]": str(client.get("address") or "-"),
        "[phone]": str(client.get("phone") or "-"),
        "[email]": str(client.get("email") or "-"),
        "[quote_number]": number,
        "[date]": now.strftime("%d-%m-%Y"),
        "[valid_until]": valid_until.strftime("%d-%m-%Y"),
        "[company_name]": company_name,
        "[company_address]": company_address or "-",
        "[company_phone]": company_phone or "-",
        "[company_email]": company_email or "-",
        "[iban]": iban or "-",
        "[notes]": notes or "-",
        "[dimensions]": (
            f"{_plain_number(dimensions['width'])} × {_plain_number(dimensions['depth'])} × "
            f"{_plain_number(dimensions['height'])} cm"
        ),
        "[area]": f"{float(area):.2f} m²",
        "[frame_color]": str(materials["terrace"].get("name") or "-"),
        "[roof_pane]": str(materials["terrace_top"].get("name") or "-"),
        "[deposit_percentage]": f"{deposit_percentage:g}%",
        "[deposit_days]": str(deposit_days),
        "[payment_days]": str(payment_days),
        "[deposit_amount]": euro(deposit),
        "[remaining_amount]": euro(remaining),
        "[payment_terms]": payment_terms,
        "[subtotal]": euro(calc["subtotal_excl_btw"]),
        "[discount]": euro(calc["discount"]),
        "[total_excl]": euro(calc["total_excl_btw"]),
        "[btw_amount]": euro(calc["btw_amount"]),
        "[btw_rate]": f"{calc['btw_rate']:g}%",
        "[total_incl]": euro(calc["total_incl_btw"]),
    }


# ---------------------------------------------------------------------------
# Generated 2D axonometric presentation (never a screenshot)
# ---------------------------------------------------------------------------

_FONT_REGULAR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
_FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def _font(size: int, bold: bool = False):
    if ImageFont is None:
        return None
    try:
        return ImageFont.truetype(_FONT_BOLD if bold else _FONT_REGULAR, size)
    except OSError:
        return ImageFont.load_default()


def _rgb(value: Any, fallback: tuple[int, int, int]) -> tuple[int, int, int]:
    text = str(value or "").strip()
    if not text.startswith("#"):
        text = "#" + text
    try:
        if len(text) == 4:
            text = "#" + "".join(char * 2 for char in text[1:])
        return tuple(int(text[index : index + 2], 16) for index in (1, 3, 5))
    except (ValueError, TypeError):
        return fallback


def _mix(
    color: tuple[int, int, int],
    other: tuple[int, int, int],
    ratio: float,
) -> tuple[int, int, int]:
    ratio = max(0.0, min(1.0, ratio))
    return tuple(
        int(round(color[index] * (1 - ratio) + other[index] * ratio))
        for index in range(3)
    )


def _shade(color: tuple[int, int, int], factor: float) -> tuple[int, int, int]:
    target = (255, 255, 255) if factor >= 1 else (0, 0, 0)
    return _mix(color, target, abs(factor - 1.0))


def _clip(text: Any, limit: int = 48) -> str:
    value = str(text or "-")
    return value if len(value) <= limit else value[: limit - 1] + "…"


def build_presentation_image(
    config: dict[str, Any],
    calc: dict[str, Any],
    settings: dict[str, Any] | None = None,
) -> bytes | None:
    """Return a PNG technical sheet: a 2D axonometric view of the terrace."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return None

    settings = settings or {}
    width = float(config["dimensions"]["width"])
    height = float(config["dimensions"]["height"])
    depth = float(config["dimensions"]["depth"])
    materials = config["materials"]
    elements = config["elements"]

    frame_color = _rgb(materials["terrace"].get("hex"), (56, 62, 66))
    roof_color = _rgb(materials["terrace_top"].get("hex"), (208, 232, 255))
    side_color = _rgb(materials["left_pane"].get("hex"), (208, 232, 255))

    canvas = Image.new("RGB", (1600, 1040), "#f5f7f6")
    draw = ImageDraw.Draw(canvas)

    dark = (25, 47, 43)
    soft = (105, 122, 118)
    line = (205, 214, 210)

    # Header.
    draw.rectangle((0, 0, 1600, 90), fill=dark)
    draw.text((46, 22), "TERRASOVERKAPPING", font=_font(28, True), fill=(255, 255, 255))
    draw.text(
        (46, 57),
        "2D-presentatie · axonometrische weergave op basis van de offerte-configuratie",
        font=_font(15),
        fill=(193, 211, 204),
    )
    badge = str(settings.get("company_name") or "Terras Builder")
    draw.text((1600 - 46 - draw.textlength(badge, font=_font(17, True)), 35), badge, font=_font(17, True), fill=(232, 244, 238))

    # Cards.
    draw.rounded_rectangle((44, 116, 994, 968), radius=16, fill=(255, 255, 255), outline=line, width=2)
    draw.rounded_rectangle((1016, 116, 1556, 968), radius=16, fill=(255, 255, 255), outline=line, width=2)
    draw.text((72, 138), "PERSPECTIEF (NIET OP SCHAAL)", font=_font(15, True), fill=dark)

    # Axonometric projection.
    available_width = 860.0
    available_height = 650.0
    scale = min(
        available_width / (width + 0.55 * depth),
        available_height / (height + 0.28 * (width + depth)),
    )
    origin_x = 92 + 0.55 * scale * depth
    origin_y = 880

    vx = (scale, -0.20 * scale)
    vy = (-0.55 * scale, -0.20 * scale)
    vz = (0.0, -scale)

    def point(x: float, y: float, z: float) -> tuple[float, float]:
        return (
            origin_x + x * vx[0] + y * vy[0] + z * vz[0],
            origin_y + x * vx[1] + y * vy[1] + z * vz[1],
        )

    def polygon(points, fill, outline, width_px=2):
        draw.polygon(points, fill=fill)
        draw.line(list(points) + [points[0]], fill=outline, width=width_px, joint="curve")

    # Ground slab.
    ground = [point(0, 0, 0), point(width, 0, 0), point(width, depth, 0), point(0, depth, 0)]
    polygon(ground, (228, 233, 230), (166, 178, 173), 3)

    # Subtle grid on the ground slab.
    for step in range(1, 6):
        fraction = step / 6.0
        draw.line(
            [point(width * fraction, 0, 0), point(width * fraction, depth, 0)],
            fill=(214, 221, 217),
            width=1,
        )
        draw.line(
            [point(0, depth * fraction, 0), point(width, depth * fraction, 0)],
            fill=(214, 221, 217),
            width=1,
        )

    def panel_fill(color: tuple[int, int, int]) -> tuple[int, int, int]:
        return _mix(color, (255, 255, 255), 0.45)

    # Side panes (far to near).
    if elements.get("right_pane"):
        polygon(
            [point(width, 0, 0), point(width, depth, 0), point(width, depth, height), point(width, 0, height)],
            panel_fill(side_color),
            _shade(frame_color, 0.85),
            2,
        )
    if elements.get("left_pane"):
        polygon(
            [point(0, 0, 0), point(0, depth, 0), point(0, depth, height), point(0, 0, height)],
            panel_fill(side_color),
            _shade(frame_color, 0.85),
            2,
        )

    if elements.get("front_pane_no_pole"):
        polygon(
            [point(0, 0, 0), point(width, 0, 0), point(width, 0, height), point(0, 0, height)],
            panel_fill(side_color),
            _shade(frame_color, 0.85),
            2,
        )
    else:
        for key, x_start, x_end in (
            ("front_panel_left", 0.0, width / 2.0),
            ("front_panel_right", width / 2.0, width),
        ):
            if elements.get(key):
                polygon(
                    [point(x_start, 0, 0), point(x_end, 0, 0), point(x_end, 0, height), point(x_start, 0, height)],
                    panel_fill(side_color),
                    _shade(frame_color, 0.85),
                    2,
                )

    # Frame posts.
    post_width = max(5, int(scale * 5))
    for x_coord, y_coord in (
        (0, 0),
        (width, 0),
        (0, depth),
        (width, depth),
    ):
        start, end = point(x_coord, y_coord, 0), point(x_coord, y_coord, height)
        draw.line([start, end], fill=frame_color, width=post_width)
        draw.line(
            [(start[0] + 2, start[1]), (end[0] + 2, end[1])],
            fill=_shade(frame_color, 1.35),
            width=2,
        )

    if elements.get("backpoles"):
        for fraction in (1 / 3.0, 2 / 3.0):
            start, end = point(width * fraction, depth, 0), point(width * fraction, depth, height)
            draw.line([start, end], fill=_shade(frame_color, 0.9), width=max(4, post_width - 2))

    if width >= 400.0:
        start, end = point(width / 2.0, 0, 0), point(width / 2.0, 0, height)
        draw.line([start, end], fill=_shade(frame_color, 0.9), width=max(4, post_width - 2))

    # Roof with light ribs.
    roof = [point(0, 0, height), point(width, 0, height), point(width, depth, height), point(0, depth, height)]
    polygon(roof, _mix(roof_color, (255, 255, 255), 0.18), _shade(frame_color, 0.75), 3)
    rib_step = max(1, int(width / 8.0))
    for x_coord in range(rib_step, int(width), rib_step):
        draw.line(
            [point(x_coord, 0, height), point(x_coord, depth, height)],
            fill=_shade(roof_color, 0.80),
            width=2,
        )

    def dimension(a, b, label, offset, text_shift=(0, 0)):
        start = (a[0] + offset[0], a[1] + offset[1])
        end = (b[0] + offset[0], b[1] + offset[1])
        draw.line([start, end], fill=(43, 84, 74), width=2)
        for endpoint in (start, end):
            draw.ellipse(
                (endpoint[0] - 4, endpoint[1] - 4, endpoint[0] + 4, endpoint[1] + 4),
                fill=(43, 84, 74),
            )
        text_x = (start[0] + end[0]) / 2 + text_shift[0]
        text_y = (start[1] + end[1]) / 2 + text_shift[1]
        font = _font(14, True)
        box = draw.textbbox((0, 0), label, font=font)
        text_width = box[2] - box[0]
        draw.rounded_rectangle(
            (text_x - text_width / 2 - 8, text_y - 12, text_x + text_width / 2 + 8, text_y + 12),
            radius=6,
            fill=(255, 255, 255),
            outline=(205, 214, 210),
        )
        draw.text((text_x - text_width / 2, text_y - 10), label, font=font, fill=dark)

    dimension(point(0, 0, 0), point(width, 0, 0), f"Breedte {_plain_number(width)} cm", (0, 48), (0, 6))
    dimension(point(0, 0, 0), point(0, depth, 0), f"Diepte {_plain_number(depth)} cm", (-46, 24), (-18, 6))
    dimension(point(width, 0, 0), point(width, 0, height), f"Hoogte {_plain_number(height)} cm", (52, 0), (66, -10))

    # Information panel.
    x_info = 1050
    draw.text((x_info, 146), "PROJECTGEGEVENS", font=_font(17, True), fill=dark)
    rows = [
        ("Afmetingen", f"{_plain_number(width)} × {_plain_number(depth)} × {_plain_number(height)} cm"),
        ("Dakoppervlakte", f"{float(calc.get('dimensions', {}).get('area_m2', 0.0)):.2f} m²"),
        ("Framekleur", _clip(materials["terrace"].get("name"), 42)),
        ("Dakpaneel", _clip(materials["terrace_top"].get("name"), 42)),
    ]
    active_panels = [
        label
        for key, label in (
            ("left_pane", "links"),
            ("right_pane", "rechts"),
            ("front_panel_left", "voor links"),
            ("front_panel_right", "voor rechts"),
            ("front_pane_no_pole", "voor zonder paal"),
        )
        if elements.get(key)
    ]
    rows.append(("Zijpanelen", ", ".join(active_panels) if active_panels else "geen"))
    rows.append(("Achterpalen", "ja" if elements.get("backpoles") else "nee"))
    row_y = 184
    for label, value in rows:
        draw.text((x_info, row_y), label, font=_font(13, True), fill=soft)
        draw.text((x_info, row_y + 19), value, font=_font(15), fill=dark)
        row_y += 52
        draw.line((x_info, row_y - 8, 1520, row_y - 8), fill=(238, 241, 240), width=1)

    y_price = row_y + 6
    draw.rounded_rectangle((x_info, y_price, 1520, y_price + 86), radius=10, fill=(236, 244, 239))
    draw.text((x_info + 14, y_price + 12), "TOTAAL INCL. BTW", font=_font(12, True), fill=(75, 105, 94))
    draw.text((x_info + 14, y_price + 36), euro(calc["total_incl_btw"]), font=_font(24, True), fill=dark)

    # Small front elevation.
    y_mini = y_price + 110
    draw.text((x_info, y_mini), "VOOR-AANZICHT", font=_font(12, True), fill=soft)
    mini_left, mini_top, mini_right, mini_bottom = x_info, y_mini + 24, x_info + 220, y_mini + 132
    draw.rectangle((mini_left, mini_top, mini_right, mini_bottom), outline=(185, 196, 191), width=1)
    inner_left, inner_right = mini_left + 12, mini_right - 12
    inner_top, inner_bottom = mini_top + 12, mini_bottom - 12
    draw.polygon(
        [(inner_left, inner_bottom), (inner_right, inner_bottom), (inner_right, inner_top), (inner_left, inner_top)],
        outline=_shade(frame_color, 0.8),
        width=2,
    )
    draw.line((inner_left, inner_bottom, inner_left, inner_top), fill=frame_color, width=5)
    draw.line((inner_right, inner_bottom, inner_right, inner_top), fill=frame_color, width=5)
    if width >= 400:
        draw.line(((inner_left + inner_right) / 2, inner_bottom, (inner_left + inner_right) / 2, inner_top), fill=frame_color, width=4)
    draw.line((inner_left - 6, inner_top, inner_right + 6, inner_top), fill=_shade(roof_color, 0.8), width=8)

    # Small top view.
    draw.text((x_info + 250, y_mini), "BOVENAANZICHT", font=_font(12, True), fill=soft)
    mini2_left, mini2_top, mini2_right, mini2_bottom = x_info + 250, y_mini + 24, 1520, y_mini + 132
    draw.rectangle((mini2_left, mini2_top, mini2_right, mini2_bottom), outline=(185, 196, 191), width=1)
    inset = 12
    draw.polygon(
        [
            (mini2_left + inset, mini2_top + inset),
            (mini2_right - inset, mini2_top + inset),
            (mini2_right - inset, mini2_bottom - inset),
            (mini2_left + inset, mini2_bottom - inset),
        ],
        fill=_mix(roof_color, (255, 255, 255), 0.35),
        outline=_shade(frame_color, 0.8),
    )

    draw.text(
        (72, 934),
        "Gegenereerd uit de offerte-gegevens — geen screenshot. Afbeelding is een schematische 2D-weergave.",
        font=_font(12),
        fill=(132, 145, 140),
    )

    output = io.BytesIO()
    canvas.save(output, format="PNG")
    return output.getvalue()


def presentation_or_fallback(
    config: dict[str, Any],
    calc: dict[str, Any],
    settings: dict[str, Any] | None,
    screenshot: bytes | None = None,
) -> bytes | None:
    """Always prefer the generated presentation; screenshot is legacy only."""
    generated = build_presentation_image(config, calc, settings)
    return generated if generated is not None else None


# ---------------------------------------------------------------------------
# Word export
# ---------------------------------------------------------------------------


def _iter_paragraphs(document):
    def walk_container(container):
        for paragraph in container.paragraphs:
            yield paragraph
        for table in container.tables:
            for row in table.rows:
                for cell in row.cells:
                    yield from walk_container(cell)

    yield from walk_container(document)
    for section in document.sections:
        yield from walk_container(section.header)
        yield from walk_container(section.footer)


def replace_placeholders(document, replacements: dict[str, str]) -> None:
    for paragraph in _iter_paragraphs(document):
        for run in paragraph.runs:
            for key, value in replacements.items():
                if key in run.text:
                    run.text = run.text.replace(key, value)

        current = paragraph.text
        updated = current
        for key, value in replacements.items():
            updated = updated.replace(key, value)
        if updated != current:
            if paragraph.runs:
                paragraph.runs[0].text = updated
                for run in paragraph.runs[1:]:
                    run.text = ""
            else:
                paragraph.text = updated


def _remove_paragraph(paragraph) -> None:
    element = paragraph._element
    parent = element.getparent()
    if parent is not None:
        parent.remove(element)


def _insert_image(document, paragraph, image_bytes: bytes, width_inches: float = 6.2) -> None:
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Inches

    paragraph.text = ""
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.add_run().add_picture(io.BytesIO(image_bytes), width=Inches(width_inches))


def _insert_goods(document, paragraph, lines: list[str]) -> None:
    for line in reversed(lines[:-4]):
        new_paragraph = paragraph.insert_paragraph_before(line, style="List Bullet")
        for run in new_paragraph.runs:
            run.font.size = None
    _remove_paragraph(paragraph)


def _insert_price_table(document, paragraph, calc: dict[str, Any], context: dict[str, str]) -> None:
    table = document.add_table(rows=1, cols=2)
    table.style = "Table Grid"
    headers = table.rows[0].cells
    headers[0].text = "Omschrijving"
    headers[1].text = "Bedrag excl. btw"
    for item in calc["items"]:
        cells = table.add_row().cells
        cells[0].text = str(item["label"])
        cells[1].text = euro(item["sell"])
    for label, value in (
        ("Subtotaal excl. btw", calc["subtotal_excl_btw"]),
        ("Korting", calc["discount"]),
        ("Totaal excl. btw", calc["total_excl_btw"]),
        (f"BTW ({calc['btw_rate']:g}%)", calc["btw_amount"]),
        ("Totaal incl. btw", calc["total_incl_btw"]),
    ):
        cells = table.add_row().cells
        cells[0].text = label
        cells[1].text = euro(value)
    paragraph._p.addprevious(table._tbl)
    _remove_paragraph(paragraph)


def _set_cell_shading(cell, fill: str) -> None:
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    tc_pr = cell._tc.get_or_add_tcPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), fill)
    tc_pr.append(shading)


def _style_signature_table(table) -> None:
    for row in table.rows:
        for cell in row.cells:
            _set_cell_shading(cell, "F5F7F6")
            for paragraph in cell.paragraphs:
                for run in paragraph.runs:
                    run.font.size = None


def _add_signature_block(document, context: dict[str, str]) -> None:
    from docx.shared import Pt

    document.add_heading("Akkoordverklaring en handtekeningen", level=2)
    document.add_paragraph(
        "Door ondertekening verklaart de klant zich akkoord met bovenstaande "
        "offerte, specificatie en betalingsvoorwaarden."
    )
    table = document.add_table(rows=4, cols=2)
    table.style = "Table Grid"
    labels = [
        ("Voor de verkoper", "Voor de klant"),
        (f"{context['[company_name]']}", f"Naam: {context['[name]']}"),
        ("Handtekening:", "Handtekening klant:"),
        ("Datum: ________________", "Datum: ________________"),
    ]
    for row_index, values in enumerate(labels):
        for column_index, value in enumerate(values):
            table.cell(row_index, column_index).text = value
    _style_signature_table(table)
    for row in table.rows:
        for cell in row.cells:
            for paragraph in cell.paragraphs:
                for run in paragraph.runs:
                    run.font.size = Pt(10)


def _add_company_footer(document, context: dict[str, str]) -> None:
    for section in document.sections:
        footer = section.footer.paragraphs[0] if section.footer.paragraphs else section.footer.add_paragraph()
        footer.text = (
            f"{context['[company_name]']} · {context['[company_address]']} · "
            f"{context['[company_phone]']} · {context['[company_email]']}"
        )
        footer.alignment = 1


def default_word_document(
    client: dict[str, Any],
    config: dict[str, Any],
    calc: dict[str, Any],
    settings: dict[str, Any] | None = None,
    quote_number: Any = None,
    image_bytes: bytes | None = None,
) -> io.BytesIO:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Inches, Pt, RGBColor

    settings = settings or {}
    context = build_export_context(client, config, calc, settings, quote_number)
    document = Document()

    section = document.sections[0]
    section.top_margin = Inches(0.7)
    section.bottom_margin = Inches(0.7)
    section.left_margin = Inches(0.8)
    section.right_margin = Inches(0.8)

    normal = document.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10)

    header = section.header.paragraphs[0] if section.header.paragraphs else section.header.add_paragraph()
    header.text = f"{context['[company_name]']}    |    OFFERTE {context['[quote_number]']}"
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    for run in header.runs:
        run.font.size = Pt(9)
        run.font.color.rgb = RGBColor(80, 100, 92)

    title = document.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("OFFERTE TERRASOVERKAPPING")
    run.bold = True
    run.font.size = Pt(22)
    run.font.color.rgb = RGBColor(25, 47, 43)

    meta = document.add_table(rows=2, cols=3)
    meta.style = "Table Grid"
    meta.cell(0, 0).text = f"Offerte nr.: {context['[quote_number]']}"
    meta.cell(0, 1).text = f"Datum: {context['[date]']}"
    meta.cell(0, 2).text = f"Geldig tot: {context['[valid_until]']}"
    meta.cell(1, 0).text = f"Klant: {context['[name]']}"
    meta.cell(1, 1).text = f"Telefoon: {context['[phone]']}"
    meta.cell(1, 2).text = f"E-mail: {context['[email]']}"

    # Seller and client details stay above the presentation image.
    document.add_heading("Offertegegevens", level=1)
    parties = document.add_table(rows=6, cols=2)
    parties.style = "Table Grid"
    party_rows = (
        ("Verkopergegevens", "Klantgegevens"),
        (f"Naam: {context['[company_name]']}", f"Naam: {context['[name]']}"),
        (f"Adres: {context['[company_address]']}", f"Adres: {context['[address]']}"),
        (f"Telefoon: {context['[company_phone]']}", f"Telefoon: {context['[phone]']}"),
        (f"E-mail: {context['[company_email]']}", f"E-mail: {context['[email]']}"),
        (f"IBAN: {context['[iban]']}", f"Offerte nr.: {context['[quote_number]']}"),
    )
    for row_index, values in enumerate(party_rows):
        for column_index, value in enumerate(values):
            cell = parties.cell(row_index, column_index)
            cell.text = value
            _set_cell_shading(cell, "EDF2EF" if row_index == 0 else ("F7F9F8" if column_index == 0 else "FFFFFF"))
            for paragraph in cell.paragraphs:
                for run in paragraph.runs:
                    run.font.size = Pt(9)
                    if row_index == 0:
                        run.bold = True

    document.add_heading("2D-presentatie van de terrasoverkapping", level=1)
    presentation = presentation_or_fallback(config, calc, settings, image_bytes)
    if presentation:
        picture = document.add_paragraph()
        picture.alignment = WD_ALIGN_PARAGRAPH.CENTER
        picture.add_run().add_picture(io.BytesIO(presentation), width=Inches(6.3))
    document.add_paragraph(
        f"Afmetingen: {context['[dimensions]']} · Dakoppervlakte: {context['[area]']}"
    )

    document.add_heading("Specificatie", level=1)
    for line in export_goods_lines(config, calc)[:-4]:
        document.add_paragraph(line, style="List Bullet")

    document.add_heading("Prijsopgave", level=1)
    price_table = document.add_table(rows=1, cols=2)
    price_table.style = "Table Grid"
    price_table.cell(0, 0).text = "Omschrijving"
    price_table.cell(0, 1).text = "Bedrag excl. btw"
    for item in calc["items"]:
        cells = price_table.add_row().cells
        cells[0].text = str(item["label"])
        cells[1].text = euro(item["sell"])
    for label, value in (
        ("Subtotaal excl. btw", calc["subtotal_excl_btw"]),
        ("Korting", calc["discount"]),
        ("Totaal excl. btw", calc["total_excl_btw"]),
        (f"BTW ({calc['btw_rate']:g}%)", calc["btw_amount"]),
        ("Totaal incl. btw", calc["total_incl_btw"]),
    ):
        cells = price_table.add_row().cells
        cells[0].text = label
        cells[1].text = euro(value)

    document.add_heading("Betalingsvoorwaarden", level=1)
    document.add_paragraph(context["[payment_terms]"])
    document.add_paragraph(f"Voorschot ({context['[deposit_percentage]']}): {context['[deposit_amount]']}")
    document.add_paragraph(f"Restant na levering: {context['[remaining_amount]']}")
    document.add_paragraph(context["[notes]"])

    _add_signature_block(document, context)
    _add_company_footer(document, context)

    output = io.BytesIO()
    document.save(output)
    output.seek(0)
    return output


def template_word_document(
    template_path: Path,
    client: dict[str, Any],
    config: dict[str, Any],
    calc: dict[str, Any],
    settings: dict[str, Any] | None = None,
    quote_number: Any = None,
    image_bytes: bytes | None = None,
) -> io.BytesIO:
    import docx

    settings = settings or {}
    context = build_export_context(client, config, calc, settings, quote_number)
    document = docx.Document(str(template_path))

    replace_placeholders(document, context)

    presentation = presentation_or_fallback(config, calc, settings, image_bytes)
    for paragraph in list(_iter_paragraphs(document)):
        if "[image]" in paragraph.text:
            if presentation:
                _insert_image(document, paragraph, presentation, 6.2)
            else:
                paragraph.text = "2D-presentatie niet beschikbaar."
        if "[goods]" in paragraph.text:
            _insert_goods(document, paragraph, export_goods_lines(config, calc))
        if "[price_table]" in paragraph.text:
            _insert_price_table(document, paragraph, calc, context)
        if "[signature_block]" in paragraph.text:
            paragraph.text = ""
            _add_signature_block(document, context)
            _remove_paragraph(paragraph)

    replace_placeholders(document, context)
    _add_company_footer(document, context)

    output = io.BytesIO()
    document.save(output)
    output.seek(0)
    return output


def build_word_export(
    settings: dict[str, Any],
    client: dict[str, Any],
    config: dict[str, Any],
    calc: dict[str, Any],
    image_bytes: bytes | None = None,
    quote_number: Any = None,
) -> io.BytesIO:
    template_raw = str(settings.get("word_template_path") or "").strip()
    template = Path(template_raw).expanduser()
    if not template.is_absolute():
        template = BASE_DIR / template
    if template.is_file() and template.suffix.lower() == ".docx":
        try:
            return template_word_document(
                template, client, config, calc, settings, quote_number, image_bytes
            )
        except Exception:
            # A broken template should never block the export.
            pass
    return default_word_document(client, config, calc, settings, quote_number, image_bytes)


# ---------------------------------------------------------------------------
# PDF export (same professional content, fpdf2)
# ---------------------------------------------------------------------------


def _pdf_text(value: Any) -> str:
    text = str(value)
    text = text.replace("€", "EUR ").replace("×", "x").replace("²", "2").replace("≥", ">=")
    return text.encode("latin-1", "replace").decode("latin-1")


def build_pdf_export(
    client: dict[str, Any],
    config: dict[str, Any],
    calc: dict[str, Any],
    image_bytes: bytes | None = None,
    settings: dict[str, Any] | None = None,
    quote_number: Any = None,
) -> bytes:
    from fpdf import FPDF

    settings = settings or {}
    context = build_export_context(client, config, calc, settings, quote_number)

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=16)
    pdf.add_page()
    pdf.set_fill_color(25, 47, 43)
    pdf.rect(0, 0, 210, 24, style="F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 12, _pdf_text(context["[company_name]"]), new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(25, 47, 43)
    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 10, "OFFERTE TERRASOVERKAPPING", new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(
        0,
        6,
        _pdf_text(
            f"Offerte {context['[quote_number]']} · datum {context['[date]']} · "
            f"geldig tot {context['[valid_until]']}"
        ),
        new_x="LMARGIN",
        new_y="NEXT",
        align="C",
    )
    pdf.ln(4)

    # Seller and client details first, then the 2D presentation.
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, "Offertegegevens", new_x="LMARGIN", new_y="NEXT")
    pdf.set_fill_color(237, 242, 239)
    pdf.set_font("Helvetica", "B", 9)
    pdf.cell(95, 7, "Verkopergegevens", border=1, fill=1)
    pdf.cell(95, 7, "Klantgegevens", border=1, fill=1, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 8)
    for left, right in (
        (f"Naam: {context['[company_name]']}", f"Naam: {context['[name]']}"),
        (f"Adres: {context['[company_address]']}", f"Adres: {context['[address]']}"),
        (f"Telefoon: {context['[company_phone]']}", f"Telefoon: {context['[phone]']}"),
        (f"E-mail: {context['[company_email]']}", f"E-mail: {context['[email]']}"),
        (f"IBAN: {context['[iban]']}", f"Offerte nr.: {context['[quote_number]']}"),
    ):
        pdf.cell(95, 5, _pdf_text(str(left)[:58]), border=1)
        pdf.cell(95, 5, _pdf_text(str(right)[:58]), border=1, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    presentation = presentation_or_fallback(config, calc, settings, image_bytes)
    if presentation:
        temporary = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
        try:
            temporary.write(presentation)
            temporary.close()
            pdf.image(temporary.name, x=18, w=174)
            pdf.ln(3)
        finally:
            try:
                os.unlink(temporary.name)
            except OSError:
                pass

    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, "Specificatie", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 8)
    for line in export_goods_lines(config, calc)[:-4]:
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(pdf.epw, 4.5, _pdf_text("- " + line))
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, "Prijsopgave", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "B", 8)
    pdf.cell(150, 6, "Omschrijving", border=1)
    pdf.cell(40, 6, "Bedrag excl. btw", border=1, align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 8)
    for item in calc["items"]:
        pdf.cell(150, 6, _pdf_text(item["label"]), border=1)
        pdf.cell(40, 6, _pdf_text(euro(item["sell"])), border=1, align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    pdf.set_font("Helvetica", "B", 9)
    for label, value in (
        ("Subtotaal excl. btw", calc["subtotal_excl_btw"]),
        ("Korting", calc["discount"]),
        ("Totaal excl. btw", calc["total_excl_btw"]),
        (f"BTW ({calc['btw_rate']:g}%)", calc["btw_amount"]),
        ("Totaal incl. btw", calc["total_incl_btw"]),
    ):
        pdf.cell(150, 7, _pdf_text(label), border=1)
        pdf.cell(40, 7, _pdf_text(euro(value)), border=1, align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(5)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, "Betalingsvoorwaarden", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    for line in (
        context["[payment_terms]"],
        f"Voorschot ({context['[deposit_percentage]']}): {context['[deposit_amount]']}",
        f"Restant na levering: {context['[remaining_amount]']}",
        context["[notes]"],
    ):
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(pdf.epw, 5, _pdf_text(line))

    pdf.ln(5)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, "Akkoordverklaring en handtekeningen", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(95, 6, _pdf_text(f"Voor de verkoper: {context['[company_name]']}"), border=1)
    pdf.cell(95, 6, _pdf_text(f"Voor de klant: {context['[name]']}"), border=1, new_x="LMARGIN", new_y="NEXT")
    pdf.cell(95, 18, "Handtekening: ________________________", border=1)
    pdf.cell(95, 18, "Handtekening klant: ________________", border=1, new_x="LMARGIN", new_y="NEXT")
    pdf.cell(95, 6, "Datum: __________________", border=1)
    pdf.cell(95, 6, "Datum: __________________", border=1, new_x="LMARGIN", new_y="NEXT")

    pdf.ln(4)
    pdf.set_font("Helvetica", "", 7)
    pdf.cell(
        0,
        5,
        _pdf_text(
            f"{context['[company_name]']} · {context['[company_address]']} · "
            f"{context['[company_phone]']} · {context['[company_email]']}"
        ),
        new_x="LMARGIN",
        new_y="NEXT",
        align="C",
    )

    return bytes(pdf.output())
