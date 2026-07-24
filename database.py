import sqlite3
import os

DB_NAME = "terras_configurator.db"

def setup_database():
    """
    Checks if the database exists. Creates tables if missing and populates 
    initial materials, color options (RAL), and pricing from the Vira catalog.
    """
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    # Create Materials Table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS materials (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE,
        hex_code TEXT,
        price_per_unit REAL
    )
    ''')

    # Create Offertes (Quotations) Table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS offertes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_name TEXT,
        terrace_height REAL,
        terrace_weight REAL,
        width REAL DEFAULT 5.0,
        depth REAL DEFAULT 3.0,
        frame_material TEXT,
        glass_material TEXT,
        total_price REAL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    # Seed catalog if empty
    cursor.execute("SELECT COUNT(*) FROM materials")
    if cursor.fetchone()[0] == 0:
        default_catalog = [
            # Frame Colors (RAL Finish Options)
            ('RAL 7016 Antraciet', '#383E42', 110.00),
            ('RAL 9005 Zwart', '#0A0A0A', 110.00),
            ('RAL 9001 Crème', '#EFEBD9', 110.00),
            
            # Polycarbonate & Glass Roof/Pane Materials (per m²)
            ('Polycarbonaat Opaal/Helder 16mm', '#E8ECEF', 20.35),
            ('Polycarbonaat Blackline 16mm', '#22252A', 36.30),
            ('Polycarbonaat Smoke 16mm', '#707A84', 25.30),
            ('Clear Glass 4.4.2 (8.76mm)', '#96B4DC', 45.00),
            ('Opaal Glass 4.4.2 (8.76mm)', '#D3DEEE', 50.00),
            ('Getint Glass 4.4.2 (8.76mm)', '#4D5866', 60.00)
        ]
        cursor.executemany(
            "INSERT INTO materials (name, hex_code, price_per_unit) VALUES (?, ?, ?)",
            default_catalog
        )

    conn.commit()
    conn.close()

def get_materials():
    """Fetches all material tuples (Name, Hex Code, Price) for the UI."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT name, hex_code, price_per_unit FROM materials")
    materials = cursor.fetchall()
    conn.close()
    return materials

def add_material(name, hex_code, price):
    """Adds a custom material or color to the database."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO materials (name, hex_code, price_per_unit) VALUES (?, ?, ?)",
            (name, hex_code, float(price) if price else 0.0)
        )
        conn.commit()
    except sqlite3.IntegrityError:
        pass  # Material already exists
    finally:
        conn.close()

def add_offerte(client_name, height, weight, width=5.0, depth=3.0, frame_mat="RAL 7016 Antraciet", glass_mat="Clear Glass 4.4.2"):
    """Calculates price estimate based on dimensions and saves offerte to DB."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    h = float(height) if height else 2.0
    w = float(width) if width else 5.0
    d = float(depth) if depth else 3.0
    wt = float(weight) if weight else 200.0
    
    # Calculation formula: Area pricing + Structural height rate + Base hardware cost
    area = w * d
    total_price = (area * 95.0) + (h * 140.0) + (wt * 0.75)
    
    cursor.execute('''
    INSERT INTO offertes (client_name, terrace_height, terrace_weight, width, depth, frame_material, glass_material, total_price)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (client_name, h, wt, w, d, frame_mat, glass_mat, round(total_price, 2)))
    
    conn.commit()
    conn.close()

def get_latest_offerte():
    """Retrieves the most recently generated offerte record."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
    SELECT client_name, terrace_height, terrace_weight, width, depth, total_price, created_at 
    FROM offertes ORDER BY id DESC LIMIT 1
    ''')
    row = cursor.fetchone()
    conn.close()
    return row
