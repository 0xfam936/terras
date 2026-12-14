"""Shared defaults for app settings, pricing and Dutch quote terms.

Imported by db_store.py (runtime), setup_database.py (schema seeding) and
setup_db.py (init/reset). Keep this file as the single source of truth.
"""

from __future__ import annotations

DEFAULT_SETTINGS = {
    "btw_rate": 21.0,
    "profit_margin": 20.0,
    # Project-relative by default. Absolute paths are still accepted in settings.
    "word_template_path": "template/template.docx",
    "word_save_directory": "",
    # Seller / company details shown on the professional quote.
    "company_name": "Terras Builder",
    "company_address": "",
    "company_phone": "",
    "company_email": "",
    "company_iban": "",
    # Dutch quote/payment terms.
    "quote_valid_days": 30.0,
    "deposit_percentage": 40.0,
    "deposit_days": 14.0,
    "payment_days": 14.0,
    "quote_notes": "Prijzen onder voorbehoud van typefouten en prijswijzigingen. Werkzaamheden starten na ontvangst van het voorschot en schriftelijke akkoordverklaring.",
    # Structure / frame pricing (cost prices, excl. BTW). Sell price = cost * (1 + margin%).
    "frame_base_cost": 280.0,
    "frame_cost_per_m2": 95.0,
    "frame_height_surcharge_per_cm": 0.75,
    "back_pole_cost_each": 65.0,
    "front_pole_cost_each": 55.0,
}
