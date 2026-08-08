from ursina import *
from ursina.prefabs.dropdown_menu import DropdownMenu, DropdownMenuButton
import setup_database as database
import json
import os
import docx  # Requires python-docx package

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
        
        # Load persistent settings (BTW rate, Profit Margin & Word Template Path)[cite: 1]
        self.settings_file = "app_settings.json"
        self.load_settings()

        # Connect correctly with setup_database connection and fetch colors schema[cite: 1]
        self.db_conn = database.create_and_populate_db("terras.db")
        self.db_colors = self.fetch_db_colors()
        self.db_side_panes = self.fetch_db_side_panes()

        self.current_pane_mat_name = 'Clear Glass'
        self.current_pane_hex = '#96B4DC'
        self.door_state = 'None'
        
        # Dictionary to store accessory quantities for the Quote tab: {accessory_id: count}
        self.selected_accessories = {}
        self.show_cost_price_toggle = False

        # Offerte Mode: 'New' or 'Old'
        self.quote_mode = 'New'
        self.selected_quote_id = None

        # Individual element-specific materials/colors
        self.element_materials = {
            'terrace': {'mat_name': 'Select Frame...', 'hex': '#383E42'},
            'backpoles': {'mat_name': 'Select Frame...', 'hex': '#383E42'},
            'front_pole_mid': {'mat_name': 'Select Frame...', 'hex': '#383E42'},
            'left_pane': {'mat_name': 'Select Side Pane...', 'hex': '#96B4DC'},
            'right_pane': {'mat_name': 'Select Side Pane...', 'hex': '#96B4DC'},
            'front_panel_left': {'mat_name': 'Select Side Pane...', 'hex': '#96B4DC'},
            'front_panel_right': {'mat_name': 'Select Side Pane...', 'hex': '#96B4DC'},
            'front_pane_no_pole': {'mat_name': 'Select Side Pane...', 'hex': '#96B4DC'},
            'terrace_top': {'mat_name': 'Select Glass...', 'hex': '#96B4DC'},
            'top_side_pane': {'mat_name': 'Select Panel / Glass...', 'hex': '#383E42'}
        }

        # ----------------------------------------------------
        # FULL SIDEBAR UI (Top to Bottom Docked Right)
        # ----------------------------------------------------
        self.window_ent = Entity(parent=camera.ui)
        self.sidebar_width = 0.55
        self.sidebar_center = -0.275 
        
        self.bg = Entity(parent=self.window_ent, model='quad', color=color.hex('#111111'), scale=(self.sidebar_width, 1.0), origin=(0.5, 0), z=10)
        self.header_bg = Entity(parent=self.window_ent, model='quad', color=color.hex('#1A1A1A'), scale=(self.sidebar_width, 0.08), origin=(0.5, 0), y=0.46, z=5)
        self.footer_bg = Entity(parent=self.window_ent, model='quad', color=color.hex('#1A1A1A'), scale=(self.sidebar_width, 0.1), origin=(0.5, 0), y=-0.45, z=5)
        
        self.tabs = ['Model', 'Materials', 'Offerte', 'Settings']
        self.current_tab_index = 0
        self.tab_buttons = []
        self.panels = []

        tab_width = 0.12
        for i, tab_name in enumerate(self.tabs):
            btn = Button(
                parent=self.window_ent, text=tab_name, scale=(tab_width, 0.06),
                position=(-0.48 + (i * (tab_width + 0.015)), 0.46), color=color.hex('#222222'),
                highlight_color=color.hex('#333333'), pressed_color=color.hex('#555555'),
                on_click=Func(self.switch_tab, i), z=1
            )
            self.tab_buttons.append(btn)

        self.dim_panel = Entity(parent=self.window_ent, enabled=True, z=1)
        self.mat_panel = Entity(parent=self.window_ent, enabled=False, z=1)
        self.offerte_panel = Entity(parent=self.window_ent, enabled=False, z=1)
        self.settings_panel = Entity(parent=self.window_ent, enabled=False, z=1)
        self.panels = [self.dim_panel, self.mat_panel, self.offerte_panel, self.settings_panel]

        self.build_model_tab()
        self.build_materials_tab()
        self.build_offerte_tab()
        self.build_settings_tab()

        self.next_btn = Button(
            parent=self.window_ent, text='Next Step ->', scale=(0.4, 0.06), position=(self.sidebar_center, -0.45),
            color=color.azure, on_click=self.handle_bottom_action, z=1
        )

        self.highlight_active_tab()
        self.apply_scale()

    def load_settings(self):
        if os.path.exists(self.settings_file):
            try:
                with open(self.settings_file, 'r') as f:
                    data = json.load(f)
                    self.btw_rate = data.get('btw_rate', 21.0)
                    self.profit_margin = data.get('profit_margin', 20.0)
                    self.word_template_path = data.get('word_template_path', '')
                    self.word_save_directory = data.get('word_save_directory', '') # Added
            except:
                self.btw_rate = 21.0
                self.profit_margin = 20.0
                self.word_template_path = ''
                self.word_save_directory = ''
        else:
            self.btw_rate = 21.0
            self.profit_margin = 20.0
            self.word_template_path = ''
            self.word_save_directory = ''

    def save_settings(self):
        try:
            self.btw_rate = float(self.btw_input.text)
            self.profit_margin = float(self.profit_input.text)
            if hasattr(self, 'template_path_input'):
                self.word_template_path = self.template_path_input.text.strip()
            if hasattr(self, 'save_dir_input'): # Added
                self.word_save_directory = self.save_dir_input.text.strip()
        except ValueError:
            if hasattr(self, 'settings_feedback_text'):
                self.settings_feedback_text.text = "Error: Invalid number format!"
                self.settings_feedback_text.color = color.red
            return
        
        data = {
            'btw_rate': self.btw_rate,
            'profit_margin': self.profit_margin,
            'word_template_path': self.word_template_path,
            'word_save_directory': self.word_save_directory # Added
        }
        try:
            with open(self.settings_file, 'w') as f:
                json.dump(data, f)
            if hasattr(self, 'settings_feedback_text'):
                self.settings_feedback_text.text = "Settings successfully saved!"
                self.settings_feedback_text.color = color.green
            self.calculate_offerte_totals()
        except Exception as e:
            if hasattr(self, 'settings_feedback_text'):
                self.settings_feedback_text.text = f"Save failed: {str(e)[:30]}"
                self.settings_feedback_text.color = color.red

    def save_settings(self):
        try:
            self.btw_rate = float(self.btw_input.text)
            self.profit_margin = float(self.profit_input.text)
            if hasattr(self, 'template_path_input'):
                self.word_template_path = self.template_path_input.text.strip()
        except ValueError:
            if hasattr(self, 'settings_feedback_text'):
                self.settings_feedback_text.text = "Error: Invalid number format!"
                self.settings_feedback_text.color = color.red
            return
        
        data = {
            'btw_rate': self.btw_rate,
            'profit_margin': self.profit_margin,
            'word_template_path': self.word_template_path
        }
        try:
            with open(self.settings_file, 'w') as f:
                json.dump(data, f)
            if hasattr(self, 'settings_feedback_text'):
                self.settings_feedback_text.text = "Settings successfully saved!"
                self.settings_feedback_text.color = color.green
            self.calculate_offerte_totals()
        except Exception as e:
            if hasattr(self, 'settings_feedback_text'):
                self.settings_feedback_text.text = f"Save failed: {str(e)[:30]}"
                self.settings_feedback_text.color = color.red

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

    def fetch_db_side_panes(self):
        cursor = self.db_conn.cursor()
        cursor.execute("SELECT material, description, frame_color_option FROM side_panes")
        rows = cursor.fetchall()
        return [f"{row[0]} - {row[1]} [{row[2]}]" for row in rows]

    def build_model_tab(self):
        Text("Width (cm):", parent=self.dim_panel, origin=(0.5, 0), position=(-0.35, 0.35), z=1)
        self.width_input = InputField(parent=self.dim_panel, default_value='306', position=(-0.15, 0.35), scale=(0.15, 0.05), z=1)
        
        Text("Height (cm):", parent=self.dim_panel, origin=(0.5, 0), position=(-0.35, 0.28), z=1)
        self.height_input = InputField(parent=self.dim_panel, default_value='200', position=(-0.15, 0.28), scale=(0.15, 0.05), z=1)
        
        Text("Depth (cm):", parent=self.dim_panel, origin=(0.5, 0), position=(-0.35, 0.21), z=1)
        self.depth_input = InputField(parent=self.dim_panel, default_value='206', position=(-0.15, 0.21), scale=(0.15, 0.05), z=1)
        
        Button(parent=self.dim_panel, text='Apply', scale=(0.4, 0.06), position=(self.sidebar_center, 0.14), color=color.dark_gray, on_click=self.apply_scale, z=1)
        
        Text("Structure Elements & Panels:", parent=self.dim_panel, position=(self.sidebar_center, 0.12), origin=(0, 0), z=1)
        
        self.backpoles_btn = Button(parent=self.dim_panel, text='Back Poles: OFF', scale=(0.35, 0.045), position=(self.sidebar_center, 0.06), color=color.dark_gray, on_click=Func(self.toggle_entity, 'backpoles', 'Back Poles'), z=1)
        self.left_pane_btn = Button(parent=self.dim_panel, text='Left Panel: OFF', scale=(0.35, 0.045), position=(self.sidebar_center, 0.00), color=color.dark_gray, on_click=Func(self.toggle_entity, 'left_pane', 'Left Panel'), z=1)
        self.right_pane_btn = Button(parent=self.dim_panel, text='Right Panel: OFF', scale=(0.35, 0.045), position=(self.sidebar_center, -0.06), color=color.dark_gray, on_click=Func(self.toggle_entity, 'right_pane', 'Right Panel'), z=1)
        self.front_panel_left_btn = Button(parent=self.dim_panel, text='Front Left Panel: OFF', scale=(0.35, 0.045), position=(self.sidebar_center, -0.12), color=color.dark_gray, on_click=Func(self.toggle_front_split, 'front_panel_left', 'Front Left Panel'), z=1)
        self.front_panel_right_btn = Button(parent=self.dim_panel, text='Front Right Panel: OFF', scale=(0.35, 0.045), position=(self.sidebar_center, -0.18), color=color.dark_gray, on_click=Func(self.toggle_front_split, 'front_panel_right', 'Front Right Panel'), z=1)
        
        self.front_pane_no_pole_btn = Button(parent=self.dim_panel, text='Front Panel (No Poles): OFF', scale=(0.35, 0.045), position=(self.sidebar_center, -0.24), color=color.dark_gray, on_click=Func(self.toggle_front_no_pole), z=1)
        
        self.update_no_pole_button_visibility(306.0)

    def build_offerte_tab(self):
        Text("Offerte & Pricing Calculator", parent=self.offerte_panel, position=(self.sidebar_center, 0.4), origin=(0, 0), z=1)

        # Mode Selector (New vs Old Offerte)
        Text("Mode:", parent=self.offerte_panel, origin=(0.5, 0), position=(-0.25, 0.36), scale=0.8, z=1)
        
        def select_quote_mode(mode_text):
            self.quote_mode = mode_text
            self.quote_mode_dropdown.text = mode_text
            is_old = (mode_text == 'Old Offerte')
            self.old_quote_dropdown.enabled = is_old
            self.old_quote_label.enabled = is_old
            
            if not is_old:
                self.selected_quote_id = None
                self.sync_bottom_button_state()
            else:
                self.refresh_old_quotes_dropdown()

        mode_options = [DropdownMenuButton('New', on_click=Func(select_quote_mode, 'New')),
                        DropdownMenuButton('Old Offerte', on_click=Func(select_quote_mode, 'Old Offerte'))]
        self.quote_mode_dropdown = DropdownMenu(text='New', parent=self.offerte_panel, position=(-0.25, 0.38), scale=(0.20, 0.035), buttons=mode_options, z=2)

        self.old_quote_label = Text("Select Quote:", parent=self.offerte_panel, origin=(0.5, 0), position=(-0.25, 0.30), scale=0.8, enabled=False, z=1)
        self.old_quote_dropdown = DropdownMenu(text='Select Old Quote', parent=self.offerte_panel, position=(-0.25, 0.32), scale=(0.35, 0.035), buttons=[], enabled=False, z=1)

        Text("Accessoires:", parent=self.offerte_panel, position=(self.sidebar_center, 0.26), origin=(0, 0), scale=0.85, z=1)

        cursor = self.db_conn.cursor()
        cursor.execute("SELECT id, item_name, price FROM accessories")
        acc_rows = cursor.fetchall()
        acc_options = [f"{row[1]} (€{row[2]:.2f})" for row in acc_rows]
        self.raw_accessories_list = acc_rows

        def add_selected_accessory(opt_text):
            for row in self.raw_accessories_list:
                if f"{row[1]} (€{row[2]:.2f})" == opt_text:
                    acc_id = row[0]
                    self.selected_accessories[acc_id] = self.selected_accessories.get(acc_id, 0) + 1
                    break
            self.populate_offerte_accessories()
            self.calculate_offerte_totals()

        acc_dropdown_buttons = [DropdownMenuButton(opt, on_click=Func(add_selected_accessory, opt)) for opt in acc_options]
        
        self.acc_dropdown = DropdownMenu(
            text='+ Voeg Accessoire toe',
            parent=self.offerte_panel,
            position=(self.sidebar_center - 0.175, 0.22),
            scale=(0.35, 0.035),
            buttons=acc_dropdown_buttons
        )
        self.acc_dropdown.z = 1

        self.scroll_area_height = 0.18
        self.scroll_offset_y = 0.0
        
        self.accessories_viewport = Entity(parent=self.offerte_panel, position=(self.sidebar_center, 0.10), z=1)
        self.accessories_container = Entity(parent=self.accessories_viewport, z=1)
        
        def scroll_input(key):
            if self.offerte_panel.enabled and mouse.hovered_entity:
                if key == 'scroll up':
                    self.scroll_offset_y = min(0.0, self.scroll_offset_y + 0.03)
                    self.accessories_container.y = self.scroll_offset_y
                elif key == 'scroll down':
                    max_scroll = -max(0.0, (len(self.selected_accessories) * 0.055) - self.scroll_area_height)
                    self.scroll_offset_y = max(max_scroll, self.scroll_offset_y - 0.03)
                    self.accessories_container.y = self.scroll_offset_y

        self.offerte_panel.input = scroll_input
        self.populate_offerte_accessories()

        Text("Korting (€):", parent=self.offerte_panel, origin=(0.5, 0), position=(-0.25, -0.08), z=1)
        self.discount_input = InputField(
            parent=self.offerte_panel, 
            default_value='0.0', 
            position=(-0.10, -0.08), 
            scale=(0.30, 0.04), 
            on_value_changed=self.calculate_offerte_totals,
            z=1
        )

        self.offerte_summary_container = Entity(parent=self.offerte_panel, position=(self.sidebar_center, -0.17), z=1)

        self.cost_toggle_btn = Button(
            parent=self.offerte_panel, text='Detail: OFF', scale=(0.18, 0.038), 
            position=(self.sidebar_center + 0.11, -0.35), color=color.dark_gray, on_click=self.toggle_cost_price_view, z=1
        )

        # Export Word Button
        self.export_word_btn = Button(
            parent=self.offerte_panel, text='Export to Word', scale=(0.2, 0.038), 
            position=(self.sidebar_center - 0.1, -0.35), color=color.violet, on_click=self.export_quote_to_word, z=1
        )

    def refresh_old_quotes_dropdown(self, target_select_id=None):
        try:
            cursor = self.db_conn.cursor()
            cursor.execute("SELECT id, client_name, created_at FROM quotes")
            rows = cursor.fetchall()

            def load_old_quote(q_id):
                self.selected_quote_id = q_id
                cursor2 = self.db_conn.cursor()
                cursor2.execute("SELECT * FROM quotes WHERE id = ?", (q_id,))
                q_data = cursor2.fetchone()
                if q_data:
                    self.width_input.text = str(q_data[6]) if len(q_data) > 6 and q_data[6] else "306"
                    self.depth_input.text = str(q_data[7]) if len(q_data) > 7 and q_data[7] else "206"
                    self.discount_input.text = str(q_data[28]) if len(q_data) > 28 and q_data[28] is not None else "0.0"
                    
                    # 1. Load and Apply Frame Color (Main Frame) -> q_data[8] is frame_color
                    frame_color_name = str(q_data[8]) if len(q_data) > 8 and q_data[8] is not None else ""
                    if frame_color_name:
                        for name, hex_code in self.db_colors:
                            if frame_color_name.strip() in name.strip() or name.split(' (')[0] in frame_color_name:
                                self.apply_element_material('terrace', name, hex_code)
                                break

                    # 2. Load and Apply Roof Top Material -> q_data[11] is pane_description
                    pane_desc = str(q_data[11]) if len(q_data) > 11 and q_data[11] is not None else ""
                    roof_options = self.fetch_db_roof_panes()
                    if pane_desc:
                        for opt in roof_options:
                            if pane_desc.lower() in opt.lower():
                                self.apply_roof_pane_material(opt)
                                break

                    # 3. Load and Apply Top Side Pane Material
                    top_side_options = list(roof_options)
                    for col_name, _ in self.db_colors:
                        top_side_options.append(f"Panel - Solid {col_name}")
                    
                    matched_top_side = None
                    for val in q_data:
                        if val and isinstance(val, str):
                            for opt in top_side_options:
                                if opt.split(' [')[0].lower() in val.lower():
                                    matched_top_side = opt
                                    break
                            if matched_top_side:
                                break
                    if matched_top_side:
                        self.apply_top_side_pane_material(matched_top_side)

                    # 4. Load and Apply Backpoles Toggle & State -> q_data[21] is backpoles
                    bp_val = bool(q_data[21]) if len(q_data) > 21 else False
                    if self.entities['backpoles'].enabled != bp_val:
                        self.toggle_entity('backpoles', 'Back Poles')

                    # 5. Load and Apply Left Panel Material & Toggle -> q_data[15] is left_panel_type
                    side_options = self.fetch_db_side_panes()
                    lp_type = str(q_data[15]) if len(q_data) > 15 and q_data[15] is not None else "Geen"
                    lp_should_be_on = (lp_type != "Geen" and lp_type != "" and lp_type != "None")
                    if self.entities['left_pane'].enabled != lp_should_be_on:
                        self.toggle_entity('left_pane', 'Left Panel')
                    if lp_should_be_on:
                        for opt in side_options:
                            if lp_type.lower() in opt.lower():
                                self.apply_side_pane_material('left_pane', opt)
                                break

                    # 6. Load and Apply Right Panel Material & Toggle -> q_data[18] is right_panel_type
                    rp_type = str(q_data[18]) if len(q_data) > 18 and q_data[18] is not None else "Geen"
                    rp_should_be_on = (rp_type != "Geen" and rp_type != "" and rp_type != "None")
                    if self.entities['right_pane'].enabled != rp_should_be_on:
                        self.toggle_entity('right_pane', 'Right Panel')
                    if rp_should_be_on:
                        for opt in side_options:
                            if rp_type.lower() in opt.lower():
                                self.apply_side_pane_material('right_pane', opt)
                                break

                    self.update_material_row_visibility()
                    self.apply_scale()
                    self.old_quote_dropdown.text = f"{q_id} - {q_data[1]}"
                    self.sync_bottom_button_state() 
            if hasattr(self.old_quote_dropdown, 'buttons') and self.old_quote_dropdown.buttons:
                for b in self.old_quote_dropdown.buttons:
                    destroy(b)
                self.old_quote_dropdown.buttons = []

            quote_buttons = []
            target_row = None
            for i, r in enumerate(rows):
                label_snippet = f"{r[0]} - {r[1]} ({r[2] or 'N/A'})"
                b = DropdownMenuButton(
                    text=label_snippet, 
                    on_click=Func(load_old_quote, r[0])
                )
                b.parent = self.old_quote_dropdown
                b.origin = (-0.5, 0.5)
                b.scale = (1, 1)
                b.x = 0
                b.y = - (i + 1) * 0.98
                b.z = -0.1
                b.enabled = True
                quote_buttons.append(b)

                if target_select_id and r[0] == target_select_id:
                    target_row = r

            self.old_quote_dropdown.buttons = quote_buttons
            if rows:
                if target_row:
                    load_old_quote(target_row[0])
                else:
                    load_old_quote(rows[0][0])
            else:
                self.old_quote_dropdown.text = "No Quotes Found"
        except Exception as e:
            print(f"Error loading old quotes: {e}")


    def browse_word_template(self):
        import tkinter as tk
        from tkinter import filedialog
        
        root = tk.Tk()
        root.withdraw()
        root.attributes('-topmost', True)
        
        file_path = filedialog.askopenfilename(
            title="Select Word Template",
            filetypes=[("Word Documents", "*.docx"), ("All Files", "*.*")]
        )
        
        if file_path:
            self.template_path_input.text = file_path
            self.word_template_path = file_path
            self.save_settings()

    def export_quote_to_word(self):
        # Check if current quote is saved yet when in 'New' mode
        if self.quote_mode == 'New' and not getattr(self, 'is_current_quote_saved', False):
            if hasattr(self, 'export_feedback_text') and self.export_feedback_text:
                destroy(self.export_feedback_text)
            
            self.export_feedback_text = Text(
                "Please save the offerte first before exporting to Word.",
                parent=self.offerte_panel,
                position=(-0.25, 0.22),
                scale=0.6,
                color=color.red,
                z=1
            )
            return

        if self.quote_mode == 'Old Offerte' and not self.selected_quote_id:
            return

        # Prompt user for a custom name/filename before exporting to Word
        if not hasattr(self, 'word_export_popup') or not self.word_export_popup:
            self.word_export_popup = Entity(parent=camera.ui, z=10)
            Entity(parent=self.word_export_popup, model='quad', color=color.rgba(0,0,0,200), scale=(2, 2), z=11)
            Entity(parent=self.word_export_popup, model='quad', color=color.hex('#1E1E1E'), scale=(0.45, 0.3), position=(0, 0), z=12)
            
            Text("Enter Offerte File Name:", parent=self.word_export_popup, position=(0, 0.08), origin=(0,0), scale=0.9, color=color.white, z=15)
            
            default_client = self.client_name_input.text.strip() if hasattr(self, 'client_name_input') else "Client"
            self.word_filename_input = InputField(parent=self.word_export_popup, default_value=default_client, position=(0, 0.0), scale=(0.35, 0.05), z=8)
            
            Button(parent=self.word_export_popup, text='Generate Word', scale=(0.18, 0.04), position=(-0.09, -0.08), color=color.green, on_click=self.execute_word_export_with_name, z=8)
            Button(parent=self.word_export_popup, text='Cancel', scale=(0.18, 0.04), position=(0.09, -0.08), color=color.red, on_click=lambda: destroy(self.word_export_popup), z=8)

    def execute_word_export_with_name(self):
        custom_name = self.word_filename_input.text.strip()
        if not custom_name:
            custom_name = "Offerte_Document"
            
        if hasattr(self, 'word_export_popup') and self.word_export_popup:
            destroy(self.word_export_popup)
            
        self._generate_word_document_file(custom_name)

    
    def _generate_word_document_file(self, custom_filename_prefix):
        if not self.word_template_path or not os.path.exists(self.word_template_path):
            if hasattr(self, 'export_feedback_text') and self.export_feedback_text:
                destroy(self.export_feedback_text)
            
            self.export_feedback_text = Text(
                "Template path not found or invalid.",
                parent=self.offerte_panel,
                position=(-0.25, 0.22),
                scale=0.6,
                color=color.red,
                z=1
            )
            return

        client_name = getattr(self, 'client_name_input', None)
        c_name = client_name.text.strip() if client_name else "Jan Jansen"
        c_addr = getattr(self, 'client_addr_input', None)
        c_addr_val = c_addr.text.strip() if c_addr else ""
        c_phone = getattr(self, 'client_phone_input', None)
        c_phone_val = c_phone.text.strip() if c_phone else ""
        c_email = getattr(self, 'client_email_input', None)
        c_email_val = c_email.text.strip() if c_email else ""

        try:
            width = float(self.width_input.text)
            depth = float(self.depth_input.text)
            height = float(self.height_input.text)
        except ValueError:
            width, depth, height = 306.0, 206.0, 200.0

        goods_lines = []
        goods_lines.append(f"Terrace (Breedte: {width}cm, Hoogte: {height}cm, Diepte: {depth}cm)")
        
        # Add material specifications to goods lines
        frame_color = self.element_materials.get('terrace', {}).get('mat_name', 'N/A')
        roof_mat = self.element_materials.get('terrace_top', {}).get('mat_name', 'N/A')
        top_side_mat = self.element_materials.get('top_side_pane', {}).get('mat_name', 'N/A')
        
        goods_lines.append(f"Kleur Frame: {frame_color}")
        goods_lines.append(f"Boven Paneel Materiaal: {roof_mat}")
        goods_lines.append(f"Top Side Pane Materiaal: {top_side_mat}")

        if self.entities.get('left_pane') and self.entities['left_pane'].enabled:
            left_mat = self.element_materials.get('left_pane', {}).get('mat_name', 'N/A')
            goods_lines.append(f"Links Paneel Materiaal: {left_mat}")
            
        if self.entities.get('right_pane') and self.entities['right_pane'].enabled:
            right_mat = self.element_materials.get('right_pane', {}).get('mat_name', 'N/A')
            goods_lines.append(f"Recht Paneel Materiaal: {right_mat}")

        if self.entities.get('front_panel_left') and self.entities['front_panel_left'].enabled:
            fl_mat = self.element_materials.get('front_panel_left', {}).get('mat_name', 'N/A')
            goods_lines.append(f"Front Left Panel Materiaal: {fl_mat}")

        if self.entities.get('front_panel_right') and self.entities['front_panel_right'].enabled:
            fr_mat = self.element_materials.get('front_panel_right', {}).get('mat_name', 'N/A')
            goods_lines.append(f"Front Right Panel Materiaal: {fr_mat}")

        if self.entities.get('front_pane_no_pole') and self.entities['front_pane_no_pole'].enabled:
            fnp_mat = self.element_materials.get('front_pane_no_pole', {}).get('mat_name', 'N/A')
            goods_lines.append(f"Voor Paneel Materiaal: {fnp_mat}")

        cursor = self.db_conn.cursor()
        cursor.execute("SELECT price_ex_btw FROM base_frames LIMIT 1")
        frame_row = cursor.fetchone()
        base_sell = frame_row[0] if frame_row else 450.0

        area_m2 = (width / 100.0) * (depth / 100.0)
        cursor.execute("SELECT price_per_m2 FROM roof_panes LIMIT 1")
        roof_row = cursor.fetchone()
        roof_rate_m2 = roof_row[0] if roof_row else 12.00
        roof_sell = roof_rate_m2 * area_m2

        side_sell_total = 0.0
        active_side_panels = ['left_pane', 'right_pane', 'front_panel_left', 'front_panel_right', 'front_pane_no_pole']
        cursor.execute("SELECT price_per_m2 FROM side_panes LIMIT 1")
        side_row = cursor.fetchone()
        side_rate_m2 = side_row[0] if side_row else 14.00

        for pane_key in active_side_panels:
            if pane_key in self.entities and self.entities[pane_key].enabled:
                pane_area = 2.0 * (depth / 100.0 if 'side' in pane_key else width / 100.0)
                side_sell_total += side_rate_m2 * pane_area

        acc_sell_total = 0.0
        if self.selected_accessories:
            placeholders = ','.join(['?'] * len(self.selected_accessories))
            cursor.execute(f"SELECT id, item_name, price FROM accessories WHERE id IN ({placeholders})", list(self.selected_accessories.keys()))
            for row in cursor.fetchall():
                acc_id, item_name, unit_price = row[0], row[1], row[2]
                qty = self.selected_accessories[acc_id]
                acc_sell_total += unit_price * qty
                goods_lines.append(f"Accessoire: {item_name} (Aantal: {qty}) - €{(unit_price * qty):.2f}")

        subtotal_excl_btw = base_sell + roof_sell + side_sell_total + acc_sell_total

        try:
            discount = float(self.discount_input.text) if self.discount_input.text else 0.0
        except ValueError:
            discount = 0.0

        final_excl_btw = max(0.0, subtotal_excl_btw - discount)
        btw_amt = final_excl_btw * (self.btw_rate / 100.0)
        incl_btw = final_excl_btw + btw_amt

        goods_lines.append(f"Prijs Excl. BTW: €{subtotal_excl_btw:.2f}")
        if discount > 0.0:
            goods_lines.append(f"Korting: -€{discount:.2f}")
        goods_lines.append(f"BTW ({self.btw_rate}%): €{btw_amt:.2f}")
        goods_lines.append(f"Totaal Incl. BTW: €{incl_btw:.2f}")

        replacements = {
            '[name]': c_name,
            '[address]': c_addr_val,
            '[phone]': c_phone_val,
            '[email]': c_email_val
        }

        try:
            doc = docx.Document(self.word_template_path)
            
            def replace_in_paragraph(p):
                for key, val in replacements.items():
                    if key in p.text:
                        p.text = p.text.replace(key, val)

            for p in doc.paragraphs:
                replace_in_paragraph(p)

            for table in doc.tables:
                for row in table.rows:
                    for cell in row.cells:
                        for p in cell.paragraphs:
                            replace_in_paragraph(p)

            # Automatically capture terrace image without house
            captured_img_path = self.capture_terrace_2d_image("temp_terrace_view.png")

            # Insert captured terrace image into [image] tag location
            if captured_img_path and os.path.exists(captured_img_path):
                for p in doc.paragraphs:
                    if '[image]' in p.text:
                        p.text = p.text.replace('[image]', '')
                        run = p.add_run()
                        run.add_picture(captured_img_path, width=docx.shared.Inches(5.5))

                for table in doc.tables:
                    for row in table.rows:
                        for cell in row.cells:
                            for p in cell.paragraphs:
                                if '[image]' in p.text:
                                    p.text = p.text.replace('[image]', '')
                                    run = p.add_run()
                                    run.add_picture(captured_img_path, width=docx.shared.Inches(5.5))

            for p in doc.paragraphs:
                if '[goods]' in p.text:
                    p.text = p.text.replace('[goods]', '')
                    for line in goods_lines:
                        p.insert_paragraph_before(line)

            for table in doc.tables:
                for row in table.rows:
                    for cell in row.cells:
                        for p in cell.paragraphs:
                            if '[goods]' in p.text:
                                p.text = p.text.replace('[goods]', '')
                                for line in goods_lines:
                                    p.insert_paragraph_before(line)

            save_dir = getattr(self, 'word_save_directory', '')
            if save_dir and os.path.exists(save_dir):
                output_filename = os.path.join(save_dir, f"Offerte_{custom_filename_prefix.replace(' ', '_')}.docx")
            else:
                output_filename = f"Offerte_{custom_filename_prefix.replace(' ', '_')}.docx"

            doc.save(output_filename)

            # Cleanup temp screenshot file
            if os.path.exists(captured_img_path):
                os.remove(captured_img_path)

            if hasattr(self, 'export_feedback_text') and self.export_feedback_text:
                destroy(self.export_feedback_text)

            self.export_feedback_text = Text(
                "Successfully saved offerte!",
                parent=self.offerte_panel,
                position=(-0.25, 0.22),
                scale=0.6,
                color=color.green,
                z=1
            )
        except Exception as e:
            if hasattr(self, 'export_feedback_text') and self.export_feedback_text:
                destroy(self.export_feedback_text)

            self.export_feedback_text = Text(
                f"Export Failed: {str(e)[:30]}",
                parent=self.offerte_panel,
                position=(-0.25, 0.22),
                scale=0.6,
                color=color.red,
                z=1
            ) 

    def execute_save_quote(self):
        if hasattr(self, 'export_feedback_text') and self.export_feedback_text:
                destroy(self.export_feedback_text)
        try:
            active_elements_to_check = {
                'terrace': 'Main Frame',
                'terrace_top': 'Roof Top',
                'top_side_pane': 'Top Side Pane',
            }
            
            conditional_elements = ['left_pane', 'right_pane', 'front_panel_left', 'front_panel_right', 'front_pane_no_pole']
            for key in conditional_elements:
                if key in self.entities and self.entities[key].enabled:
                    active_elements_to_check[key] = key.replace('_', ' ').title()

            if self.entities['backpoles'].enabled:
                active_elements_to_check['backpoles'] = 'Back Poles'

            missing_material_found = False
            for key, label_name in active_elements_to_check.items():
                mat_name = self.element_materials.get(key, {}).get('mat_name', '')
                if not mat_name or 'Select' in mat_name:
                    missing_material_found = True
                    break

            if missing_material_found:
                self.popup_feedback.text = "Error: Please select materials for all visible elements!"
                self.popup_feedback.color = color.red
                
                def proceed_to_materials():
                    if hasattr(self, 'client_popup') and self.client_popup:
                        destroy(self.client_popup)
                    self.switch_tab(1)

                invoke(proceed_to_materials, delay=1.2)
                return

            client_info = {
                'name': self.client_name_input.text.strip(),
                'address': self.client_addr_input.text.strip(),
                'phone': self.client_phone_input.text.strip(),
                'email': self.client_email_input.text.strip()
            }
            
            if not client_info['name']:
                self.popup_feedback.text = "Error: Client name is required!"
                self.popup_feedback.color = color.red
                return

            width = float(self.width_input.text)
            depth = float(self.depth_input.text)
            
            prep_type = 'Glas' if 'Glas' in self.element_materials['terrace_top']['mat_name'] else 'Polycarbonaat'
            frame_color = self.element_materials['terrace']['mat_name']
            discount = float(self.discount_input.text) if self.discount_input.text else 0.0
            
            cursor = self.db_conn.cursor()
            
            # Fallback configuration search if exact dimensions aren't explicitly seeded
            cursor.execute('''SELECT prepared_for FROM base_frames WHERE prepared_for = ?''', (prep_type,))
            if not cursor.fetchone():
                prep_type = 'Polycarbonaat' # Default fallback match if Glas fails

            active_roof_desc = self.element_materials['terrace_top']['mat_name']
            cursor.execute("SELECT id FROM roof_panes WHERE description LIKE ?", ('%' + active_roof_desc.split(' (')[0] + '%',))
            pane_row = cursor.fetchone()
            pane_id = pane_row[0] if pane_row else 1


            backpoles_active = self.entities['backpoles'].enabled

            left_panel_data = None
            if self.entities['left_pane'].enabled:
                left_panel_data = {'type': self.element_materials['left_pane']['mat_name'], 'buy_price': 50.0, 'sell_price': 80.0}

            right_panel_data = None
            if self.entities['right_pane'].enabled:
                right_panel_data = {'type': self.element_materials['right_pane']['mat_name'], 'buy_price': 50.0, 'sell_price': 80.0}

            backpoles_data = None
            if backpoles_active:
                cursor.execute("SELECT price_ex_btw, cost_price FROM base_frames LIMIT 1")
                bp_row = cursor.fetchone()
                bp_buy = bp_row[1] if bp_row and len(bp_row) > 1 else 80.0
                bp_sell = bp_row[0] if bp_row else 175.0
                backpoles_data = {'buy_price': bp_buy, 'sell_price': bp_sell}

            if self.quote_mode == 'Old Offerte' and self.selected_quote_id:
                cursor.execute('''
                    UPDATE quotes SET 
                        client_name = ?, address = ?, phone_number = ?, email = ?, 
                        frame_width_cm = ?, frame_depth_cm = ?, frame_color = ?, 
                        discount_amount = ?
                    WHERE id = ?
                ''', (
                    client_info['name'], client_info['address'], client_info['phone'], client_info['email'],
                    int(width), int(depth), frame_color, discount, self.selected_quote_id
                ))
                self.db_conn.commit()

                self.popup_feedback.text = f"Success! Quote #{self.selected_quote_id} updated."
                self.popup_feedback.color = color.green
                invoke(lambda: destroy(self.client_popup), delay=1.5)
            else:
                new_id = database.save_quote(
                    conn=self.db_conn,
                    client_info=client_info,
                    prep_type=prep_type,
                    width_cm=int(width),
                    depth_cm=int(depth),
                    frame_color=frame_color,
                    pane_id=pane_id,
                    accessories_input=self.selected_accessories,
                    left_panel=left_panel_data,
                    right_panel=right_panel_data,
                    backpoles=backpoles_data,
                    discount=discount,
                    btw_percentage=self.btw_rate
                )

                if new_id:
                    self.popup_feedback.text = f"Success! Quote #{new_id} saved."
                    self.popup_feedback.color = color.green
                    
                    def switch_to_newly_saved_quote():
                        destroy(self.client_popup)
                        self.quote_mode = 'Old Offerte'
                        if hasattr(self, 'quote_mode_dropdown'):
                            self.quote_mode_dropdown.text = 'Old Offerte'
                        if hasattr(self, 'old_quote_dropdown'):
                            self.old_quote_dropdown.enabled = True
                            self.old_quote_label.enabled = True
                            self.refresh_old_quotes_dropdown(target_select_id=new_id)

                    invoke(switch_to_newly_saved_quote, delay=1.2)
                else:
                    self.popup_feedback.text = "Save failed: Invalid frame config."
                    self.popup_feedback.color = color.red
        except Exception as e:
            self.popup_feedback.text = f"Error: {str(e)[:30]}"
            self.popup_feedback.color = color.red 

    def populate_offerte_accessories(self):
        for child in list(self.accessories_container.children):
            destroy(child)

        try:
            cursor = self.db_conn.cursor()
            cursor.execute("SELECT id, item_name, price FROM accessories")
            accessories = cursor.fetchall()
            acc_map = {row[0]: row[1] for row in accessories}

            start_y = 0.0
            step_y = 0.055
            row_idx = 0

            for acc_id, count in list(self.selected_accessories.items()):
                if count <= 0:
                    continue
                y_pos = start_y - (row_idx * step_y)
                name = acc_map.get(acc_id, "Item")

                Text(f"{name}", parent=self.accessories_container, origin=(-0.5, 0), position=(-0.24, y_pos + 0.008), scale=0.65, z=1)

                Button(
                    parent=self.accessories_container, text='-', scale=(0.03, 0.03), 
                    position=(0.14, y_pos + 0.008), color=color.orange, z=1,
                    on_click=Func(self.modify_accessory_count, acc_id, -1)
                )

                qty_input = InputField(
                    parent=self.accessories_container, 
                    default_value=str(count), 
                    position=(0.20, y_pos + 0.008), 
                    scale=(0.07, 0.03), z=1,
                    on_value_changed=Func(self.on_accessory_input_changed, acc_id)
                )
                qty_input.acc_id = acc_id

                Button(
                    parent=self.accessories_container, text='+', scale=(0.03, 0.03), 
                    position=(0.26, y_pos + 0.008), color=color.green, z=1,
                    on_click=Func(self.modify_accessory_count, acc_id, 1)
                )

                row_idx += 1
        except Exception as e:
            pass

    def on_accessory_input_changed(self, acc_id):
        for child in self.accessories_container.children:
            if isinstance(child, InputField) and getattr(child, 'acc_id', None) == acc_id:
                try:
                    val = int(child.text.strip())
                    if val > 0:
                        self.selected_accessories[acc_id] = val
                        self.calculate_offerte_totals()
                except ValueError:
                    pass

    def modify_accessory_count(self, acc_id, delta):
        if delta == -999:
            if acc_id in self.selected_accessories:
                del self.selected_accessories[acc_id]
        else:
            current = self.selected_accessories.get(acc_id, 0)
            new_count = current + delta
            if new_count <= 0:
                del self.selected_accessories[acc_id]
            else:
                self.selected_accessories[acc_id] = new_count
        
        self.populate_offerte_accessories()
        self.calculate_offerte_totals()

    def toggle_cost_price_view(self):
        self.show_cost_price_toggle = not self.show_cost_price_toggle
        status_text = "ON" if self.show_cost_price_toggle else "OFF"
        self.cost_toggle_btn.text = f'Details: {status_text}'
        self.cost_toggle_btn.color = color.green if self.show_cost_price_toggle else color.dark_gray
        self.calculate_offerte_totals()

    def calculate_offerte_totals(self):
        for child in list(self.offerte_summary_container.children):
            destroy(child)

        try:
            width = float(self.width_input.text)
            depth = float(self.depth_input.text)
        except ValueError:
            width = 306.0
            depth = 206.0

        discount = 0.0
        if hasattr(self, 'discount_input') and self.discount_input.text:
            try:
                cleaned_text = self.discount_input.text.replace(' ', '').strip()
                if cleaned_text:
                    discount = float(cleaned_text)
            except ValueError:
                discount = 0.0

        cursor = self.db_conn.cursor()
        
        cursor.execute("SELECT price_ex_btw, cost_price FROM base_frames LIMIT 1")
        frame_row = cursor.fetchone()
        base_cost = frame_row[1] if frame_row else 450.0

        calc_base_sell = base_cost * (1.0 + (self.profit_margin / 100.0))
        calc_base_cost = base_cost

        area_m2 = (width / 100.0) * (depth / 100.0)
        cursor.execute("SELECT price_per_m2, cost_price_per_m2 FROM roof_panes LIMIT 1")
        roof_row = cursor.fetchone()
        roof_cost_m2 = roof_row[1] if roof_row else 12.00

        calc_roof_sell = (roof_cost_m2 * (1.0 + (self.profit_margin / 100.0))) * area_m2
        calc_roof_cost = roof_cost_m2 * area_m2

        side_sell_total = 0.0
        side_cost_total = 0.0
        active_side_panels = ['left_pane', 'right_pane', 'front_panel_left', 'front_panel_right', 'front_pane_no_pole']
        
        cursor.execute("SELECT price_per_m2, cost_price_per_m2 FROM side_panes LIMIT 1")
        side_row = cursor.fetchone()
        side_cost_m2 = side_row[1] if side_row else 14.00

        for pane_key in active_side_panels:
            if pane_key in self.entities and self.entities[pane_key].enabled:
                pane_area = 2.0 * (depth / 100.0 if 'side' in pane_key else width / 100.0)
                side_sell_total += (side_cost_m2 * (1.0 + (self.profit_margin / 100.0))) * pane_area
                side_cost_total += side_cost_m2 * pane_area

        acc_sell_total = 0.0
        acc_cost_total = 0.0
        if self.selected_accessories:
            placeholders = ','.join(['?'] * len(self.selected_accessories))
            cursor.execute(f"SELECT id, price, cost_price FROM accessories WHERE id IN ({placeholders})", list(self.selected_accessories.keys()))
            for row in cursor.fetchall():
                acc_id, unit_price, unit_cost = row[0], row[1], row[2]
                qty = self.selected_accessories[acc_id]
                acc_sell_total += (unit_cost * (1.0 + (self.profit_margin / 100.0))) * qty
                acc_cost_total += unit_cost * qty

        subtotal_excl_btw = calc_base_sell + calc_roof_sell + side_sell_total + acc_sell_total
        final_excl_btw = max(0.0, subtotal_excl_btw - discount)
        total_cost_price = calc_base_cost + calc_roof_cost + side_cost_total + acc_cost_total
        
        btw_amount = final_excl_btw * (self.btw_rate / 100.0)
        total_incl_btw = final_excl_btw + btw_amount

        summary_rows = [(f"Prijs Excl. BTW: €{subtotal_excl_btw:.2f}", color.white)]
        
        if discount > 0.0:
            summary_rows.append((f"Korting: -€{discount:.2f}", color.red))
            summary_rows.append((f"Prijs na Korting (Excl. BTW): €{final_excl_btw:.2f}", color.white))

        summary_rows.append((f"BTW Bedrag ({self.btw_rate}%): €{btw_amount:.2f}", color.white))
        summary_rows.append((f"Totaal Prijs Incl. BTW: €{total_incl_btw:.2f}", color.green))

        if self.show_cost_price_toggle:
            summary_rows.append((f"[Kostprijs: €{total_cost_price:.2f}]", color.orange))

        y_step = 0.038
        for i, (text_content, text_color) in enumerate(summary_rows):
            Text(
                text=text_content,
                parent=self.offerte_summary_container,
                position=(0, -i * y_step),
                origin=(0, 0),
                scale=0.75,
                color=text_color,
                z=1
            )

    def handle_bottom_action(self):
        if self.tabs[self.current_tab_index] == 'Offerte':
            self.open_save_client_prompt()
        else:
            self.next_tab()

    def sync_bottom_button_state(self):
        if self.tabs[self.current_tab_index] == 'Offerte':
            if self.quote_mode == 'Old Offerte':
                self.next_btn.text = 'Change ->'
                self.next_btn.color = color.orange
            else:
                self.next_btn.text = 'Save Quote Data ->'
                self.next_btn.color = color.green

    def open_save_client_prompt(self):
        if hasattr(self, 'client_popup') and self.client_popup:
            destroy(self.client_popup)

        self.client_popup = Entity(parent=camera.ui, z=5)
        Entity(parent=self.client_popup, model='quad', color=color.rgba(0,0,0,200), scale=(2, 2), z=6)
        
        action_title = "Update Client & Quote Data" if self.quote_mode == 'Old Offerte' else "Save Client & Quote Data"
        Entity(parent=self.client_popup, model='quad', color=color.hex('#1E1E1E'), scale=(0.55, 0.65), position=(0, 0), z=7)
        Text(action_title, parent=self.client_popup, position=(0, 0.26), origin=(0,0), scale=1.1, color=color.white, z=8)

        # Name Input Field & Styling
        Text("Name:", parent=self.client_popup, origin=(0.5, 0), position=(-0.75, 0.16), scale=0.8, color=color.white, z=1)
        self.client_name_input = InputField(parent=self.client_popup, default_value='Jan Jansen', position=(-0.6, 0.16), scale=(0.25, 0.04), z=1)
        self.client_name_input.color = color.hex('#2E2E2E')
        self.client_name_input.highlight_color = color.hex('#444444')
        if hasattr(self.client_name_input, 'text_entity') and self.client_name_input.text_entity:
            self.client_name_input.text_entity.color = color.white

        # Address Input Field & Styling
        Text("Address:", parent=self.client_popup, origin=(0.5, 0), position=(-0.75, 0.10), scale=0.8, color=color.white, z=1)
        self.client_addr_input = InputField(parent=self.client_popup, default_value='Hoofdstraat 1, Dendermonde 9200', position=(-0.417, 0.10), scale=(0.65, 0.04), z=1)
        self.client_addr_input.color = color.hex('#2E2E2E')
        self.client_addr_input.highlight_color = color.hex('#444444')
        if hasattr(self.client_addr_input, 'text_entity') and self.client_addr_input.text_entity:
            self.client_addr_input.text_entity.color = color.white

        # Phone Input Field & Styling
        Text("Phone:", parent=self.client_popup, origin=(0.5, 0), position=(-0.75, 0.04), scale=0.8, color=color.white, z=1)
        self.client_phone_input = InputField(parent=self.client_popup, default_value='0612345678', position=(-0.6, 0.04), scale=(0.25, 0.04), z=1)
        self.client_phone_input.color = color.hex('#2E2E2E')
        self.client_phone_input.highlight_color = color.hex('#444444')
        if hasattr(self.client_phone_input, 'text_entity') and self.client_phone_input.text_entity:
            self.client_phone_input.text_entity.color = color.white

        # Email Input Field & Styling
        Text("Email:", parent=self.client_popup, origin=(0.5, 0), position=(-0.75, -0.02), scale=0.8, color=color.white, z=1)
        self.client_email_input = InputField(parent=self.client_popup, default_value='jan@mail.com', position=(-0.6, -0.02), scale=(0.25, 0.04), z=1)
        self.client_email_input.color = color.hex('#2E2E2E')
        self.client_email_input.highlight_color = color.hex('#444444')
        if hasattr(self.client_email_input, 'text_entity') and self.client_email_input.text_entity:
            self.client_email_input.text_entity.color = color.white

        self.popup_feedback = Text("", parent=self.client_popup, position=(0, -0.09), origin=(0,0), scale=0.7, color=color.white, z=1)

        confirm_text = 'Confirm Change' if self.quote_mode == 'Old Offerte' else 'Confirm Save'
        Button(parent=self.client_popup, text=confirm_text, scale=(0.22, 0.045), position=(-0.65, -0.22), color=color.green, on_click=self.execute_save_quote, z=1)
        Button(parent=self.client_popup, text='Cancel', scale=(0.22, 0.045), position=(-0.40, -0.22), color=color.red, on_click=lambda: destroy(self.client_popup), z=1) 
    
    def build_settings_tab(self):
        self.sub_setting_tabs = ['Element', 'BTW', 'Profit', 'Template']
        self.current_sub_setting_index = 0
        self.sub_setting_buttons = []
        self.sub_setting_panels = []

        sub_btn_width = 0.085
        for i, sub_name in enumerate(self.sub_setting_tabs):
            s_btn = Button(
                parent=self.settings_panel, text=sub_name, scale=(sub_btn_width, 0.04),
                position=(-0.43 + (i * (sub_btn_width + 0.012)), 0.40), color=color.hex('#222222'),
                highlight_color=color.hex('#333333'), pressed_color=color.hex('#555555'),
                on_click=Func(self.switch_sub_setting_tab, i), z=1
            )
            self.sub_setting_buttons.append(s_btn)

        self.pane_element = Entity(parent=self.settings_panel, enabled=True, z=1)
        self.pane_btw = Entity(parent=self.settings_panel, enabled=False, z=1)
        self.pane_profit = Entity(parent=self.settings_panel, enabled=False, z=1)
        self.pane_template = Entity(parent=self.settings_panel, enabled=False, z=1)
        self.sub_setting_panels = [self.pane_element, self.pane_btw, self.pane_profit, self.pane_template]

        # --- Element Sub-pane Setup ---
        Text("Database Table Management:", parent=self.pane_element, position=(self.sidebar_center, 0.34), origin=(0, 0), z=1)

        cursor = self.db_conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = [row[0] for row in cursor.fetchall() if row[0] != 'sqlite_sequence']

        formatted_table_options = [tbl.replace('_', ' ').title() for tbl in tables]
        self.raw_table_names = tables
        self.selected_table_name = tables[0] if tables else ""

        def select_table(opt):
            idx = formatted_table_options.index(opt)
            self.selected_table_name = self.raw_table_names[idx]
            self.table_dropdown.text = opt
            self.refresh_table_records_dropdown()
            self.rebuild_dynamic_inputs()

        table_buttons = [DropdownMenuButton(opt, on_click=Func(select_table, opt)) for opt in formatted_table_options]
        
        Text("Select Table:", parent=self.pane_element, origin=(0.5, 0), position=(-0.35, 0.28), z=1)
        self.table_dropdown = DropdownMenu(
            text=formatted_table_options[0].replace('_', ' ').title() if formatted_table_options else 'Select Table',
            parent=self.pane_element,
            position=(self.sidebar_center - 0.075, 0.30),
            scale=(0.35, 0.038),
            buttons=table_buttons
        )
        self.table_dropdown.z = 1

        def select_mode(mode_text):
            self.action_mode_dropdown.text = mode_text
            is_create = (mode_text == 'Create')
            
            self.record_dropdown.enabled = not is_create
            self.record_label.enabled = not is_create
            
            self.create_btn.enabled = is_create
            self.change_btn.enabled = not is_create
            self.delete_btn.enabled = not is_create
            
            if not is_create:
                self.refresh_table_records_dropdown()

        mode_buttons = [
            DropdownMenuButton('Create', on_click=Func(select_mode, 'Create')),
            DropdownMenuButton('Delete/Change', on_click=Func(select_mode, 'Delete/Change'))
        ]
        
        Text("Action Mode:", parent=self.pane_element, origin=(0.5, 0), position=(-0.35, 0.22), z=1)
        self.action_mode_dropdown = DropdownMenu(
            text='Create',
            parent=self.pane_element,
            position=(self.sidebar_center - 0.075, 0.24),
            scale=(0.35, 0.038),
            buttons=mode_buttons
        )
        self.action_mode_dropdown.z = 1

        self.record_label = Text("Select Record:", parent=self.pane_element, origin=(0.5, 0), position=(-0.35, 0.16), enabled=False, z=1)
        self.record_dropdown = DropdownMenu(
            text='Select Record', 
            parent=self.pane_element, 
            position=(self.sidebar_center - 0.075, 0.18), 
            scale=(0.35, 0.038), 
            buttons=[], 
            enabled=False
        )
        self.record_dropdown.z = 1
        
        self.dynamic_inputs_container = Entity(parent=self.pane_element, z=1)
        self.field_inputs = {}

        self.create_btn = Button(parent=self.pane_element, text='Create Entry', scale=(0.35, 0.045), position=(self.sidebar_center, -0.32), color=color.green, on_click=self.db_add_entry, enabled=True, z=1)
        self.change_btn = Button(parent=self.pane_element, text='Change', scale=(0.17, 0.045), position=(self.sidebar_center - 0.09, -0.32), color=color.orange, on_click=self.db_update_entry, enabled=False, z=1)
        self.delete_btn = Button(parent=self.pane_element, text='Delete', scale=(0.17, 0.045), position=(self.sidebar_center + 0.09, -0.32), color=color.red, on_click=self.db_delete_entry, enabled=False, z=1)

        self.db_feedback_text = Text("", parent=self.pane_element, position=(self.sidebar_center, -0.38), scale=0.7, origin=(0,0), z=1)
        self.selected_record_id = None
        
        if tables:
            self.rebuild_dynamic_inputs()
            self.refresh_table_records_dropdown()

        # --- BTW Sub-pane Setup ---
        Text("BTW Rate Configuration:", parent=self.pane_btw, position=(self.sidebar_center, 0.32), origin=(0, 0), z=1)
        Text("BTW Rate (%):", parent=self.pane_btw, origin=(0.5, 0), position=(-0.35, 0.24), z=1)
        self.btw_input = InputField(parent=self.pane_btw, default_value=str(self.btw_rate), position=(self.sidebar_center + 0.100, 0.24), scale=(0.35, 0.045), z=1)
        Button(parent=self.pane_btw, text='Save BTW Rate', scale=(0.35, 0.045), position=(self.sidebar_center, 0.10), color=color.azure, on_click=self.save_settings, z=1)

        # --- Profit Sub-pane Setup ---
        Text("Profit Margin Configuration:", parent=self.pane_profit, position=(self.sidebar_center, 0.32), origin=(0, 0), z=1)
        Text("Profit Margin (%):", parent=self.pane_profit, origin=(0.5, 0), position=(-0.35, 0.24), z=1)
        self.profit_input = InputField(parent=self.pane_profit, default_value=str(self.profit_margin), position=(self.sidebar_center + 0.100, 0.24), scale=(0.35, 0.045), z=1)
        Button(parent=self.pane_profit, text='Save Profit Margin', scale=(0.35, 0.045), position=(self.sidebar_center, 0.10), color=color.azure, on_click=self.save_settings, z=1)

        # --- Template Sub-pane Setup with File Browser ---
        Text("Word Document Template Setup:", parent=self.pane_template, position=(self.sidebar_center, 0.32), origin=(0, 0), z=1)
        Text("Template File Path:", parent=self.pane_template, origin=(0.5, 0), position=(-0.35, 0.24), scale=0.8, z=1)
        
        self.template_path_input = InputField(
            parent=self.pane_template, 
            default_value=self.word_template_path, 
            position=(self.sidebar_center + 0.04, 0.24), 
            scale=(0.22, 0.045), 
            z=1
        )
        
        Button(
            parent=self.pane_template, 
            text='Browse...', 
            scale=(0.09, 0.045), 
            position=(self.sidebar_center + 0.225, 0.24), 
            color=color.dark_gray, 
            on_click=self.browse_word_template, 
            z=1
        )

        Text("Tags mapped: [name], [address], [phone], [email], [goods]", parent=self.pane_template, position=(self.sidebar_center, 0.16), origin=(0, 0), scale=0.6, color=color.light_gray, z=1)
        Button(parent=self.pane_template, text='Save Template Path', scale=(0.35, 0.045), position=(self.sidebar_center, 0.08), color=color.azure, on_click=self.save_settings, z=1)

        self.settings_feedback_text = Text("", parent=self.settings_panel, position=(self.sidebar_center, -0.20), scale=0.8, origin=(0,0), z=1)
        self.highlight_active_sub_setting_tab()
        # --- Template Sub-pane Setup with File & Folder Browsers ---
        Text("Word Document Template Setup:", parent=self.pane_template, position=(self.sidebar_center, 0.35), origin=(0, 0), z=1)
        
        # Template Path Row
        Text("Template File:", parent=self.pane_template, origin=(0.5, 0), position=(-0.35, 0.28), scale=0.8, z=1)
        self.template_path_input = InputField(
            parent=self.pane_template, 
            default_value=self.word_template_path, 
            position=(self.sidebar_center + 0.04, 0.28), 
            scale=(0.22, 0.04), 
            z=1
        )
        Button(
            parent=self.pane_template, text='Browse...', scale=(0.09, 0.04), 
            position=(self.sidebar_center + 0.225, 0.28), color=color.dark_gray, 
            on_click=self.browse_word_template, z=1
        )

        # Save Directory Row
        Text("Save Folder:", parent=self.pane_template, origin=(0.5, 0), position=(-0.35, 0.21), scale=0.8, z=1)
        self.save_dir_input = InputField(
            parent=self.pane_template, 
            default_value=getattr(self, 'word_save_directory', ''), 
            position=(self.sidebar_center + 0.04, 0.21), 
            scale=(0.22, 0.04), 
            z=1
        )
        Button(
            parent=self.pane_template, text='Browse...', scale=(0.09, 0.04), 
            position=(self.sidebar_center + 0.225, 0.21), color=color.dark_gray, 
            on_click=self.browse_save_directory, z=1
        )

        Text("Tags mapped: [name], [address], [phone], [email], [goods]", parent=self.pane_template, position=(self.sidebar_center, 0.13), origin=(0, 0), scale=0.6, color=color.light_gray, z=1)
        Button(parent=self.pane_template, text='Save Template Settings', scale=(0.35, 0.045), position=(self.sidebar_center, 0.05), color=color.azure, on_click=self.save_settings, z=1)

    def rebuild_dynamic_inputs(self):
        for child in list(self.dynamic_inputs_container.children):
            destroy(child)
        self.field_inputs = {}

        try:
            cursor = self.db_conn.cursor()
            cursor.execute(f"PRAGMA table_info({self.selected_table_name})")
            columns = [col[1] for col in cursor.fetchall() if col[1] != 'id']

            start_y = 0.10
            step_y = 0.05

            for i, col_name in enumerate(columns):
                y_pos = start_y - (i * step_y)
                Text(f"{col_name.replace('_', ' ').title()}:", parent=self.dynamic_inputs_container, origin=(0.5, 0), position=(-0.35, y_pos), scale=0.8, z=1)
                inp = InputField(parent=self.dynamic_inputs_container, default_value='', position=(self.sidebar_center + 0.1, y_pos), scale=(0.35, 0.04), z=1)
                self.field_inputs[col_name] = inp
        except Exception as e:
            pass

    def switch_sub_setting_tab(self, index):
        self.sub_setting_panels[self.current_sub_setting_index].enabled = False
        self.current_sub_setting_index = index
        self.sub_setting_panels[self.current_sub_setting_index].enabled = True
        self.highlight_active_sub_setting_tab()
        self.settings_feedback_text.text = ""

    def highlight_active_sub_setting_tab(self):
        for i, btn in enumerate(self.sub_setting_buttons):
            btn.color = color.hex('#444444') if i == self.current_sub_setting_index else color.hex('#222222')



    def refresh_table_records_dropdown(self):
        try:
            cursor = self.db_conn.cursor()
            cursor.execute(f"SELECT * FROM {self.selected_table_name}")
            rows = cursor.fetchall()
            
            def pick_record(row_data):
                self.selected_record_id = row_data[0]
                self.record_dropdown.text = f"ID {row_data[0]}: {str(row_data[1])[:15]}"
                
                cursor2 = self.db_conn.cursor()
                cursor2.execute(f"PRAGMA table_info({self.selected_table_name})")
                cols = [col[1] for col in cursor2.fetchall() if col[1] != 'id']
                
                for idx, col_name in enumerate(cols):
                    if col_name in self.field_inputs:
                        val = row_data[idx + 1] if row_data[idx + 1] is not None else ""
                        self.field_inputs[col_name].text = str(val)

            if hasattr(self.record_dropdown, 'buttons') and self.record_dropdown.buttons:
                for b in self.record_dropdown.buttons:
                    destroy(b)
                self.record_dropdown.buttons = []

            rec_buttons = []
            for r in rows:
                label_snippet = f"ID {r[0]}: {str(r[1])[:15]}"
                b = DropdownMenuButton(
                    text=label_snippet, 
                    on_click=Func(pick_record, r)
                )
                rec_buttons.append(b)

            old_pos = self.record_dropdown.position
            old_scale = self.record_dropdown.scale
            
            destroy(self.record_dropdown)
            
            initial_text = f"ID {rows[0][0]}: {str(rows[0][1])[:15]}" if rows else 'No records'
            self.record_dropdown = DropdownMenu(
                text=initial_text,
                parent=self.pane_element,
                position=old_pos,
                scale=old_scale,
                buttons=rec_buttons
            )
            self.record_dropdown.z = 1
            
            # Manually assign world_parent configuration required by Ursina's DropdownMenu internal layout loop
            for i, b in enumerate(self.record_dropdown.buttons):
                b.world_parent = self.record_dropdown
                b.x = 0
                b.y = -(i + 1) * 0.98
                b.enabled = False

            if rows:
                pick_record(rows[0])
            else:
                self.selected_record_id = None
                for inp in self.field_inputs.values():
                    inp.text = ""
        except Exception as e:
            self.db_feedback_text.text = "Error fetching records."

    def db_add_entry(self):
        try:
            cursor = self.db_conn.cursor()
            cursor.execute(f"PRAGMA table_info({self.selected_table_name})")
            columns = [col[1] for col in cursor.fetchall() if col[1] != 'id']
            
            vals = []
            for col_name in columns:
                vals.append(self.field_inputs[col_name].text.strip())

            placeholders = ','.join(['?'] * len(columns))
            cols_joined = ','.join(columns)
            query = f"INSERT INTO {self.selected_table_name} ({cols_joined}) VALUES ({placeholders})"
            
            cursor.execute(query, vals)
            self.db_conn.commit()
            self.db_feedback_text.text = "Entry created successfully!"
            self.db_feedback_text.color = color.green
            self.refresh_table_records_dropdown()
            self.calculate_offerte_totals()
        except Exception as e:
            self.db_feedback_text.text = f"Creation failed: {str(e)[:30]}"
            self.db_feedback_text.color = color.red

    def db_update_entry(self):
        if self.selected_record_id is None:
            self.db_feedback_text.text = "Error: No record selected!"
            self.db_feedback_text.color = color.red
            return

        try:
            cursor = self.db_conn.cursor()
            cursor.execute(f"PRAGMA table_info({self.selected_table_name})")
            columns = [col[1] for col in cursor.fetchall() if col[1] != 'id']
            
            vals = []
            for col_name in columns:
                vals.append(self.field_inputs[col_name].text.strip())

            set_clause = ', '.join([f"{columns[i]} = ?" for i in range(len(columns))])
            query = f"UPDATE {self.selected_table_name} SET {set_clause} WHERE id = ?"
            
            cursor.execute(query, vals + [self.selected_record_id])
            self.db_conn.commit()
            self.db_feedback_text.text = "Entry updated successfully!"
            self.db_feedback_text.color = color.green
            self.refresh_table_records_dropdown()
            self.calculate_offerte_totals()
        except Exception as e:
            self.db_feedback_text.text = f"Update failed: {str(e)[:30]}"
            self.db_feedback_text.color = color.red

    def db_delete_entry(self):
        if self.selected_record_id is None:
            self.db_feedback_text.text = "Error: No record selected!"
            self.db_feedback_text.color = color.red
            return

        try:
            cursor = self.db_conn.cursor()
            cursor.execute(f"DELETE FROM {self.selected_table_name} WHERE id = ?", (self.selected_record_id,))
            self.db_conn.commit()
            self.db_feedback_text.text = f"Record ID {self.selected_record_id} deleted."
            self.db_feedback_text.color = color.green
            self.refresh_table_records_dropdown()
            self.calculate_offerte_totals()
        except Exception as e:
            self.db_feedback_text.text = f"Delete failed: {str(e)[:30]}"
            self.db_feedback_text.color = color.red

    def sync_button_states(self):
        mappings = [
            ('backpoles', [getattr(self, 'backpoles_btn', None)], 'Back Poles'),
            ('left_pane', [getattr(self, 'left_pane_btn', None)], 'Left Panel'),
            ('right_pane', [getattr(self, 'right_pane_btn', None)], 'Right Panel'),
            ('front_panel_left', [getattr(self, 'front_panel_left_btn', None)], 'Front Left Panel'),
            ('front_panel_right', [getattr(self, 'front_panel_right_btn', None)], 'Front Right Panel'),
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
        self.mat_title_text = Text("Per-Element Material Selection:", parent=self.mat_panel, position=(self.sidebar_center, 0.40), origin=(0, 0), z=1)

        roof_pane_options = self.fetch_db_roof_panes()
        side_pane_options = self.fetch_db_side_panes()
        
        top_side_pane_options = list(roof_pane_options)
        for col_name, hex_code in self.db_colors:
            top_side_pane_options.append(f"Panel - Solid {col_name}")

        element_rows = [
            ('Main Frame', 'terrace'),
            ('Roof Top', 'terrace_top'),
            ('Top Side Pane', 'top_side_pane'),
            ('Left Panel', 'left_pane'),     # Fixed from 'left_panel'
            ('Right Panel', 'right_pane'),   # Fixed from 'right_panel'
            ('Front Left Panel', 'front_panel_left'),
            ('Front Right Panel', 'front_panel_right'),
            ('Front Panel (No Poles)', 'front_pane_no_pole')
        ]

        self.element_rows_ui = {}
        start_y = 0.36     
        step_y = 0.095     

        for i, (label_text, entity_key) in enumerate(element_rows):
            y_pos = start_y - (i * step_y)
            label = Text(label_text, parent=self.mat_panel, position=(self.sidebar_center, y_pos), scale=0.85, origin=(0, 0), z=1)
            
            if entity_key == 'terrace_top':
                dropdown_buttons = [
                    DropdownMenuButton(opt, on_click=Func(self.apply_roof_pane_material, opt)) 
                    for opt in roof_pane_options
                ]
            elif entity_key == 'top_side_pane':
                dropdown_buttons = [
                    DropdownMenuButton(opt, on_click=Func(self.apply_top_side_pane_material, opt)) 
                    for opt in top_side_pane_options
                ]
            elif entity_key in ['left_pane', 'right_pane', 'front_panel_left', 'front_panel_right', 'front_pane_no_pole']:
                dropdown_buttons = [
                    DropdownMenuButton(opt, on_click=Func(self.apply_side_pane_material, entity_key, opt)) 
                    for opt in side_pane_options
                ]
            else:
                dropdown_buttons = [
                    DropdownMenuButton(mat[0], on_click=Func(self.apply_element_material, entity_key, mat[0], mat[1])) 
                    for mat in self.db_colors
                ]

            dropdown = DropdownMenu(
                text='Select Material...',
                parent=self.mat_panel,
                position=(self.sidebar_center - 0.175, y_pos - 0.015),
                scale=(0.35, 0.038),
                buttons=dropdown_buttons,
                z=1
            )
            self.element_rows_ui[entity_key] = {'label': label, 'dropdown': dropdown}

        self.update_material_row_visibility()  

    def update_material_row_visibility(self):
        if not hasattr(self, 'element_rows_ui'):
            return
            
        for key, ui_dict in self.element_rows_ui.items():
            if key in ['terrace', 'terrace_top', 'top_side_pane']:
                is_on = True
            elif key in ['left_pane', 'right_pane', 'front_panel_left', 'front_panel_right', 'front_pane_no_pole']:
                is_on = key in self.entities and self.entities[key].enabled
            elif key in self.entities:
                is_on = self.entities[key].enabled
            else:
                is_on = False

            ui_dict['label'].enabled = is_on
            ui_dict['dropdown'].enabled = is_on

    def switch_tab(self, index):
        self.panels[self.current_tab_index].enabled = False
        self.current_tab_index = index
        self.panels[self.current_tab_index].enabled = True
        self.highlight_active_tab()
        self.sync_button_states()
        
        if self.tabs[index] == 'Offerte':
            self.sync_bottom_button_state()
            self.calculate_offerte_totals()
        else:
            self.next_btn.text = 'Next Step ->'
            self.next_btn.color = color.azure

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
            scale_h = max(0.1, 1.2 + (round((cm_h - 200.0) / 100.0) * scale_h if 'scale_h' in locals() else (cm_h - 200.0) / 100.0))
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
            
            self.calculate_offerte_totals()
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

    def apply_top_side_pane_material(self, selection_text):
        self.element_materials['top_side_pane']['mat_name'] = selection_text
        
        matched_hex = '#383E42'
        if 'Panel - Solid' in selection_text:
            for col_name, hex_code in self.db_colors:
                if col_name in selection_text:
                    matched_hex = hex_code
                    break
        else:
            if 'Glas' in selection_text:
                matched_hex = '#D0E8FF'
            else:
                matched_hex = '#EBEBEB'

        self.element_materials['top_side_pane']['hex'] = matched_hex

        if hasattr(self, 'element_rows_ui') and 'top_side_pane' in self.element_rows_ui:
            self.element_rows_ui['top_side_pane']['dropdown'].text = selection_text

        self.refresh_single_entity_material('top_side_pane')

    def apply_side_pane_material(self, entity_key, selection_text):
        self.element_materials[entity_key]['mat_name'] = selection_text
        
        matched_hex = None
        for col_name, hex_code in self.db_colors:
            clean_col = col_name.split(' (')[0]
            if clean_col in selection_text or col_name in selection_text:
                matched_hex = hex_code
                break
                
        if not matched_hex:
            if 'Glas' in selection_text or 'Glass' in selection_text:
                matched_hex = '#D0E8FF'
            else:
                matched_hex = '#383E42'

        self.element_materials[entity_key]['hex'] = matched_hex

        if hasattr(self, 'element_rows_ui') and entity_key in self.element_rows_ui:
            self.element_rows_ui[entity_key]['dropdown'].text = selection_text

        self.refresh_single_entity_material(entity_key)

    def refresh_single_entity_material(self, key):
        if key not in self.entities:
            return
        
        mat_info = self.element_materials[key]
        base_color = color.hex(mat_info['hex'])
        
        is_side_pane = key in ['top_side_pane', 'left_pane', 'right_pane', 'front_panel_left', 'front_panel_right', 'front_pane_no_pole']
        mat_name_lower = mat_info['mat_name'].lower()
        is_paneel = is_side_pane and ('paneel' in mat_name_lower or 'panel' in mat_name_lower)

        if is_paneel:
            is_transparent = False
            alpha_val = 1.0
        else:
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

    def toggle_entity(self, entity_key, btn_prefix):
        entity = self.entities[entity_key]
        entity.enabled = not entity.enabled
        
        button_pairs = {
            'backpoles': [getattr(self, 'backpoles_btn', None)],
            'left_pane': [getattr(self, 'left_pane_btn', None)],
            'right_pane': [getattr(self, 'right_pane_btn', None)],
            'front_panel_left': [getattr(self, 'front_panel_left_btn', None)],
            'front_panel_right': [getattr(self, 'front_panel_right_btn', None)],
        }
        
        for target_btn in button_pairs.get(entity_key, []):
            if target_btn:
                target_btn.text = f'{btn_prefix}: {"ON" if entity.enabled else "OFF"}'
                target_btn.color = color.green if entity.enabled else color.dark_gray

        self.update_material_row_visibility()
        self.calculate_offerte_totals()

    def toggle_front_split(self, entity_key, btn_prefix):
        self.toggle_entity(entity_key, btn_prefix)
        if self.entities['front_panel_left'].enabled or self.entities['front_panel_right'].enabled:
            if self.entities['front_pane_no_pole'].enabled:
                self.entities['front_pane_no_pole'].enabled = False
                self.front_pane_no_pole_btn.text = 'Front Panel (No Poles): OFF'
                self.front_pane_no_pole_btn.color = color.dark_gray
        self.update_material_row_visibility()
        self.calculate_offerte_totals()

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
        self.calculate_offerte_totals()
    def browse_save_directory(self):
        import tkinter as tk
        from tkinter import filedialog
        
        root = tk.Tk()
        root.withdraw()
        root.attributes('-topmost', True)
        
        dir_path = filedialog.askdirectory(title="Select Offerte Save Directory")
        
        if dir_path:
            self.save_dir_input.text = dir_path
            self.word_save_directory = dir_path
            self.save_settings()

    def capture_terrace_2d_image(self, output_filename="terrace_view.png"):
        # 1. Hide the house so only the terrace is visible[cite: 1]
        original_house_enabled = self.entities['house'].enabled
        self.entities['house'].enabled = False

        # 2. Store original camera positions/settings
        orig_cam_pos = camera.position
        orig_cam_rot = camera.rotation
        orig_ortho = camera.orthographic
        orig_fov = camera.fov

        # 3. Position camera for a clean 2D orthogonal elevation view of the terrace
        camera.orthographic = True
        camera.fov = 6
        camera.position = (self.entities['terrace'].x, self.entities['terrace'].y + 1.0, -12)
        camera.rotation = (0, 0, 0)

        # Force frame update
        base.update()

        # 4. Save screenshot safely using Panda3D's window buffer
        full_path = os.path.abspath(output_filename)
        base.win.saveScreenshot(Filename(full_path))

        # 5. Restore house visibility and camera settings
        self.entities['house'].enabled = original_house_enabled
        camera.orthographic = orig_ortho
        camera.fov = orig_fov
        camera.position = orig_cam_pos
        camera.rotation = orig_cam_rot
        base.update()

        return full_path 



    def update_layout(self):
        self.window_ent.x = window.top_right.x
