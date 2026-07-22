from ursina import *
from ursina.prefabs.dropdown_menu import DropdownMenu, DropdownMenuButton
import database

class SplitUI:
    def __init__(self, entities, start_pos, start_rot):
        self.entities = entities
        self.start_pos = start_pos
        self.start_rot = start_rot
        self.is_maximized = False
        
        self.terrace_start_x = entities['terrace'].x  
        self.terrace_start_y = entities['terrace'].y
        self.terrace_start_z = entities['terrace'].z
        
        self.house_start_scale = 1.0
        self.house_start_z = entities['house'].z
        self.house_start_y = entities['house'].y
        
        self.db_materials = database.get_materials()

        # Set default materials so the door logic has a baseline to work with
        self.current_pane_mat_name = 'Clear Glass'
        self.current_pane_hex = '#96B4DC'
        self.door_state = 'None'

        # ----------------------------------------------------
        # FULL SIDEBAR UI (Top to Bottom Docked Right)
        # ----------------------------------------------------
        self.window_ent = Entity(parent=camera.ui)
        self.sidebar_width = 0.55
        self.sidebar_center = -0.275 
        
        self.bg = Entity(parent=self.window_ent, model='quad', color=color.hex('#111111'), scale=(self.sidebar_width, 1.0), origin=(0.5, 0), z=1)
        self.header_bg = Entity(parent=self.window_ent, model='quad', color=color.hex('#1A1A1A'), scale=(self.sidebar_width, 0.08), origin=(0.5, 0), y=0.46, z=0.8)
        self.footer_bg = Entity(parent=self.window_ent, model='quad', color=color.hex('#1A1A1A'), scale=(self.sidebar_width, 0.1), origin=(0.5, 0), y=-0.45, z=0.8)
        
        self.tabs = ['Size', 'Materials', 'Panes', 'Database']
        self.current_tab_index = 0
        self.tab_buttons = []
        self.panels = []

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
        self.placement_dropdown = DropdownMenu(text='Door: None', parent=self.door_panel, position=(self.sidebar_center, -0.18), scale=(0.35, 0.05), buttons=(
            DropdownMenuButton('None', on_click=Func(self.set_door, 'None')),
            DropdownMenuButton('Left Front', on_click=Func(self.set_door, 'Left Front')),
            DropdownMenuButton('Right Front', on_click=Func(self.set_door, 'Right Front')),
            DropdownMenuButton('Left Side', on_click=Func(self.set_door, 'Left Side')),
            DropdownMenuButton('Right Side', on_click=Func(self.set_door, 'Right Side'))
        ))

        Text("Poles Configuration:", parent=self.door_panel, position=(self.sidebar_center, -0.26), origin=(0, 0))
        self.backpoles_btn = Button(parent=self.door_panel, text='Backpoles: OFF', scale=(0.35, 0.05), position=(self.sidebar_center, -0.33), color=color.dark_gray, on_click=Func(self.toggle_entity, 'backpoles', 'Backpoles'))
        self.frontpole_btn = Button(parent=self.door_panel, text='Frontpole: OFF', scale=(0.35, 0.05), position=(self.sidebar_center, -0.40), color=color.dark_gray, on_click=Func(self.toggle_entity, 'frontpole', 'Frontpole'))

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
            
            scale_step = 0.024
            scale_w = max(0.1, 1.2 + (round((meters_w - 5.0) / 0.1) * scale_step))
            scale_h = max(0.1, 1.2 + (round((meters_h - 2.0) / 0.1) * scale_step))
            scale_d = max(0.1, 1.2 + (round((meters_d - 3.0) / 0.1) * scale_step))
            
            pane_keys = ['terrace', 'terrace_top', 'top_side_pane', 'left_pane', 'right_pane', 'front_panel_left', 'front_panel_right', 'backpoles', 'frontpole']
            
            for key in pane_keys:
                self.entities[key].scale = (scale_w, scale_h, scale_d)

            y_offset = (scale_h - 1.2) * 1.5
            z_offset = (scale_w - 1.2) * 4.5
            x_offset = (scale_d - 1.2) * 4.5
            
            for key in pane_keys:
                self.entities[key].y = self.terrace_start_y + y_offset
                self.entities[key].z = self.terrace_start_z + z_offset
                self.entities[key].x = self.terrace_start_x - x_offset

            house_scale_y = self.house_start_scale
            if meters_h > 3.2:
                house_scale_y += (meters_h - 3.2) * 0.2 

            self.entities['house'].y = self.house_start_y
            self.entities['house'].z = self.house_start_z
            # FIX: Applies the uniform scale so the house won't stretch or warp the textures 
            self.entities['house'].scale = (house_scale_y, house_scale_y, house_scale_y)
        except ValueError:
            pass

    # --- Materials & Visuals ---
    def apply_frame_color(self, hex_code):
        c = color.hex(hex_code)
        frame_parts = ['terrace', 'backpoles', 'frontpole']
        for part in frame_parts:
            self.entities[part].color = c
            for child in self.entities[part].children:
                child.color = c

    def apply_pane_material(self, mat_name, hex_code):
        self.current_pane_mat_name = mat_name
        self.current_pane_hex = hex_code
        self.refresh_pane_materials()

    def set_door(self, door_pos):
        self.door_state = door_pos
        self.placement_dropdown.text = f'Door: {door_pos}'
        self.refresh_pane_materials()

    def refresh_pane_materials(self):
        base_color = color.hex(self.current_pane_hex)
        is_transparent = 'Glass' in self.current_pane_mat_name or 'Plastic' in self.current_pane_mat_name
        alpha_val = 0.4 if 'Glass' in self.current_pane_mat_name else (0.8 if 'Plastic' in self.current_pane_mat_name else 1.0)
        
        normal_color = color.rgba(base_color.r * 255, base_color.g * 255, base_color.b * 255, int(alpha_val * 255))
        
        # 1. Create the black line indicator if it doesn't exist yet
        if not hasattr(self, 'door_line'):
            self.door_line = Entity(model='cube', color=color.black, scale=(0.02, 1, 0.02), enabled=False)
            self.door_line.is_door_indicator = True 

        self.door_line.enabled = False
        
        # 2. Map the dropdown states to their respective entity keys
        door_mapping = {
            'Left Front': 'front_panel_left',
            'Right Front': 'front_panel_right',
            'Left Side': 'left_pane',
            'Right Side': 'right_pane'
        }

        pane_keys = ['terrace_top', 'top_side_pane', 'left_pane', 'right_pane', 'front_panel_left', 'front_panel_right']
        
        for key in pane_keys:
            entity = self.entities[key]
            
            # Apply normal color and transparency to ALL panes
            entity.color = normal_color
            entity.transparent = is_transparent
            
            for child in entity.children:
                if getattr(child, 'is_door_indicator', False): 
                    continue 
                child.color = normal_color
                child.transparent = is_transparent
                
            # 3. If this pane is selected as the door, attach and enable the black line
            if self.door_state in door_mapping and door_mapping[self.door_state] == key:
                self.door_line.parent = entity
                self.door_line.position = (0, 0, 0) 
                self.door_line.enabled = True

    def toggle_entity(self, entity_key, btn_prefix):
        entity = self.entities[entity_key]
        entity.enabled = not entity.enabled
        
        target_btn = getattr(self, f"{entity_key}_btn", None)
        if target_btn:
            target_btn.text = f'{btn_prefix}: {"ON" if entity.enabled else "OFF"}'
            target_btn.color = color.green if entity.enabled else color.dark_gray

    def save_material(self):
        database.add_material(self.new_mat_name.text, self.new_mat_color.text, self.new_mat_price.text)
        self.db_materials = database.get_materials()
        self.new_mat_name.text = ''
        self.new_mat_color.text = ''
        self.new_mat_price.text = ''

    def update_layout(self):
        self.window_ent.x = window.top_right.x
