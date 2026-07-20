from ursina import *
from ursina.prefabs.dropdown_menu import DropdownMenu, DropdownMenuButton
import database

class SplitUI:
    def __init__(self, entities, start_pos, start_rot):
        self.entities = entities
        self.start_pos = start_pos
        self.start_rot = start_rot
        self.is_maximized = False
        
        # Save exact starting positions so scaling logic has a fixed anchor
        self.terrace_start_x = entities['terrace'].x  
        self.terrace_start_y = entities['terrace'].y
        self.terrace_start_z = entities['terrace'].z
        
        self.house_start_scale = 1.0
        self.house_start_z = entities['house'].z
        self.house_start_y = entities['house'].y
        
        # Load DB Materials
        self.db_materials = database.get_materials()

        # ----------------------------------------------------
        # FULL SIDEBAR UI (Top to Bottom Docked Right)
        # ----------------------------------------------------
        self.window_ent = Entity(parent=camera.ui)
        self.sidebar_width = 0.55
        self.sidebar_center = -0.275 # Local X center inside the sidebar
        
        # Base backgrounds extending from top to bottom
        self.bg = Entity(parent=self.window_ent, model='quad', color=color.hex('#111111'), scale=(self.sidebar_width, 1.0), origin=(0.5, 0), z=1)
        self.header_bg = Entity(parent=self.window_ent, model='quad', color=color.hex('#1A1A1A'), scale=(self.sidebar_width, 0.08), origin=(0.5, 0), y=0.46, z=0.8)
        self.footer_bg = Entity(parent=self.window_ent, model='quad', color=color.hex('#1A1A1A'), scale=(self.sidebar_width, 0.1), origin=(0.5, 0), y=-0.45, z=0.8)
        
        self.tabs = ['Size', 'Materials', 'Panes', 'Database']
        self.current_tab_index = 0
        self.tab_buttons = []
        self.panels = []

        # Create Top Tabs
        for i, tab_name in enumerate(self.tabs):
            btn = Button(
                parent=self.window_ent, text=tab_name, scale=(0.12, 0.06),
                position=(-0.48 + (i * 0.13), 0.46), color=color.hex('#222222'),
                highlight_color=color.hex('#333333'), pressed_color=color.hex('#555555'),
                on_click=Func(self.switch_tab, i), z=0
            )
            self.tab_buttons.append(btn)

        self.dim_panel = Entity(parent=self.window_ent, enabled=True, z=0)
        self.mat_panel = Entity(parent=self.window_ent, enabled=False, z=0)
        self.door_panel = Entity(parent=self.window_ent, enabled=False, z=0)
        self.db_panel = Entity(parent=self.window_ent, enabled=False, z=0)
        self.panels = [self.dim_panel, self.mat_panel, self.door_panel, self.db_panel]

        self.build_dimensions_tab()
        self.build_materials_tab()
        self.build_panes_tab()
        self.build_database_tab()

        self.next_btn = Button(
            parent=self.window_ent, text='Next Step ->', scale=(0.4, 0.06), position=(self.sidebar_center, -0.45),
            color=color.azure, on_click=self.next_tab, z=0
        )

        self.highlight_active_tab()

    def build_dimensions_tab(self):
        Text("Width (m):", parent=self.dim_panel, origin=(0.5, 0), position=(-0.35, 0.2))
        self.width_input = InputField(parent=self.dim_panel, default_value='5.0', position=(-0.15, 0.2), scale=(0.15, 0.05))
        
        Text("Height (m):", parent=self.dim_panel, origin=(0.5, 0), position=(-0.35, 0.1))
        self.height_input = InputField(parent=self.dim_panel, default_value='2.0', position=(-0.15, 0.1), scale=(0.15, 0.05))
        
        Text("Depth (m):", parent=self.dim_panel, origin=(0.5, 0), position=(-0.35, 0.0))
        self.depth_input = InputField(parent=self.dim_panel, default_value='3.0', position=(-0.15, 0.0), scale=(0.15, 0.05))
        
        Button(parent=self.dim_panel, text='Apply Exact Scaling', scale=(0.4, 0.06), position=(self.sidebar_center, -0.15), color=color.dark_gray, on_click=self.apply_scale)

    def build_materials_tab(self):
        Text("Terrace Frame Material:", parent=self.mat_panel, position=(self.sidebar_center, 0.25), origin=(0, 0))
        self.mat_dropdown = DropdownMenu(text='Select Frame...', parent=self.mat_panel, position=(self.sidebar_center, 0.18), scale=(0.35, 0.05), buttons=[
            DropdownMenuButton(mat[0], on_click=Func(self.apply_frame_color, mat[1])) for mat in self.db_materials
        ])
        
        Text("Roof & Pane Glass Material:", parent=self.mat_panel, position=(self.sidebar_center, 0.05), origin=(0, 0))
        self.roof_dropdown = DropdownMenu(text='Select Glass...', parent=self.mat_panel, position=(self.sidebar_center, -0.02), scale=(0.35, 0.05), buttons=[
            DropdownMenuButton(mat[0], on_click=Func(self.apply_pane_material, mat[0], mat[1])) for mat in self.db_materials
        ])

    def build_panes_tab(self):
        Text("Enclosure Panes:", parent=self.door_panel, position=(self.sidebar_center, 0.3), origin=(0, 0))
        self.left_pane_btn = Button(parent=self.door_panel, text='Side Left: OFF', scale=(0.35, 0.05), position=(self.sidebar_center, 0.22), color=color.dark_gray, on_click=Func(self.toggle_entity, 'left_pane', 'Side Left'))
        self.right_pane_btn = Button(parent=self.door_panel, text='Side Right: OFF', scale=(0.35, 0.05), position=(self.sidebar_center, 0.15), color=color.dark_gray, on_click=Func(self.toggle_entity, 'right_pane', 'Side Right'))
        self.front_panel_left_btn = Button(parent=self.door_panel, text='Front Left: OFF', scale=(0.35, 0.05), position=(self.sidebar_center, 0.08), color=color.dark_gray, on_click=Func(self.toggle_entity, 'front_panel_left', 'Front Left'))
        self.front_panel_right_btn = Button(parent=self.door_panel, text='Front Right: OFF', scale=(0.35, 0.05), position=(self.sidebar_center, 0.01), color=color.dark_gray, on_click=Func(self.toggle_entity, 'front_panel_right', 'Front Right'))

        Text("Doors Configuration:", parent=self.door_panel, position=(self.sidebar_center, -0.1), origin=(0, 0))
        self.door_btn = Button(parent=self.door_panel, text='Add Door: OFF', scale=(0.35, 0.05), position=(self.sidebar_center, -0.18), color=color.dark_gray, on_click=Func(self.toggle_entity, 'door', 'Add Door'))
        self.placement_dropdown = DropdownMenu(text='Door: Left Front', parent=self.door_panel, position=(self.sidebar_center, -0.25), scale=(0.35, 0.05), buttons=(
            DropdownMenuButton('Left Front', on_click=Func(self.move_door, -8.92, 9.5)),
            DropdownMenuButton('Right Front', on_click=Func(self.move_door, -8.92, 5.5)),
            DropdownMenuButton('Split Left', on_click=Func(self.move_door, -11.0, 7.70)),
            DropdownMenuButton('Split Right', on_click=Func(self.move_door, -6.5, 7.70))
        ))

    def build_database_tab(self):
        Text("Add New Material", parent=self.db_panel, scale=1.2, position=(self.sidebar_center, 0.3), origin=(0, 0))
        
        Text("Name:", parent=self.db_panel, origin=(0.5, 0), position=(-0.35, 0.15))
        self.new_mat_name = InputField(parent=self.db_panel, position=(-0.15, 0.15), scale=(0.2, 0.05))
        
        Text("Hex Color:", parent=self.db_panel, origin=(0.5, 0), position=(-0.35, 0.05))
        self.new_mat_color = InputField(parent=self.db_panel, position=(-0.15, 0.05), scale=(0.2, 0.05))
        
        Text("Price (m³):", parent=self.db_panel, origin=(0.5, 0), position=(-0.35, -0.05))
        self.new_mat_price = InputField(parent=self.db_panel, position=(-0.15, -0.05), scale=(0.2, 0.05))
        
        Button(parent=self.db_panel, text='Save to DB', scale=(0.3, 0.06), position=(self.sidebar_center, -0.20), color=color.green, on_click=self.save_material)

    # --- Navigation Logic ---
    def switch_tab(self, index):
        self.panels[self.current_tab_index].enabled = False
        self.current_tab_index = index
        self.panels[self.current_tab_index].enabled = True
        self.highlight_active_tab()

    def next_tab(self):
        next_idx = (self.current_tab_index + 1) % len(self.tabs)
        self.switch_tab(next_idx)

    def highlight_active_tab(self):
        for i, btn in enumerate(self.tab_buttons):
            btn.color = color.hex('#444444') if i == self.current_tab_index else color.hex('#222222')

    # --- Math & Scaling System ---
    def apply_scale(self):
        try:
            meters_w, meters_h, meters_d = float(self.width_input.text), float(self.height_input.text), float(self.depth_input.text)
            
            # Base terrace sizes are 5.0w x 2.0h x 3.0d at a baseline 1.2 scale factor
            scale_step = 0.024
            scale_w = max(0.1, 1.2 + (round((meters_w - 5.0) / 0.1) * scale_step))
            scale_h = max(0.1, 1.2 + (round((meters_h - 2.0) / 0.1) * scale_step))
            scale_d = max(0.1, 1.2 + (round((meters_d - 3.0) / 0.1) * scale_step))
            
            pane_keys = ['terrace', 'terrace_top', 'left_pane', 'right_pane', 'front_panel_left', 'front_panel_right']
            
            # 1. Apply Size Expansion
            for key in pane_keys:
                self.entities[key].scale = (scale_w, scale_h, scale_d)

            # 2. Positional Directional Enforcement
            # Height grows UPWARD (+Y)
            y_offset = (scale_h - 1.2) * 1.5
            
            # Width grows LEFT (+Z based on model rotation orientation)
            z_offset = (scale_w - 1.2) * 4.5
            
            # Depth grows OUTWARDS away from the house wall (-X)
            x_offset = (scale_d - 1.2) * 4.5
            
            for key in pane_keys:
                self.entities[key].y = self.terrace_start_y + y_offset
                self.entities[key].z = self.terrace_start_z + z_offset
                self.entities[key].x = self.terrace_start_x - x_offset

            # 3. Dynamic House Scaling Checks (Height only)
            house_scale_y = self.house_start_scale
            
            # Check: Did terrace height get close to the roof? (Threshold raised to 3.2m)
            if meters_h > 3.2:
                house_scale_y += (meters_h - 3.2) * 0.2 

            # Keep the house completely grounded by locking it to its start positions
            self.entities['house'].y = self.house_start_y
            self.entities['house'].z = self.house_start_z
            self.entities['house'].scale = (self.house_start_scale, house_scale_y, self.house_start_scale)

        except ValueError:
            pass

    def apply_frame_color(self, hex_code):
        c = color.hex(hex_code)
        self.entities['terrace'].color = c
        for child in self.entities['terrace'].children:
            child.color = c

    def apply_pane_material(self, mat_name, hex_code):
        base_color = color.hex(hex_code)
        is_transparent = 'Glass' in mat_name or 'Plastic' in mat_name
        alpha_val = 0.4 if 'Glass' in mat_name else (0.8 if 'Plastic' in mat_name else 1.0)
        final_color = color.rgba(base_color.r * 255, base_color.g * 255, base_color.b * 255, int(alpha_val * 255))

        pane_keys = ['terrace_top', 'left_pane', 'right_pane', 'front_panel_left', 'front_panel_right']
        for key in pane_keys:
            entity = self.entities[key]
            entity.color = final_color
            entity.transparent = is_transparent
            for child in entity.children:
                child.color = final_color
                child.transparent = is_transparent

    def toggle_entity(self, entity_key, btn_prefix):
        entity = self.entities[entity_key]
        entity.enabled = not entity.enabled
        
        target_btn = getattr(self, f"{entity_key}_btn", None)
        if target_btn:
            target_btn.text = f'{btn_prefix}: {"ON" if entity.enabled else "OFF"}'
            target_btn.color = color.green if entity.enabled else color.dark_gray

    def move_door(self, x, z):
        self.entities['door'].position = (x, 1.2, z)
        self.entities['door'].rotation_y = 90 if x == -8.92 else 0

    def save_material(self):
        database.add_material(self.new_mat_name.text, self.new_mat_color.text, self.new_mat_price.text)
        self.db_materials = database.get_materials()
        self.new_mat_name.text = ''
        self.new_mat_color.text = ''
        self.new_mat_price.text = ''

    def update_layout(self):
        # Anchor the master window perfectly to the top right screen edge
        self.window_ent.x = window.top_right.x
