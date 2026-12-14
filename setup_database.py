import json
import sqlite3
from pathlib import Path

from settings_defaults import DEFAULT_SETTINGS

def create_and_populate_db(db_name="terras.db"):
    """Maakt de database aan en vult deze met frame-, kleuren-, paneel- en zijpaneeldata."""
    conn = sqlite3.connect(db_name)
    cursor = conn.cursor()

    # ==========================================
    # 1. TABELLEN AANMAKEN
    # ==========================================
    
    # Kleuren voor de aluminium frames (inclusief hex_code)[cite: 1]
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS frame_colors (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ral_code TEXT UNIQUE,
        color_name TEXT,
        hex_code TEXT
    )''')

    # Basisframes (Zonder dakpanelen) - Met UNIQUE check tegen dubbele rijen[cite: 1]
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS base_frames (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        prepared_for TEXT, -- 'Polycarbonaat' of 'Glas'
        width_cm INTEGER,
        depth_cm INTEGER,
        price_ex_btw REAL,
        cost_price REAL DEFAULT 0.0,
        UNIQUE(prepared_for, width_cm, depth_cm)
    )''')

    # Dakpanelen (Prijzen per m2)[cite: 1]
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS roof_panes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        material TEXT,
        description TEXT,
        price_per_m2 REAL,
        cost_price_per_m2 REAL DEFAULT 0.0,
        UNIQUE(description)
    )''')

    # Zijpanelen (Geënt op dakpaneel-structuur, inclusief kleurframe opties en Belgische marktprijzen)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS side_panes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        material TEXT,
        description TEXT,
        frame_color_option TEXT,
        price_per_m2 REAL,
        cost_price_per_m2 REAL DEFAULT 0.0,
        UNIQUE(description, frame_color_option)
    )''')

    # Accessoires[cite: 1]
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS accessories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        item_name TEXT UNIQUE,
        unit TEXT,
        price REAL,
        cost_price REAL DEFAULT 0.0
    )''')

    # App-instellingen (inclusief verkopergegevens en offertevoorwaarden)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS settings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        key TEXT NOT NULL UNIQUE,
        value TEXT NOT NULL
    )''')

    # Uitgebreide Offertes tabel (Inclusief korting, winst-% en btw-prijs)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS quotes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_name TEXT NOT NULL,
        address TEXT,
        phone_number TEXT,
        email TEXT,
        
        -- Frame Details & Prijzen[cite: 1]
        frame_type TEXT,
        frame_width_cm INTEGER,
        frame_depth_cm INTEGER,
        frame_color TEXT,
        frame_buy_price REAL,
        frame_sell_price REAL,
        
        -- Dakpaneel Details & Prijzen[cite: 1]
        pane_description TEXT,
        pane_material TEXT,
        pane_buy_price REAL,
        pane_sell_price REAL,
        
        -- Linkerpaneel Details & Prijzen[cite: 1]
        left_panel_type TEXT,
        left_panel_buy_price REAL,
        left_panel_sell_price REAL,
        
        -- Rechterpaneel Details & Prijzen[cite: 1]
        right_panel_type TEXT,
        right_panel_buy_price REAL,
        right_panel_sell_price REAL,
        
        -- Backpoles (Achterstijlen) - BOOLEAN en prijzen
        backpoles BOOLEAN,
        backpoles_buy_price REAL,
        backpoles_sell_price REAL,
        
        -- Accessoires direct opgeslagen in de offerte[cite: 1]
        accessories_data TEXT,
        accessories_buy_price REAL,
        accessories_sell_price REAL,
        
        -- Financiële totalen, korting, winstmarge en BTW
        subtotal_sell_price REAL,
        discount_amount REAL DEFAULT 0.0,
        total_buy_price REAL,
        total_sell_price REAL, 
        profit_percentage REAL,
        btw_price REAL,        
        
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')

    # ==========================================
    # 2. DATA INVULLEN (Create)[cite: 1]
    # ==========================================
    
    colors_data = [
        ('RAL 7016', 'Antraciet', '#383E42'),
        ('RAL 9005', 'Zwart', '#0A0A0A'),
        ('RAL 9001', 'Crème/Wit', '#EAE6CA')
    ]
    cursor.executemany('''
        INSERT OR IGNORE INTO frame_colors (ral_code, color_name, hex_code) 
        VALUES (?, ?, ?)
    ''', colors_data)

    frames_data = [
        ('Polycarbonaat', 306, 206, 682.00, 450.00), 
        ('Polycarbonaat', 406, 206, 815.00, 550.00), 
        ('Glas', 306, 206, 785.00, 500.00),          
        ('Glas', 406, 206, 987.00, 650.00)           
    ]
    cursor.executemany('''
        INSERT OR IGNORE INTO base_frames (prepared_for, width_cm, depth_cm, price_ex_btw, cost_price) 
        VALUES (?, ?, ?, ?, ?)
    ''', frames_data)

    panes_data = [
        ('Polycarbonaat', 'Opaal/helder 16 mm', 20.35, 12.00),
        ('Polycarbonaat', 'Blackline 16 mm', 36.30, 22.00),
        ('Polycarbonaat', 'Smoke 16 mm', 25.30, 15.00),
        ('Polycarbonaat', 'Opaal 25 mm', 41.80, 26.00),
        ('Glas', '4.4.2 Gelaagd Glas Helder', 45.00, 30.00),
        ('Glas', '4.4.2 Gelaagd Glas Opaal', 50.00, 34.00),
        ('Glas', '4.4.2 Gelaagd Glas Getint', 60.00, 40.00)
    ]
    cursor.executemany('''
        INSERT OR IGNORE INTO roof_panes (material, description, price_per_m2, cost_price_per_m2) 
        VALUES (?, ?, ?, ?)
    ''', panes_data)

    # Seed side_panes with roof_panes data, frame color specifications, and adjusted Belgian market pricing (incl. margins)
    side_panes_data = [
        ('Panneel', 'Opaal/helder 16 mm', 'RAL 7016 (Antraciet)', 24.50, 14.00),
        ('Paneel', 'Opaal/helder 16 mm', 'RAL 9005 (Zwart)', 24.50, 14.00),
        ('Paneel', 'Opaal/helder 16 mm', 'RAL 9001 (Crème/Wit)', 22.50, 13.00),
        ('Paneel', 'Blackline 16 mm', 'RAL 7016 (Antraciet)', 42.00, 25.00),
        ('Paneel', 'Blackline 16 mm', 'RAL 9005 (Zwart)', 42.00, 25.00),
        ('Paneel', 'Smoke 16 mm', 'RAL 7016 (Antraciet)', 30.00, 17.50),
        ('Paneel', 'Smoke 16 mm', 'RAL 9005 (Zwart)', 30.00, 17.50),
        ('Paneel', 'Opaal 25 mm', 'RAL 7016 (Antraciet)', 48.50, 30.00),
        ('Glas', '4.4.2 Gelaagd Glas Helder', 'RAL 7016 (Antraciet)', 54.00, 35.00),
        ('Glas', '4.4.2 Gelaagd Glas Helder', 'RAL 9005 (Zwart)', 54.00, 35.00),
        ('Glas', '4.4.2 Gelaagd Glas Opaal', 'RAL 7016 (Antraciet)', 59.50, 39.00),
        ('Glas', '4.4.2 Gelaagd Glas Getint', 'RAL 7016 (Antraciet)', 71.00, 46.00)
    ]
    cursor.executemany('''
        INSERT OR IGNORE INTO side_panes (material, description, frame_color_option, price_per_m2, cost_price_per_m2) 
        VALUES (?, ?, ?, ?, ?)
    ''', side_panes_data)

    accessories_data = [
        ('LED Lamp 1 Watt (Ingebouwd)', 'per stuk', 8.26, 4.00),
        ('Siliconenkit Zwart', 'per tube', 4.96, 2.00)
    ]
    cursor.executemany('''
        INSERT OR IGNORE INTO accessories (item_name, unit, price, cost_price) 
        VALUES (?, ?, ?, ?)
    ''', accessories_data)

    # Seed settings only on a fresh/empty settings table so user edits survive.
    # If an existing app_settings.json is present, preserve those values.
    if cursor.execute("SELECT COUNT(*) FROM settings").fetchone()[0] == 0:
        seed_settings = dict(DEFAULT_SETTINGS)
        settings_file = Path(__file__).with_name("app_settings.json")
        if settings_file.is_file():
            try:
                loaded = json.loads(settings_file.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    seed_settings.update(
                        {key: value for key, value in loaded.items() if key in seed_settings}
                    )
            except (OSError, ValueError):
                pass
        cursor.executemany(
            "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
            [
                (key, json.dumps(value, ensure_ascii=False))
                for key, value in seed_settings.items()
            ],
        )

    conn.commit()
    return conn

# ==========================================
# 3. OFFERTE FUNCTIES (Save / Get / Update / Remove)
# ==========================================
def save_quote(
    conn, client_info, prep_type, width_cm, depth_cm, frame_color, pane_id, 
    accessories_input=None, left_panel=None, right_panel=None, backpoles=False,
    discount=0.0, btw_percentage=21.0
):
    cursor = conn.cursor()
    cursor.execute('''SELECT price_ex_btw, cost_price FROM base_frames WHERE prepared_for = ? AND width_cm = ? AND depth_cm = ?''', (prep_type, width_cm, depth_cm))
    frame = cursor.fetchone()
    if not frame:
        return None
    frame_sell_price, frame_buy_price = frame[0], frame[1]

    cursor.execute('SELECT material, description, price_per_m2, cost_price_per_m2 FROM roof_panes WHERE id = ?', (pane_id,))
    pane = cursor.fetchone()
    pane_sell_price, pane_buy_price, pane_desc, pane_material = 0, 0, "Geen paneel", "Geen"
    if pane:
        pane_material, pane_desc = pane[0], pane[1]
        area_m2 = (width_cm / 100) * (depth_cm / 100)
        pane_sell_price, pane_buy_price = area_m2 * pane[2], area_m2 * pane[3]

    lp_type, lp_buy, lp_sell = "Geen", 0.0, 0.0
    if left_panel:
        lp_type, lp_buy, lp_sell = left_panel.get('type', 'Standaard'), left_panel.get('buy_price', 0.0), left_panel.get('sell_price', 0.0)

    rp_type, rp_buy, rp_sell = "Geen", 0.0, 0.0
    if right_panel:
        rp_type, rp_buy, rp_sell = right_panel.get('type', 'Standaard'), right_panel.get('buy_price', 0.0), right_panel.get('sell_price', 0.0)

    bp_bool = 1 if backpoles else 0
    bp_buy, bp_sell = 0.0, 0.0
    if isinstance(backpoles, dict):
        bp_bool, bp_buy, bp_sell = 1, backpoles.get('buy_price', 0.0), backpoles.get('sell_price', 0.0)
    elif backpoles is True:
        bp_buy, bp_sell = 80.0, 175.0

    acc_sell_price, acc_buy_price = 0, 0
    accessories_summary_list = []
    if accessories_input:
        acc_dict = accessories_input if isinstance(accessories_input, dict) else {i: 1 for i in accessories_input}
        if acc_dict:
            placeholders = ','.join('?' for _ in acc_dict.keys())
            cursor.execute(f'SELECT id, item_name, price, cost_price FROM accessories WHERE id IN ({placeholders})', list(acc_dict.keys()))
            for acc in cursor.fetchall():
                acc_id, acc_name, unit_sell, unit_buy = acc[0], acc[1], acc[2], acc[3]
                qty = acc_dict[acc_id]
                acc_sell_price += unit_sell * qty
                acc_buy_price += unit_buy * qty
                accessories_summary_list.append(f"{qty}x {acc_name} (Inkoop: €{unit_buy:.2f}, Verkoop: €{unit_sell:.2f})")

    accessories_data_str = " | ".join(accessories_summary_list) if accessories_summary_list else "Geen accessoires"
    total_buy_price = frame_buy_price + pane_buy_price + lp_buy + rp_buy + bp_buy + acc_buy_price
    subtotal_sell_price = frame_sell_price + pane_sell_price + lp_sell + rp_sell + bp_sell + acc_sell_price
    total_sell_price = max(0.0, subtotal_sell_price - discount)
    profit_percentage = ((total_sell_price - total_buy_price) / total_buy_price * 100) if total_buy_price > 0 else 0.0
    btw_price = total_sell_price * (btw_percentage / 100.0)

    cursor.execute('''
        INSERT INTO quotes (
            client_name, address, phone_number, email, frame_type, frame_width_cm, frame_depth_cm, frame_color, 
            frame_buy_price, frame_sell_price, pane_description, pane_material, pane_buy_price, pane_sell_price,
            left_panel_type, left_panel_buy_price, left_panel_sell_price, right_panel_type, right_panel_buy_price, right_panel_sell_price,
            backpoles, backpoles_buy_price, backpoles_sell_price, accessories_data, accessories_buy_price, accessories_sell_price,
            subtotal_sell_price, discount_amount, total_buy_price, total_sell_price, profit_percentage, btw_price
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        client_info.get('name'), client_info.get('address'), client_info.get('phone'), client_info.get('email'),
        prep_type, width_cm, depth_cm, frame_color, frame_buy_price, frame_sell_price, pane_desc, pane_material,
        pane_buy_price, pane_sell_price, lp_type, lp_buy, lp_sell, rp_type, rp_buy, rp_sell, bp_bool, bp_buy, bp_sell,
        accessories_data_str, acc_buy_price, acc_sell_price, subtotal_sell_price, discount, total_buy_price, total_sell_price, profit_percentage, btw_price
    ))
    conn.commit()
    return cursor.lastrowid

def get_quote(conn, quote_id):
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM quotes WHERE id = ?", (quote_id,))
    return cursor.fetchone()

def update_quote(conn, quote_id, client_name, total_sell_price):
    cursor = conn.cursor()
    cursor.execute("UPDATE quotes SET client_name = ?, total_sell_price = ? WHERE id = ?", (client_name, total_sell_price, quote_id))
    conn.commit()

def remove_quote(conn, quote_id):
    cursor = conn.cursor()
    cursor.execute("DELETE FROM quotes WHERE id = ?", (quote_id,))
    conn.commit()

# ==========================================
# 4. FRAME COLORS CRUD
# ==========================================
def add_frame_color(conn, ral_code, color_name, hex_code):
    cursor = conn.cursor()
    cursor.execute("INSERT OR IGNORE INTO frame_colors (ral_code, color_name, hex_code) VALUES (?, ?, ?)", (ral_code, color_name, hex_code))
    conn.commit()

def get_frame_color(conn, color_id):
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM frame_colors WHERE id = ?", (color_id,))
    return cursor.fetchone()

def update_frame_color(conn, color_id, color_name, hex_code):
    cursor = conn.cursor()
    cursor.execute("UPDATE frame_colors SET color_name = ?, hex_code = ? WHERE id = ?", (color_name, hex_code, color_id))
    conn.commit()

def remove_frame_color(conn, color_id):
    cursor = conn.cursor()
    cursor.execute("DELETE FROM frame_colors WHERE id = ?", (color_id,))
    conn.commit()

# ==========================================
# 5. BASE FRAMES CRUD
# ==========================================
def add_base_frame(conn, prepared_for, width_cm, depth_cm, price_ex_btw, cost_price):
    cursor = conn.cursor()
    cursor.execute("INSERT OR IGNORE INTO base_frames (prepared_for, width_cm, depth_cm, price_ex_btw, cost_price) VALUES (?, ?, ?, ?, ?)", (prepared_for, width_cm, depth_cm, price_ex_btw, cost_price))
    conn.commit()

def get_base_frame(conn, frame_id):
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM base_frames WHERE id = ?", (frame_id,))
    return cursor.fetchone()

def update_base_frame(conn, frame_id, price_ex_btw, cost_price):
    cursor = conn.cursor()
    cursor.execute("UPDATE base_frames SET price_ex_btw = ?, cost_price = ? WHERE id = ?", (price_ex_btw, cost_price, frame_id))
    conn.commit()

def remove_base_frame(conn, frame_id):
    cursor = conn.cursor()
    cursor.execute("DELETE FROM base_frames WHERE id = ?", (frame_id,))
    conn.commit()

# ==========================================
# 6. ROOF PANES CRUD
# ==========================================
def add_roof_pane(conn, material, description, price_per_m2, cost_price_per_m2):
    cursor = conn.cursor()
    cursor.execute("INSERT OR IGNORE INTO roof_panes (material, description, price_per_m2, cost_price_per_m2) VALUES (?, ?, ?, ?)", (material, description, price_per_m2, cost_price_per_m2))
    conn.commit()

def get_roof_pane(conn, pane_id):
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM roof_panes WHERE id = ?", (pane_id,))
    return cursor.fetchone()

def update_roof_pane(conn, pane_id, price_per_m2, cost_price_per_m2):
    cursor = conn.cursor()
    cursor.execute("UPDATE roof_panes SET price_per_m2 = ?, cost_price_per_m2 = ? WHERE id = ?", (price_per_m2, cost_price_per_m2, pane_id))
    conn.commit()

def remove_roof_pane(conn, pane_id):
    cursor = conn.cursor()
    cursor.execute("DELETE FROM roof_panes WHERE id = ?", (pane_id,))
    conn.commit()

# ==========================================
# 7. SIDE PANES CRUD
# ==========================================
def add_side_pane(conn, material, description, frame_color_option, price_per_m2, cost_price_per_m2):
    cursor = conn.cursor()
    cursor.execute("INSERT OR IGNORE INTO side_panes (material, description, frame_color_option, price_per_m2, cost_price_per_m2) VALUES (?, ?, ?, ?, ?)", (material, description, frame_color_option, price_per_m2, cost_price_per_m2))
    conn.commit()

def get_side_pane(conn, pane_id):
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM side_panes WHERE id = ?", (pane_id,))
    return cursor.fetchone()

def update_side_pane(conn, pane_id, price_per_m2, cost_price_per_m2):
    cursor = conn.cursor()
    cursor.execute("UPDATE side_panes SET price_per_m2 = ?, cost_price_per_m2 = ? WHERE id = ?", (price_per_m2, cost_price_per_m2, pane_id))
    conn.commit()

def remove_side_pane(conn, pane_id):
    cursor = conn.cursor()
    cursor.execute("DELETE FROM side_panes WHERE id = ?", (pane_id,))
    conn.commit()

# ==========================================
# 8. ACCESSORIES CRUD
# ==========================================
def add_accessory(conn, item_name, unit, price, cost_price):
    cursor = conn.cursor()
    cursor.execute("INSERT OR IGNORE INTO accessories (item_name, unit, price, cost_price) VALUES (?, ?, ?, ?)", (item_name, unit, price, cost_price))
    conn.commit()

def get_accessory(conn, accessory_id):
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM accessories WHERE id = ?", (accessory_id,))
    return cursor.fetchone()

def update_accessory(conn, accessory_id, price, cost_price):
    cursor = conn.cursor()
    cursor.execute("UPDATE accessories SET price = ?, cost_price = ? WHERE id = ?", (price, cost_price, accessory_id))
    conn.commit()

def remove_accessory(conn, accessory_id):
    cursor = conn.cursor()
    cursor.execute("DELETE FROM accessories WHERE id = ?", (accessory_id,))
    conn.commit()

# ==========================================
# 9. TEST RUN
# ==========================================
if __name__ == "__main__":
    db_connection = create_and_populate_db()

    klant = {'name': 'Jan Jansen', 'address': 'Hoofdstraat 1', 'phone': '0612345678', 'email': 'jan@mail.com'}
    q_id = save_quote(db_connection, klant, 'Glas', 306, 206, 'RAL 7016', 7, {1: 4}, backpoles=True, discount=25.0)
    print(f"Toegevoegde offerte ID: {q_id}")
    print("Gegevens:", get_quote(db_connection, q_id))

    update_quote(db_connection, q_id, "Jan Willem Jansen", 1500.0)
    print("Na update:", get_quote(db_connection, q_id))

    remove_quote(db_connection, q_id)
    print("Na verwijderen:", get_quote(db_connection, q_id))

    db_connection.close()
