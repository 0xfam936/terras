import sqlite3

def setup_database():
    # Connect to the SQLite database (this creates the file if it doesn't exist)
    conn = sqlite3.connect('configurator.db')
    cursor = conn.cursor()

    # 1. Create the MATERIALS table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS materials (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL, 
            color_hex TEXT,
            price_per_m3 REAL NOT NULL
        )
    ''')

    # 2. Create the OFFERTES table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS offertes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_name TEXT NOT NULL,
            width REAL NOT NULL,
            height REAL NOT NULL,
            depth REAL NOT NULL,
            volume_m3 REAL NOT NULL,
            frame_material TEXT NOT NULL,
            roof_material TEXT NOT NULL,
            total_price REAL NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # 3. Populate default materials from ui.py
    # We clear the table first to avoid duplicates if you run this multiple times
    cursor.execute('DELETE FROM materials')
    
    default_materials = [
        # Frame Materials
        ('Dark Grey', 'frame', '#2A2D34', 850.00),
        ('White', 'frame', '#FFFFFF', 800.00),
        ('Wood', 'frame', '#A0522D', 1100.00),
        
        # Roof Materials (Color hex can represent the dominant tint)
        ('Glass (Clear)', 'roof', '#96B4DC', 1200.00),
        ('Plastic (Opaque)', 'roof', '#F0F0F0', 450.00),
        ('Iron (Solid)', 'roof', '#3A3D42', 950.00)
    ]

    cursor.executemany('''
        INSERT INTO materials (name, category, color_hex, price_per_m3)
        VALUES (?, ?, ?, ?)
    ''', default_materials)

    conn.commit()
    conn.close()
    print("Database 'configurator.db' created successfully with default materials.")

def save_offerte(client_name, width, height, depth, frame_mat, roof_mat, total_price):
    """Helper function to save a quote to the database from your UI."""
    conn = sqlite3.connect('configurator.db')
    cursor = conn.cursor()
    
    # Calculate volume (m³)
    volume_m3 = width * height * depth
    
    cursor.execute('''
        INSERT INTO offertes (client_name, width, height, depth, volume_m3, frame_material, roof_material, total_price)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (client_name, width, height, depth, volume_m3, frame_mat, roof_mat, total_price))
    
    conn.commit()
    conn.close()
    print(f"Offerte saved for {client_name}!")

if __name__ == '__main__':
    setup_database()
