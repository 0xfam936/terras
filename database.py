import sqlite3
import os

# Updated to point to your exact database file
DB_NAME = 'database.db' 

def initialize_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # Create the materials table if it doesn't exist
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS materials (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            hex_code TEXT NOT NULL,
            price_per_unit REAL
        )
    ''')
    
    # Check if table is empty, if so, add some default materials so the UI doesn't break
    cursor.execute("SELECT COUNT(*) FROM materials")
    if cursor.fetchone()[0] == 0:
        default_materials = [
            ('RAL 7016 Antraciet', '#383E42', 0.0),
            ('RAL 9005 Gitzwart', '#0A0A0A', 0.0),
            ('RAL 9001 Crèmewit', '#FDF4E3', 0.0),
            ('Clear Glass', '#96B4DC', 45.0),
            ('Polycarbonaat', '#FFFFFF', 20.35)
        ]
        cursor.executemany("INSERT INTO materials (name, hex_code, price_per_unit) VALUES (?, ?, ?)", default_materials)
        
    conn.commit()
    conn.close()

def get_materials():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT name, hex_code, price_per_unit FROM materials")
    materials = cursor.fetchall()
    conn.close()
    return materials

def add_material(name, hex_code, price):
    # Fallback if price is empty
    if not price:
        price = 0.0
        
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("INSERT INTO materials (name, hex_code, price_per_unit) VALUES (?, ?, ?)", (name, hex_code, float(price)))
    conn.commit()
    conn.close()

# Run the initialization check automatically whenever this file is imported
initialize_db()
