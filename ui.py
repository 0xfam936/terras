from ursina import *
from ursina.prefabs.dropdown_menu import DropdownMenu, DropdownMenuButton
import sqlite3
import os
from panda3d.core import Filename
from exporter import generate_word_offerte  # Your Word document generator

class SplitUI:
    def __init__(self, entities, start_pos, start_rot):
        self.entities = entities
        self.start_pos = start_pos
        self.start_rot = start_rot
        
        # 1. Connect directly to the complete setup database
        self.db_conn = sqlite3.connect('vira_pricing_complete.db')
        self.db_materials = self.fetch_materials_from_db()

        self.current_frame_mat = 'RAL 7016 Antraciet'
        self.current_top_mat = 'Polycarbonaat Opaal/Helder 16mm'
        self.current_top_side_mat = 'Polycarbonaat Opaal/Helder 16mm' # Isolated top side pane
        self.current_side_mat = 'Glas Helder 8.76mm'
        self.calculated_price = 0.0

        self.window_ent = Entity(parent=camera.ui)
        self.sidebar_width = 0.55
        self.sidebar_center = -0.275 
        
        self.bg = Entity(parent=self.window_ent, model='quad', color=color.hex('#111111'), scale=(self.sidebar_width, 1.0), origin=(0.5, 0), z=1)
        self.header_bg = Entity(parent=self.window_ent, model='quad', color=color.hex('#1A1A1A'), scale=(self.sidebar_width, 0.08), origin=(0.5, 0), y=0.46, z=0.8)
        
        self.tabs = ['Size', 'Materials', 'Panes', 'Offerte']
        self.current_tab_index = 0
        self.tab_buttons = []
        
        self.dim_panel = Entity(parent=self.window_ent, enabled=True, z=0)
        self.mat_panel = Entity(parent=self.window_ent, enabled=False, z=0)
        self.door_panel = Entity(parent=self.window_ent, enabled=False, z=0)
        self.offerte_panel = Entity(parent=self.window_ent, enabled=False, z=0)
        
        self.panels = [self.dim_panel, self.mat_panel, self.door_panel, self.offerte_panel]

        for i, tab_name in enumerate(self.tabs):
            btn = Button(
                parent=self.window_ent, 
                text=tab_name, 
                scale=(0.12, 0.06),
                position=(-0.52 + (i * 0.13), 0.46),
                color=color.hex('#222222'),
                on_click=Func(self.switch_tab, i), 
                z=0
            )
            self.tab_buttons.append(btn)

        self.build_dimensions_tab()
        self.build_materials_tab()
        self.build_panes_tab()
        self.build_offerte_tab()
        self.highlight_active_tab()
        
        # Initial calculation
        self.auto_calculate()

    def fetch_materials_from_db(self):
        cursor = self.db_conn.cursor()
        
        # Fetch RAL colors
        cursor.execute("SELECT ral_code || ' ' || kleur_naam, hex_code FROM ral_kleuren")
        ral_colors = cursor.fetchall()
        
        # Adding standard transparent options since they aren't in ral_kleuren
        transparent_mats = [
            ('Polycarbonaat Opaal/Helder 16mm', '#FFFFFF'),
            ('Glas Helder 8.76mm', '#CCFFFF')
        ]
        return ral_colors + transparent_mats

    def switch_tab(self, index):
        self.panels[self.current_tab_index].enabled = False
        self.current_tab_index = index
        self.panels[self.current_tab_index].enabled = True
        self.highlight_active_tab()

    def highlight_active_tab(self):
        for i, btn in enumerate(self.tab_buttons):
            btn.color = color.hex('#444444') if i == self.current_tab_index else color.hex('#222222')

    def build_dimensions_tab(self):
        Text("Width (m):", parent=self.dim_panel, position=(-0.4, 0.2))
        self.width_input = InputField(parent=self.dim_panel, default_value='5.0', position=(-0.15, 0.2), scale=(0.15, 0.05))
        self.width_input.on_value_changed = self.on_dimension_change
        
        Text("Height (m):", parent=self.dim_panel, position=(-0.4, 0.1))
        self.height_input = InputField(parent=self.dim_panel, default_value='2.0', position=(-0.15, 0.1), scale=(0.15, 0.05))
        self.height_input.on_value_changed = self.on_dimension_change

        Text("Depth (m):", parent=self.dim_panel, position=(-0.4, 0.0))
        self.depth_input = InputField(parent=self.dim_panel, default_value='3.0', position=(-0.15, 0.0), scale=(0.15, 0.05))
        self.depth_input.on_value_changed = self.on_dimension_change

    def on_dimension_change(self):
        try:
            width_val = float(self.width_input.text)
            
            # 2. Logic: automatically add or remove middle pole based on 4m width
            if 'middle_pole' in self.entities:
                if width_val >= 4.0:
                    self.entities['middle_pole'].enabled = True
                else:
                    self.entities['middle_pole'].enabled = False
                    
            self.auto_calculate()
        except ValueError:
            pass # Ignore incomplete typing

    def build_materials_tab(self):
        Text("Frame Material:", parent=self.mat_panel, position=(self.sidebar_center, 0.3), origin=(0,0))
        DropdownMenu(text='Select Frame', parent=self.mat_panel, position=(self.sidebar_center, 0.25), scale=(0.35, 0.05), buttons=[
            DropdownMenuButton(mat[0], on_click=Func(self.apply_material, 'frame', mat[0], mat[1])) for mat in self.db_materials if 'RAL' in mat[0]
        ])

        Text("Top Roof Pane:", parent=self.mat_panel, position=(self.sidebar_center, 0.15), origin=(0,0))
        DropdownMenu(text='Select Roof', parent=self.mat_panel, position=(self.sidebar_center, 0.10), scale=(0.35, 0.05), buttons=[
            DropdownMenuButton(mat[0], on_click=Func(self.apply_material, 'top', mat[0], mat[1])) for mat in self.db_materials if 'RAL' not in mat[0]
        ])

        # 3. Isolated Top Side Pane Material Selection
        Text("Top Side Pane:", parent=self.mat_panel, position=(self.sidebar_center, 0.0), origin=(0,0))
        DropdownMenu(text='Select Top Side', parent=self.mat_panel, position=(self.sidebar_center, -0.05), scale=(0.35, 0.05), buttons=[
            DropdownMenuButton(mat[0], on_click=Func(self.apply_material, 'top_side', mat[0], mat[1])) for mat in self.db_materials if 'RAL' not in mat[0]
        ])

        Text("Side Panels:", parent=self.mat_panel, position=(self.sidebar_center, -0.15), origin=(0,0))
        DropdownMenu(text='Select Sides', parent=self.mat_panel, position=(self.sidebar_center, -0.20), scale=(0.35, 0.05), buttons=[
            DropdownMenuButton(mat[0], on_click=Func(self.apply_material, 'side', mat[0], mat[1])) for mat in self.db_materials if 'RAL' not in mat[0]
        ])

    def build_panes_tab(self):
        self.left_pane_btn = Button(parent=self.door_panel, text='Side Left: OFF', scale=(0.35, 0.05), position=(self.sidebar_center, 0.22), color=color.dark_gray, on_click=Func(self.toggle_entity, 'left_pane', 'Side Left'))
        self.right_pane_btn = Button(parent=self.door_panel, text='Side Right: OFF', scale=(0.35, 0.05), position=(self.sidebar_center, 0.15), color=color.dark_gray, on_click=Func(self.toggle_entity, 'right_pane', 'Side Right'))
        self.front_panel_left_btn = Button(parent=self.door_panel, text='Front Left: OFF', scale=(0.35, 0.05), position=(self.sidebar_center, 0.08), color=color.dark_gray, on_click=Func(self.toggle_entity, 'front_panel_left', 'Front Left'))
        self.front_panel_right_btn = Button(parent=self.door_panel, text='Front Right: OFF', scale=(0.35, 0.05), position=(self.sidebar_center, 0.01), color=color.dark_gray, on_click=Func(self.toggle_entity, 'front_panel_right', 'Front Right'))

    def build_offerte_tab(self):
        Text("Client Name:", parent=self.offerte_panel, position=(-0.4, 0.2))
        self.client_input = InputField(parent=self.offerte_panel, position=(-0.1, 0.2), scale=(0.25, 0.05))
        
        Text("Weight (kg):", parent=self.offerte_panel, position=(-0.4, 0.1))
        self.weight_input = InputField(parent=self.offerte_panel, default_value='200', position=(-0.1, 0.1), scale=(0.25, 0.05))

        self.price_text = Text("Est. Total: €0.00", parent=self.offerte_panel, position=(self.sidebar_center, -0.05), origin=(0,0), scale=1.5, color=color.green)

        Button(parent=self.offerte_panel, text='Save & Calc Price', scale=(0.4, 0.06), position=(self.sidebar_center, -0.15), color=color.dark_gray, on_click=self.save_offerte_to_db)
        Button(parent=self.offerte_panel, text='Generate Word Offerte', scale=(0.4, 0.08), position=(self.sidebar_center, -0.25), color=color.azure, on_click=self.export_offerte)
        self.export_status = Text("", parent=self.offerte_panel, position=(self.sidebar_center, -0.35), origin=(0,0), color=color.yellow)

    def apply_material(self, category, mat_name, hex_code):
        is_transparent = 'Glas' in mat_name or 'Polycarbonaat' in mat_name
        alpha_val = 0.4 if 'Glas' in mat_name else (0.8 if 'Polycarbonaat' in mat_name else 1.0)
        
        if category == 'frame':
            self.current_frame_mat = mat_name
            for part in ['terrace', 'backpoles', 'frontpole', 'middle_pole']:
                if part in self.entities:
                    self._apply_recursively(self.entities[part], hex_code, False, 1.0)
        
        elif category == 'top':
            self.current_top_mat = mat_name
            if 'terrace_top' in self.entities:
                self._apply_recursively(self.entities['terrace_top'], hex_code, is_transparent, alpha_val)
        
        elif category == 'top_side':
            self.current_top_side_mat = mat_name
            if 'top_side_pane' in self.entities:
                self._apply_recursively(self.entities['top_side_pane'], hex_code, is_transparent, alpha_val)
        
        elif category == 'side':
            self.current_side_mat = mat_name
            for key in ['left_pane', 'right_pane', 'front_panel_left', 'front_panel_right']:
                if key in self.entities:
                    self._apply_recursively(self.entities[key], hex_code, is_transparent, alpha_val)

        # Recalculate price dynamically when material changes
        self.auto_calculate()

    def _apply_recursively(self, entity, hex_code, is_transparent, alpha_val):
        entity.color = color.hex(hex_code)
        if is_transparent:
            entity.transparent = True
            entity.alpha = alpha_val
            entity.unlit = True
            entity.double_sided = True
        for child in entity.children:
            self._apply_recursively(child, hex_code, is_transparent, alpha_val)

    def toggle_entity(self, entity_key, btn_prefix):
        entity = self.entities[entity_key]
        entity.enabled = not entity.enabled
        target_btn = getattr(self, f"{entity_key}_btn", None)
        if target_btn:
            target_btn.text = f'{btn_prefix}: {"ON" if entity.enabled else "OFF"}'
            target_btn.color = color.green if entity.enabled else color.dark_gray
            
        self.auto_calculate()

    def auto_calculate(self):
        try:
            w = float(self.width_input.text)
            d = float(self.depth_input.text)
            
            # Base price calculation (adjust math per your business logic)
            base_sqm = w * d
            price = base_sqm * 100 
            
            if 'Glas' in self.current_top_mat:
                price += (base_sqm * 45) # Glas price
            else:
                price += (base_sqm * 20.35) # Poly price
                
            if w >= 4.0:
                price += 110 # Staander price for middle pole

            self.calculated_price = price
            self.price_text.text = f"Est. Total: €{self.calculated_price:.2f}"
        except ValueError:
            pass

    def save_offerte_to_db(self):
        client = self.client_input.text or "Unknown Client"
        
        cursor = self.db_conn.cursor()
        cursor.execute('''
            INSERT INTO offertes (
                client_name, terrace_height, width, depth, 
                frame_material, top_pane_material, top_side_panes_material, left_pane_material, total_sell_price
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            client, self.height_input.text, self.width_input.text, self.depth_input.text,
            self.current_frame_mat, self.current_top_mat, self.current_top_side_mat, self.current_side_mat, self.calculated_price
        ))
        self.db_conn.commit()
        self.price_text.text = f"Saved: €{self.calculated_price:.2f}"

    def export_offerte(self):
        self.save_offerte_to_db()
        client = self.client_input.text or "Unknown Client"
        
        self.entities['house'].enabled = False
        camera.ui.enabled = False
        
        img_filename = "terrace_preview.png"
        img_path = os.path.abspath(img_filename)
        
        base.graphicsEngine.renderFrame()
        base.graphicsEngine.renderFrame()
        base.win.saveScreenshot(Filename(img_path))
        
        self.entities['house'].enabled = True
        camera.ui.enabled = True

        export_dir = os.path.abspath("./exports")
        if not os.path.exists(export_dir):
            os.makedirs(export_dir)

        # Query the saved record 
        cursor = self.db_conn.cursor()
        cursor.execute("SELECT client_name, terrace_height, width, depth, total_sell_price FROM offertes ORDER BY id DESC LIMIT 1")
        latest = cursor.fetchone()
        
        if latest:
            generate_word_offerte(latest[0], latest[1], 200, latest[2], latest[3], latest[4], img_path, export_dir)
            self.export_status.text = f"Success!\nSaved in: {export_dir}"
            self.export_status.color = color.green
        else:
            self.export_status.text = "DB Save Error."
            self.export_status.color = color.red

    def update_layout(self):
        self.window_ent.x = window.top_right.x
