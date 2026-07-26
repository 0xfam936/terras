import sqlite3

def setup_complete_database():
    # 1. Connectie maken met de database
    conn = sqlite3.connect('vira_pricing_complete.db')
    cursor = conn.cursor()

    print("Tabellen aanmaken (inclusief RAL naar HEX tabel)...")
    
    # 2. Database Schema aanmaken
    cursor.executescript('''
        CREATE TABLE IF NOT EXISTS overkapping_prijzen (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            model TEXT NOT NULL,
            dakbedekking TEXT NOT NULL,
            breedte_cm INTEGER NOT NULL,
            diepte_cm INTEGER NOT NULL,
            frame_kleuren TEXT NOT NULL,
            prijs_ex_btw REAL NOT NULL
        );

        CREATE TABLE IF NOT EXISTS artikelen_toebehoren (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            categorie TEXT NOT NULL,
            omschrijving TEXT NOT NULL,
            beschikbare_kleuren TEXT,
            eenheid TEXT NOT NULL,
            prijs_ex_btw REAL NOT NULL
        );

        CREATE TABLE IF NOT EXISTS glazen_schuifwanden (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            glas_type TEXT NOT NULL,
            aantal_sporen INTEGER NOT NULL,
            profiel_kleuren TEXT NOT NULL,
            systeem_prijs REAL NOT NULL,
            bovenrail_lengte_cm INTEGER,
            onderrail_lengte_cm INTEGER
        );
        
        CREATE TABLE IF NOT EXISTS deuren_ramen (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type_omschrijving TEXT NOT NULL,
            breedte_cm INTEGER NOT NULL,
            hoogte_cm INTEGER NOT NULL,
            frame_kleuren TEXT NOT NULL,
            prijs_ex_btw REAL NOT NULL,
            opmerking TEXT
        );

        -- NIEUW: RAL naar HEX koppeling
        CREATE TABLE IF NOT EXISTS ral_kleuren (
            ral_code TEXT PRIMARY KEY,
            kleur_naam TEXT NOT NULL,
            hex_code TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS offertes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_name TEXT,
            terrace_height REAL,
            width REAL DEFAULT 5.0,
            depth REAL DEFAULT 3.0,
            
            -- Materialen, Kleuren & Prijzen
            frame_material TEXT,
            frame_color TEXT,
            frame_price REAL DEFAULT 0.0,
            
            top_pane_material TEXT,
            top_pane_color TEXT,
            top_pane_price REAL DEFAULT 0.0,
            
            top_side_panes_material TEXT,
            top_side_panes_color TEXT,
            top_side_panes_price REAL DEFAULT 0.0,
            
            left_pane_material TEXT,
            left_pane_color TEXT,
            left_pane_price REAL DEFAULT 0.0,
            
            right_pane_material TEXT,
            right_pane_color TEXT,
            right_pane_price REAL DEFAULT 0.0,
            
            front_panes_material TEXT,
            front_panes_color TEXT,
            front_panes_price REAL DEFAULT 0.0,
            
            -- Extra toebehoren als JSON tekst array
            artikelen_toebehoren TEXT, 
            artikelen_toebehoren_price REAL DEFAULT 0.0,
            
            -- Totaalprijzen
            total_buy_price REAL,
            total_sell_price REAL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    ''')

    print("Data invoeren...")

    # 3. Data invoegen
    cursor.executescript('''
        -- ==========================================
        -- RAL NAAR HEX KOPPELING
        -- ==========================================
        INSERT INTO ral_kleuren (ral_code, kleur_naam, hex_code) VALUES
        ('RAL 7016', 'Antracietgrijs', '#383E42'),
        ('RAL 9005', 'Gitzwart', '#0A0A0A'),
        ('RAL 9001', 'Crèmewit', '#FDF4E3');

        -- ==========================================
        -- OVERKAPPEN (POLYCARBONAAT & GLAS)
        -- ==========================================
        INSERT INTO overkapping_prijzen (model, dakbedekking, breedte_cm, diepte_cm, frame_kleuren, prijs_ex_btw) VALUES
        ('Standaard Overkapping', 'Polycarbonaat Opaal/Helder 16mm', 306, 206, 'RAL 7016, RAL 9005, RAL 9001', 784.00),
        ('Standaard Overkapping', 'Polycarbonaat Opaal/Helder 16mm', 406, 206, 'RAL 7016, RAL 9005, RAL 9001', 950.00),
        ('Standaard Overkapping', 'Glas Helder 8.76mm', 306, 206, 'RAL 7016, RAL 9005, RAL 9001', 1068.00),
        ('Standaard Overkapping', 'Glas Helder 8.76mm', 406, 206, 'RAL 7016, RAL 9005, RAL 9001', 1341.00);
        -- (Ter referentie ingekort voor leesbaarheid, voeg hier eventueel de overige maten toe zoals in je eerdere script)

        -- ==========================================
        -- DAKMATERIALEN
        -- ==========================================
        INSERT INTO artikelen_toebehoren (categorie, omschrijving, beschikbare_kleuren, eenheid, prijs_ex_btw) VALUES
        ('Dakmateriaal', 'Polycarbonaat 16 mm', 'Opaal / Helder', 'per m2', 20.35),
        ('Dakmateriaal', '4.4.2 Gelaagd Glas', 'Helder', 'per m2', 45.00);

        -- ==========================================
        -- PROFIELEN & FRAMES
        -- ==========================================
        INSERT INTO artikelen_toebehoren (categorie, omschrijving, beschikbare_kleuren, eenheid, prijs_ex_btw) VALUES
        ('Profielen', 'Goot', 'RAL 7016, RAL 9005, RAL 9001', 'per meter', 74.25),
        ('Profielen', 'Staander 250 cm', 'RAL 7016, RAL 9005, RAL 9001', 'per stuk', 110.00);

        -- ==========================================
        -- GLAZEN SCHUIFWANDEN
        -- ==========================================
        INSERT INTO glazen_schuifwanden (glas_type, aantal_sporen, profiel_kleuren, systeem_prijs, bovenrail_lengte_cm, onderrail_lengte_cm) VALUES
        ('Helder', 2, 'RAL 7016, RAL 9005, RAL 9001', 320.00, 200, 200),
        ('Helder', 3, 'RAL 7016, RAL 9005, RAL 9001', 480.00, 300, 300);

        -- ==========================================
        -- DEUREN & RAMEN
        -- ==========================================
        INSERT INTO deuren_ramen (type_omschrijving, breedte_cm, hoogte_cm, frame_kleuren, prijs_ex_btw, opmerking) VALUES
        ('Aluminium Deur', 100, 200, 'RAL 7016, RAL 9005, RAL 9001', 600.00, 'Maatwerk meerprijs 20%');
    ''')

    # Opslaan en sluiten
    conn.commit()
    print("Database succesvol aangemaakt!")

    # 4. Test Queries uitvoeren
    print("\n--- TEST QUERIES ---")
    
    cursor.execute("SELECT * FROM ral_kleuren")
    kleuren = cursor.fetchall()
    print("Opgeslagen RAL kleuren:")
    for kleur in kleuren:
        print(f" - {kleur[0]}: {kleur[1]} (HEX: {kleur[2]})")

    conn.close()

if __name__ == "__main__":
    setup_complete_database()
