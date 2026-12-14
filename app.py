"""Terras app.

Flask replacement for the terrace configurator.
The app is split into small modules:
  - db_store.py     : database/schema/settings storage
  - pricing.py      : catalog + dimension-based pricing logic
  - quotes_store.py : quote persistence / legacy migration helpers
  - exports.py      : snapshot, Word and PDF export
  - app.py          : HTTP routes
"""

from __future__ import annotations

import io
import json
import os
from pathlib import Path

from flask import Flask, jsonify, redirect, render_template, request, send_file, send_from_directory, session, url_for

from db_store import (
    BASE_DIR,
    SNAPSHOT_DIR,
    connect,
    ensure_schema,
    init_database,
    load_settings,
    save_settings,
    table_columns,
    table_names,
    valid_table,
    DEFAULT_SETTINGS,
    _sanitize_setting,
)
from exports import (
    build_pdf_export,
    build_word_export,
    decode_image_data,
    resolve_snapshot,
    save_snapshot,
)
from pricing import build_catalog, calculate_quote, default_config, normalize_config
from quotes_store import (
    QUOTE_COLUMNS,
    build_quote_values,
    insert_quote,
    legacy_config,
    list_quotes,
    quote_summary,
    update_quote_record,
)
from auth import (
    admin_required,
    create_user,
    current_user,
    delete_user,
    ensure_auth_schema,
    list_users,
    login_required,
    login_user,
    logout_user,
    update_user,
)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 32 * 1024 * 1024
app.config["SECRET_KEY"] = os.environ.get("TERRAS_SECRET_KEY") or (BASE_DIR / ".secret_key").read_text().strip() if (BASE_DIR / ".secret_key").exists() else None
if not app.config["SECRET_KEY"]:
    key_path = BASE_DIR / ".secret_key"
    key_path.write_text(__import__('secrets').token_hex(32), encoding='utf-8')
    try:
        os.chmod(key_path, 0o600)
    except OSError:
        pass
    app.config["SECRET_KEY"] = key_path.read_text().strip()
app.json.sort_keys = False


def safe_filename(name: str, fallback: str = "Client") -> str:
    import re
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", (name or "").strip()).strip("._")
    return cleaned or fallback


def bootstrap_payload(conn):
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


@app.get("/login")
def login_page():
    if current_user():
        return redirect(url_for("index"))
    return render_template("login.html")


@app.post("/api/auth/login")
def api_login():
    payload = request.get_json(silent=True) or {}
    user = login_user(payload.get("username", ""), payload.get("password", ""))
    if not user:
        return jsonify({"error": "Onjuiste gebruikersnaam of wachtwoord."}), 401
    return jsonify({"ok": True, "user": user})


@app.post("/api/auth/logout")
@login_required
def api_logout():
    logout_user()
    return jsonify({"ok": True})


@app.get("/api/auth/me")
def api_me():
    user = current_user()
    return jsonify({"authenticated": bool(user), "user": user})


@app.route("/")
@login_required
def index():
    return render_template("index.html", user=current_user())


@app.get("/api/health")
def health():
    return jsonify({"ok": True, "app": "terras"})


@app.get("/api/bootstrap")
@login_required
def api_bootstrap():
    conn = connect()
    try:
        return jsonify(bootstrap_payload(conn))
    finally:
        conn.close()


@app.post("/api/quote/calculate")
@login_required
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
@login_required
def api_quotes():
    conn = connect()
    try:
        return jsonify({"quotes": list_quotes(conn)})
    finally:
        conn.close()


