import sqlite3
import os

DB_NAME = 'configurator.db'

def setup_database():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    
    # Create Material Table
    c.execute('''
        CREATE TABLE IF NOT EXISTS material (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            color_code TEXT,
            price_per_m3 REAL
        )
    ''')
    
    # Create Offerte Table
    c.execute('''
        CREATE TABLE IF NOT EXISTS offerte (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_name TEXT,
            terrace_height REAL,
            weight REAL
        )
    ''')
    
    # Populate standard materials if empty
    c.execute('SELECT COUNT(*) FROM material')
    if c.fetchone()[0] == 0:
        standard_materials = [
            ('Dark Grey', '#2A2D34', 120.50),
            ('White', '#FFFFFF', 110.00),
            ('Wood', '#A0522D', 135.00),
            ('Clear Glass', '#96B4DC', 250.00),
            ('Opaque Plastic', '#F0F0F0', 85.00),
            ('Solid Iron', '#3A3D42', 150.00)
        ]
        c.executemany('INSERT INTO material (name, color_code, price_per_m3) VALUES (?, ?, ?)', standard_materials)
        
    conn.commit()
    conn.close()

def add_material(name, color_code, price):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('INSERT INTO material (name, color_code, price_per_m3) VALUES (?, ?, ?)', (name, color_code, float(price)))
    conn.commit()
    conn.close()

def get_materials():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('SELECT name, color_code, price_per_m3 FROM material')
    mats = c.fetchall()
    conn.close()
    return mats

# Add this to the bottom of database.py
def add_offerte(client_name, terrace_height, weight):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('INSERT INTO offerte (client_name, terrace_height, weight) VALUES (?, ?, ?)', 
              (client_name, float(terrace_height), float(weight)))
    conn.commit()
    conn.close()



def get_latest_offerte():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    # Fetch the most recently saved offerte
    c.execute('SELECT client_name, terrace_height, weight FROM offerte ORDER BY id DESC LIMIT 1')
    result = c.fetchone()
    conn.close()
    return result






