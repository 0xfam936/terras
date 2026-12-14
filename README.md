# Terras Builder

A Flask version of the original Ursina/Panda3D terrace configurator. The
application reuses the existing SQLite database (`terras.db`), pricing logic and
material data.

## Features

- Interactive 3D terrace preview with Three.js (orbit, zoom, pan, live scaling).
- Configure width, height and depth, back poles and side/front panels.
  Dimensions are limited to width 100–600, height 100–300 and depth 100–400 cm.
- Per-element frame colours, roof panes, top side panes and side panels.
- Live quote calculation with profit margin, discount, VAT and cost-price view.
- Save, load, update and delete quotes in SQLite.
- Export professional Dutch quotes to Word (`.docx`) and PDF with client details,
  price table, payment terms (voorschot/restant), signature block and a generated
  2D axonometric presentation of the terrace (not a screenshot).
- Word template in `template/template.docx` with `[name]`, `[address]`, `[phone]`,
  `[email]`, `[goods]`, `[image]`, `[price_table]`, `[payment_terms]`,
  `[deposit_amount]`, `[total_incl]` and `[signature_block]` placeholders.
- Editable seller details and Dutch quote terms in Instellingen; these are stored
  in the `settings` table and seeded by `setup_database.py` / `setup_db.py`.
- Built-in database manager for all tables (materials, prices, quotes, ...).

## Run

```bash
cd /home/muhammet/Code/terras
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 app.py
```

Open <http://127.0.0.1:5000>.

The server listens on `127.0.0.1:5000` by default. Override with environment
variables:

```bash
HOST=0.0.0.0 PORT=8080 FLASK_DEBUG=1 python3 app.py
```

## Project layout

```text
app.py                  Flask application, API and export routes
exports.py              Word/PDF export and 2D presentation generator
template/template.docx  Editable professional Word quote template
templates/index.html    Interface
static/css/app.css      Styling
static/js/app.js        UI, state and API calls
static/js/viewer.js     Three.js 3D viewer
static/vendor/three/    Local Three.js build and add-ons (no CDN)
setup_database.py       Existing schema, seed data and quote helpers
terras.db               Existing SQLite database
assets/models/          GLB models used by the 3D viewer
exports/snapshots/      Legacy 3D snapshots for saved quotes
app_settings.json       VAT, margin, company details and quote terms
```

## Notes

- Three.js is served locally from `static/vendor/three/`, so the 3D viewer
  works without an internet connection.
- The database schema is extended automatically with `config_json` and
  `snapshot_path` columns on first start.
- Word export needs `python-docx`; PDF export needs `fpdf2`. Both are listed in
  `requirements.txt`.
