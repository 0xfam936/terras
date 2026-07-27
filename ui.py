from ursina import *
from ursina.prefabs.dropdown_menu import DropdownMenu, DropdownMenuButton
import setup_database as database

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
        
        # Connect correctly with setup_database connection and fetch colors schema
        self.db_conn = database.create_and_populate_db("terras.db")
        self.db_colors = self.fetch_db_colors()

        self.current_pane_mat_name = 'Clear Glass'
        self.current_pane_hex = '#96B4DC'
        self.door_state = 'None'

        # Individual element-specific materials/colors
        self.element_materials = {
            'terrace': {'mat_name': 'Select Frame...', 'hex': '#383E42'},
            'backpoles': {'mat_name': 'Select Frame...', 'hex': '#383E42'},
            'front_pole_mid': {'mat_name': 'Select Frame...', 'hex': '#383E42'},
            'left_pane': {'mat_name': 'Select Glass...', 'hex': '#96B4DC'},
            'right_pane': {'mat_name': 'Select Glass...', 'hex': '#96B4DC'},
            'front_panel_left': {'mat_name': 'Select Glass...', 'hex': '#96B4DC'},
            'front_panel_right': {'mat_name': 'Select Glass...', 'hex': '#96B4DC'},
            'front_pane_no_pole': {'mat_name': 'Select Glass...', 'hex': '#96B4DC'},
            'terrace_top': {'mat_name': 'Select Glass...', 'hex': '#96B4DC'},
            'top_side_pane': {'mat_name': 'Select Glass...', 'hex': '#96B4DC'}
        }

        # ----------------------------------------------------
        # FULL SIDEBAR UI (Top to Bottom Docked Right)
        # ----------------------------------------------------
        self.window_ent = Entity(parent=camera.ui)
        self.sidebar_width = 0.55
        self.sidebar_center = -0.275 
        
        self.bg = Entity(parent=self.window_ent, model='quad', color=color.hex('#111111'), scale=(self.sidebar_width, 1.0), origin=(0.5, 0), z=1)
        self.header_bg = Entity(parent=self.window_ent, model='quad', color=color.hex('#1A1A1A'), scale=(self.sidebar_width, 0.08), origin=(0.5, 0), y=0.46, z=0.8)
        self.footer_bg = Entity(parent=self.window_ent, model='quad', color=color.hex('#1A1A1A'), scale=(self.sidebar_width, 0.1), origin=(0.5, 0), y=-0.45, z=0.8)
        
        self.tabs = ['Model', 'Materials', 'Panes', 'Database']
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

        self.build_model_tab()
        self.build_materials_tab()
        self.build_panes_tab()
        self.build_database_tab()

        self.next_btn = Button(
            parent=self.window_ent, text='Next Step ->', scale=(0.4, 0.06), position=(self.sidebar_center, -0.45),
            color=color.azure, on_click=self.next_tab, z=0
        )

        self.highlight_active_tab()
        self.apply_scale()

    def fetch_db_colors(self):
        cursor = self.db_conn.cursor()
        cursor.execute("SELECT color_name, ral_code, hex_code FROM frame_colors")
        rows = cursor.fetchall()
        return [(f"{row[0]} ({row[1]})", row[2]) for row in rows]

    def fetch_db_roof_panes(self):
        cursor = self.db_conn.cursor()
        cursor.execute("SELECT material, description FROM roof_panes")
        rows = cursor.fetchall()
        return [f"{row[0]} ({row[1]})" for row in rows]

    def build_model_tab(self):
        Text("Width (cm):", parent=self.dim_panel, origin=(0.5, 0), position=(-0.35, 0.35))
        self.width_input = InputField(parent=self.dim_panel, default_value='306', position=(-0.15, 0.35), scale=(0.15, 0.05))
        
        Text("Height (cm):", parent=self.dim_panel, origin=(0.5, 0), position=(-0.35, 0.28))
        self.height_input = InputField(parent=self.dim_panel, default_value='200', position=(-0.15, 0.28), scale=(0.15, 0.05))
        
        Text("Depth (cm):", parent=self.dim_panel, origin=(0.5, 0), position=(-0.35, 0.21))
        self.depth_input = InputField(parent=self.dim_panel, default_value='206', position=(-0.15, 0.21), scale=(0.15, 0.05))
        
        Button(parent=self.dim_panel, text='Apply', scale=(0.4, 0.06), position=(self.sidebar_center, 0.14), color=color.dark_gray, on_click=self.apply_scale)
        
        Text("Structure Elements & Panels:", parent=self.dim_panel, position=(self.sidebar_center, 0.12), origin=(0, 0))
        
        self.backpoles_btn = Button(parent=self.dim_panel, text='Back Poles: OFF', scale=(0.35, 0.045), position=(self.sidebar_center, 0.06), color=color.dark_gray, on_click=Func(self.toggle_entity, 'backpoles', 'Back Poles'))
        self.left_pane_btn = Button(parent=self.dim_panel, text='Left Panel: OFF', scale=(0.35, 0.045), position=(self.sidebar_center, 0.00), color=color.dark_gray, on_click=Func(self.toggle_entity, 'left_pane', 'Left Panel'))
        self.right_pane_btn = Button(parent=self.dim_panel, text='Right Panel: OFF', scale=(0.35, 0.045), position=(self.sidebar_center, -0.06), color=color.dark_gray, on_click=Func(self.toggle_entity, 'right_pane', 'Right Panel'))
        self.front_panel_left_btn = Button(parent=self.dim_panel, text='Front Left Panel: OFF', scale=(0.35, 0.045), position=(self.sidebar_center, -0.12), color=color.dark_gray, on_click=Func(self.toggle_front_split, 'front_panel_left', 'Front Left Panel'))
        self.front_panel_right_btn = Button(parent=self.dim_panel, text='Front Right Panel: OFF', scale=(0.35, 0.045), position=(self.sidebar_center, -0.18), color=color.dark_gray, on_click=Func(self.toggle_front_split, 'front_panel_right', 'Front Right Panel'))
        
        self.front_pane_no_pole_btn = Button(parent=self.dim_panel, text='Front Panel (No Poles): OFF', scale=(0.35, 0.045), position=(self.sidebar_center, -0.24), color=color.dark_gray, on_click=Func(self.toggle_front_no_pole))
        
        self.update_no_pole_button_visibility(306.0)

    def sync_button_states(self):
        mappings = [
            ('backpoles', [getattr(self, 'backpoles_btn', None), getattr(self, 'pane_backpoles_btn', None)], 'Back Poles'),
            ('left_pane', [getattr(self, 'left_pane_btn', None), getattr(self, 'pane_left_btn', None)], 'Left Panel'),
            ('right_pane', [getattr(self, 'right_pane_btn', None), getattr(self, 'pane_right_btn', None)], 'Right Panel'),
            ('front_panel_left', [getattr(self, 'front_panel_left_btn', None), getattr(self, 'pane_front_left_btn', None)], 'Front Left Panel'),
            ('front_panel_right', [getattr(self, 'front_panel_right_btn', None), getattr(self, 'pane_front_right_btn', None)], 'Front Right Panel'),
            ('front_pane_no_pole', [getattr(self, 'front_pane_no_pole_btn', None)], 'Front Panel (No Poles)')
        ]
        for entity_key, btn_list, prefix in mappings:
            if entity_key in self.entities:
                is_on = self.entities[entity_key].enabled
                for btn in btn_list:
                    if btn:
                        btn.text = f'{prefix}: {"ON" if is_on else "OFF"}'
                        btn.color = color.green if is_on else color.dark_gray
        
        self.update_material_row_visibility()

    def build_materials_tab(self):
        self.mat_title_text = Text("Per-Element Material Selection:", parent=self.mat_panel, position=(self.sidebar_center, 0.40), origin=(0, 0))

        roof_pane_options = self.fetch_db_roof_panes()

        element_rows = [
            ('Main Frame & Poles', 'terrace'),
            ('Roof Top', 'terrace_top'),
            ('Left Panel', 'left_pane'),
            ('Right Panel', 'right_pane'),
            ('Front Left Panel', 'front_panel_left'),
            ('Front Right Panel', 'front_panel_right'),
            ('Front Panel (No Poles)', 'front_pane_no_pole')
        ]

        self.element_rows_ui = {}
        start_y = 0.32
        step_y = 0.08

        for i, (label_text, entity_key) in enumerate(element_rows):
            y_pos = start_y - (i * step_y)
            
            label = Text(label_text, parent=self.mat_panel, position=(self.sidebar_center, y_pos), scale=0.9, origin=(0, 0))
            
            if entity_key == 'terrace_top':
                dropdown_buttons = [
                    DropdownMenuButton(opt, on_click=Func(self.apply_roof_pane_material, opt)) 
                    for opt in roof_pane_options
                ]
            else:
                dropdown_buttons = [
                    DropdownMenuButton(mat[0], on_click=Func(self.apply_element_material, entity_key, mat[0], mat[1])) 
                    for mat in self.db_colors
                ]

            dropdown = DropdownMenu(
                text='Select Material...',
                parent=self.mat_panel,
                position=(self.sidebar_center, y_pos - 0.035),
                scale=(0.35, 0.04),
                buttons=dropdown_buttons
            )
            
            self.element_rows_ui[entity_key] = {'label': label, 'dropdown': dropdown}

        self.update_material_row_visibility()

    def update_material_row_visibility(self):
        if not hasattr(self, 'element_rows_ui'):
            return
            
        for key, ui_dict in self.element_rows_ui.items():
            if key in ['terrace', 'terrace_top']:
                is_on = True
            elif key in self.entities:
                is_on = self.entities[key].enabled
            else:
                is_on = False

            ui_dict['label'].enabled = is_on
            ui_dict['dropdown'].enabled = is_on

    def build_panes_tab(self):
        Text("Enclosure Panes:", parent=self.door_panel, position=(self.sidebar_center, 0.3), origin=(0, 0))
        self.pane_left_btn = Button(parent=self.door_panel, text='Side Left: OFF', scale=(0.35, 0.05), position=(self.sidebar_center, 0.22), color=color.dark_gray, on_click=Func(self.toggle_entity, 'left_pane', 'Side Left'))
        self.pane_right_btn = Button(parent=self.door_panel, text='Side Right: OFF', scale=(0.35, 0.05), position=(self.sidebar_center, 0.15), color=color.dark_gray, on_click=Func(self.toggle_entity, 'right_pane', 'Side Right'))
        self.pane_front_left_btn = Button(parent=self.door_panel, text='Front Left: OFF', scale=(0.35, 0.05), position=(self.sidebar_center, 0.08), color=color.dark_gray, on_click=Func(self.toggle_entity, 'front_panel_left', 'Front Left'))
        self.pane_front_right_btn = Button(parent=self.door_panel, text='Front Right: OFF', scale=(0.35, 0.05), position=(self.sidebar_center, 0.01), color=color.dark_gray, on_click=Func(self.toggle_entity, 'front_panel_right', 'Front Right'))

        Text("Doors Configuration:", parent=self.door_panel, position=(self.sidebar_center, -0.1), origin=(0, 0))
        self.placement_dropdown = DropdownMenu(text='Door: None', parent=self.door_panel, position=(self.sidebar_center, -0.18), scale=(0.35, 0.05), buttons=(
            DropdownMenuButton('None', on_click=Func(self.set_door, 'None')),
            DropdownMenuButton('Left Front', on_click=Func(self.set_door, 'Left Front')),
            DropdownMenuButton('Right Front', on_click=Func(self.set_door, 'Right Front')),
            DropdownMenuButton('Left Side', on_click=Func(self.set_door, 'Left Side')),
            DropdownMenuButton('Right Side', on_click=Func(self.set_door, 'Right Side'))
        ))

        Text("Poles Configuration:", parent=self.door_panel, position=(self.sidebar_center, -0.26), origin=(0, 0))
        self.pane_backpoles_btn = Button(parent=self.door_panel, text='Backpoles: OFF', scale=(0.35, 0.05), position=(self.sidebar_center, -0.33), color=color.dark_gray, on_click=Func(self.toggle_entity, 'backpoles', 'Backpoles'))
        self.frontpole_btn = Button(parent=self.door_panel, text='Frontpole: OFF', scale=(0.35, 0.05), position=(self.sidebar_center, -0.40), color=color.dark_gray, on_click=Func(self.toggle_entity, 'front_pole_mid', 'Frontpole'))

    def build_database_tab(self):
        Text("Add New RAL Color", parent=self.db_panel, scale=1.2, position=(self.sidebar_center, 0.3), origin=(0, 0))
        
        Text("RAL Code:", parent=self.db_panel, origin=(0.5, 0), position=(-0.35, 0.20))
        self.new_mat_name = InputField(parent=self.db_panel, position=(-0.15, 0.20), scale=(0.2, 0.05))
        
        Text("Color Name:", parent=self.db_panel, origin=(0.5, 0), position=(-0.35, 0.12))
        self.new_mat_color_name = InputField(parent=self.db_panel, position=(-0.15, 0.12), scale=(0.2, 0.05))

        Text("Hex Color:", parent=self.db_panel, origin=(0.5, 0), position=(-0.35, 0.04))
        self.new_mat_color = InputField(parent=self.db_panel, default_value='#383E42', position=(-0.15, 0.04), scale=(0.2, 0.05))
        
        Button(parent=self.db_panel, text='Save to DB', scale=(0.3, 0.06), position=(self.sidebar_center, -0.08), color=color.green, on_click=self.save_material)

    def switch_tab(self, index):
        self.panels[self.current_tab_index].enabled = False
        self.current_tab_index = index
        self.panels[self.current_tab_index].enabled = True
        self.highlight_active_tab()
        self.sync_button_states()

    def next_tab(self):
        next_idx = (self.current_tab_index + 1) % len(self.tabs)
        self.switch_tab(next_idx)

    def highlight_active_tab(self):
        for i, btn in enumerate(self.tab_buttons):
            btn.color = color.hex('#444444') if i == self.current_tab_index else color.hex('#222222')

    def apply_scale(self):
        try:
            cm_w = float(self.width_input.text)
            cm_h = float(self.height_input.text)
            cm_d = float(self.depth_input.text)
            
            if cm_w < 100 or cm_h < 50 or cm_d < 100:
                return

            scale_step = 0.024
            scale_w = max(0.1, 1.2 + (round((cm_w - 306.0) / 100.0) * scale_step))
            scale_h = max(0.1, 1.2 + (round((cm_h - 200.0) / 100.0) * scale_step))
            scale_d = max(0.1, 1.2 + (round((cm_d - 206.0) / 100.0) * scale_d if 'scale_d' in locals() else (cm_d - 206.0) / 100.0))
            
            scale_h_diff = scale_h - 1.2
            
            pane_keys = ['terrace', 'terrace_top', 'top_side_pane', 'left_pane', 'right_pane', 'front_panel_left', 'front_panel_right', 'front_pane_no_pole', 'backpoles']
            
            for key in pane_keys:
                self.entities[key].scale = (scale_w, scale_h, scale_d)

            if cm_w >= 400.0:
                self.entities['front_pole_mid'].enabled = True
                self.entities['front_pole_mid'].scale = (scale_w, scale_h, scale_d)
            else:
                self.entities['front_pole_mid'].enabled = False

            self.update_no_pole_button_visibility(cm_w)

            z_offset = (scale_d - 1.2) * -4.5 
            x_offset = (scale_w - 1.2) * 4.5
            
            all_keys = pane_keys + ['front_pole_mid']
            for key in all_keys:
                if key in self.entities:
                    self.entities[key].y = self.terrace_start_y + (scale_h_diff / 2.0)
                    self.entities[key].z = self.terrace_start_z + z_offset
                    self.entities[key].x = self.terrace_start_x - x_offset

            self.entities['house'].y = self.house_start_y
            self.entities['house'].z = self.house_start_z
            self.entities['house'].scale = (self.house_start_scale, self.house_start_scale, self.house_start_scale)
        except ValueError:
            pass

    def update_no_pole_button_visibility(self, width):
        if width < 400.0:
            self.front_pane_no_pole_btn.enabled = True
        else:
            self.front_pane_no_pole_btn.enabled = False
            if self.entities['front_pane_no_pole'].enabled:
                self.entities['front_pane_no_pole'].enabled = False
                self.front_pane_no_pole_btn.text = 'Front Panel (No Poles): OFF'
                self.front_pane_no_pole_btn.color = color.dark_gray
        self.update_material_row_visibility()

    def apply_element_material(self, entity_key, mat_name, hex_code):
        keys_to_update = [entity_key]
        if entity_key == 'terrace':
            keys_to_update = ['terrace', 'backpoles', 'front_pole_mid']

        for key in keys_to_update:
            self.element_materials[key]['mat_name'] = mat_name
            self.element_materials[key]['hex'] = hex_code
            self.refresh_single_entity_material(key)
        
        if hasattr(self, 'element_rows_ui') and entity_key in self.element_rows_ui:
            self.element_rows_ui[entity_key]['dropdown'].text = mat_name

    def apply_roof_pane_material(self, selection_text):
        self.element_materials['terrace_top']['mat_name'] = selection_text
        
        if 'Glas' in selection_text:
            self.element_materials['terrace_top']['hex'] = '#D0E8FF'
        else:
            self.element_materials['terrace_top']['hex'] = '#EBEBEB'

        if hasattr(self, 'element_rows_ui') and 'terrace_top' in self.element_rows_ui:
            self.element_rows_ui['terrace_top']['dropdown'].text = selection_text

        self.refresh_single_entity_material('terrace_top')

    def refresh_single_entity_material(self, key):
        if key not in self.entities:
            return
        
        mat_info = self.element_materials[key]
        base_color = color.hex(mat_info['hex'])
        
        is_transparent = 'Glas' in mat_info['mat_name'] or 'Glass' in mat_info['mat_name'] or 'Polycarbonaat' in mat_info['mat_name'] or 'Plastic' in mat_info['mat_name']
        alpha_val = 0.4 if ('Glas' in mat_info['mat_name'] or 'Glass' in mat_info['mat_name']) else (0.8 if ('Polycarbonaat' in mat_info['mat_name'] or 'Plastic' in mat_info['mat_name']) else 1.0)
        
        entity = self.entities[key]
        entity.color = base_color
        entity.transparent = is_transparent
        entity.alpha = alpha_val
        entity.unlit = is_transparent
        entity.double_sided = is_transparent
        
        for child in entity.children:
            if getattr(child, 'is_door_indicator', False): 
                continue 
            child.color = base_color
            child.transparent = is_transparent
            child.alpha = alpha_val
            child.unlit = is_transparent
            child.double_sided = is_transparent

    def set_door(self, door_pos):
        self.door_state = door_pos
        self.placement_dropdown.text = f'Door: {door_pos}'
        self.refresh_pane_materials()

    def refresh_pane_materials(self):
        for key in self.element_materials.keys():
            self.refresh_single_entity_material(key)

        if not hasattr(self, 'door_line'):
            self.door_line = Entity(model='cube', color=color.black, scale=(0.02, 1, 0.02), enabled=False)
            self.door_line.is_door_indicator = True 

        self.door_line.enabled = False
        
        door_mapping = {
            'Left Front': 'front_panel_left',
            'Right Front': 'front_panel_right',
            'Left Side': 'left_pane',
            'Right Side': 'right_pane'
        }

        if self.door_state in door_mapping:
            target_key = door_mapping[self.door_state]
            if target_key in self.entities:
                self.door_line.parent = self.entities[target_key]
                self.door_line.position = (0, 0, 0) 
                self.door_line.enabled = True

    def toggle_entity(self, entity_key, btn_prefix):
        entity = self.entities[entity_key]
        entity.enabled = not entity.enabled
        
        button_pairs = {
            'backpoles': [getattr(self, 'backpoles_btn', None), getattr(self, 'pane_backpoles_btn', None)],
            'left_pane': [getattr(self, 'left_pane_btn', None), getattr(self, 'pane_left_btn', None)],
            'right_pane': [getattr(self, 'right_pane_btn', None), getattr(self, 'pane_right_btn', None)],
            'front_panel_left': [getattr(self, 'front_panel_left_btn', None), getattr(self, 'pane_front_left_btn', None)],
            'front_panel_right': [getattr(self, 'front_panel_right_btn', None), getattr(self, 'pane_front_right_btn', None)],
            'front_pole_mid': [getattr(self, 'frontpole_btn', None)]
        }
        
        for target_btn in button_pairs.get(entity_key, []):
            if target_btn:
                target_btn.text = f'{btn_prefix}: {"ON" if entity.enabled else "OFF"}'
                target_btn.color = color.green if entity.enabled else color.dark_gray

        self.update_material_row_visibility()

    def toggle_front_split(self, entity_key, btn_prefix):
        self.toggle_entity(entity_key, btn_prefix)
        if self.entities['front_panel_left'].enabled or self.entities['front_panel_right'].enabled:
            if self.entities['front_pane_no_pole'].enabled:
                self.entities['front_pane_no_pole'].enabled = False
                self.front_pane_no_pole_btn.text = 'Front Panel (No Poles): OFF'
                self.front_pane_no_pole_btn.color = color.dark_gray
        self.update_material_row_visibility()

    def toggle_front_no_pole(self):
        entity = self.entities['front_pane_no_pole']
        entity.enabled = not entity.enabled
        
        self.front_pane_no_pole_btn.text = f'Front Panel (No Poles): {"ON" if entity.enabled else "OFF"}'
        self.front_pane_no_pole_btn.color = color.green if entity.enabled else color.dark_gray

        if entity.enabled:
            if self.entities['front_panel_left'].enabled:
                self.entities['front_panel_left'].enabled = False
                self.front_panel_left_btn.text = 'Front Left Panel: OFF'
                self.front_panel_left_btn.color = color.dark_gray
            
            if self.entities['front_panel_right'].enabled:
                self.entities['front_panel_right'].enabled = False
                self.front_panel_right_btn.text = 'Front Right Panel: OFF'
                self.front_panel_right_btn.color = color.dark_gray

        self.update_material_row_visibility()

    def save_material(self):
        try:
            database.add_frame_color(self.db_conn, self.new_mat_name.text, self.new_mat_color_name.text, self.new_mat_color.text)
            self.db_colors = self.fetch_db_colors()
        except Exception:
            pass
        self.new_mat_name.text = ''
        self.new_mat_color_name.text = ''
        self.new_mat_color.text = '#383E42'

    def update_layout(self):
        self.window_ent.x = window.top_right.x