@app.get("/api/quotes/<int:quote_id>")
@login_required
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
@login_required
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
@login_required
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
@login_required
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
@login_required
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

        # Exports use a generated 2D presentation instead of a screenshot.
        # quote_id is only used for the professional offerte number.
        quote_id = payload.get("quote_id")

        safe_name = safe_filename(
            str(payload.get("filename") or client.get("name") or "Client")
        )
        filename = f"Offerte_{safe_name}.{file_format}"

        if file_format == "docx":
            try:
                output = build_word_export(
                    settings, client, config, calc, None, quote_id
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
                output = io.BytesIO(
                    build_pdf_export(client, config, calc, None, settings, quote_id)
                )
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
@login_required
def api_settings():
    return jsonify({"settings": load_settings()})


@app.post("/api/settings")
@login_required
def api_save_settings():
    payload = request.get_json(silent=True) or {}
    current = load_settings()
    updated = dict(current)
    for key, default in DEFAULT_SETTINGS.items():
        if key in payload:
            updated[key] = _sanitize_setting(key, payload.get(key), default)
    save_settings(updated)
    return jsonify({"settings": load_settings()})


# ---------------------------------------------------------------------------
# Generic database manager
# ---------------------------------------------------------------------------


@app.get("/api/db/tables")
@login_required
def api_db_tables():
    conn = connect()
    try:
        return jsonify({"tables": table_names(conn)})
    finally:
        conn.close()


@app.get("/api/db/<table>")
@login_required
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
@login_required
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
@login_required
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
@login_required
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
# Admin: users
# ---------------------------------------------------------------------------


@app.get("/api/admin/users")
@admin_required
def api_admin_users():
    conn = connect()
    try:
        return jsonify({"users": list_users(conn)})
    finally:
        conn.close()


@app.post("/api/admin/users")
@admin_required
def api_admin_create_user():
    payload = request.get_json(silent=True) or {}
    conn = connect()
    try:
        user_id = create_user(
            conn,
            str(payload.get("username") or ""),
            str(payload.get("password") or ""),
            str(payload.get("role") or "verkoper"),
        )
        return jsonify({"ok": True, "id": user_id, "users": list_users(conn)}), 201
    except (ValueError, sqlite3.IntegrityError) as e:
        return jsonify({"error": str(e) or "Kon gebruiker niet aanmaken."}), 400
    finally:
        conn.close()


@app.put("/api/admin/users/<int:user_id>")
@admin_required
def api_admin_update_user(user_id: int):
    payload = request.get_json(silent=True) or {}
    conn = connect()
    try:
        update_user(
            conn,
            user_id,
            username=payload.get("username"),
            password=payload.get("password") or None,
            role=payload.get("role"),
            active=payload.get("active") if "active" in payload else None,
        )
        # If admin changed own account, refresh session info.
        if session.get("user_id") == user_id:
            row = conn.execute("SELECT id, username, role, active FROM users WHERE id=?", (user_id,)).fetchone()
            if not row or not row["active"]:
                session.clear()
        return jsonify({"ok": True, "users": list_users(conn)})
    except (ValueError, sqlite3.IntegrityError) as e:
        return jsonify({"error": str(e) or "Kon gebruiker niet bijwerken."}), 400
    finally:
        conn.close()


@app.delete("/api/admin/users/<int:user_id>")
@admin_required
def api_admin_delete_user(user_id: int):
    conn = connect()
    try:
        if session.get("user_id") == user_id:
            return jsonify({"error": "Je kan je eigen account niet verwijderen."}), 400
        delete_user(conn, user_id)
        return jsonify({"ok": True, "users": list_users(conn)})
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    finally:
        conn.close()
# ---------------------------------------------------------------------------
# Static files
# ---------------------------------------------------------------------------


@app.get("/assets/models/<path:filename>")
@login_required
def model_asset(filename: str):
    return send_from_directory(BASE_DIR / "assets" / "models", filename, max_age=3600)


@app.get("/snapshots/<path:filename>")
@login_required
def snapshot_asset(filename: str):
    return send_from_directory(SNAPSHOT_DIR, filename, max_age=0)


@app.errorhandler(413)
def payload_too_large(_error):
    return jsonify({"error": "Afbeelding of verzoek is te groot."}), 413


@app.errorhandler(404)
def not_found(_error):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Niet gevonden."}), 404
    if current_user():
        return render_template("index.html", user=current_user()), 404
    return redirect(url_for("login_page"))


def init_app():
    init_database()
    conn = connect()
    try:
        ensure_auth_schema(conn)
    finally:
        conn.close()


init_app()


if __name__ == "__main__":
    app.run(
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "5000")),
        debug=os.environ.get("FLASK_DEBUG", "0") == "1",
    )
