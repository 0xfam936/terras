from ursina import *
from ursina.prefabs.dropdown_menu import DropdownMenu, DropdownMenuButton


class SplitUI:
    def __init__(self, terrace, terrace_top, house, start_pos, start_rot):
        self.terrace = terrace
        self.terrace_top = terrace_top
        self.house = house  
        self.start_pos = start_pos
        self.start_rot = start_rot
        self.is_maximized = False
        
        # Save start positions
        self.terrace_start_x = terrace.x  
        self.terrace_start_z = terrace.z
        self.house_start_scale = 1.0

        # Background
        self.right_bg = Entity(parent=camera.ui, model='quad', color=color.hex('#1E1E1E'), origin=(-0.5, 0), position=(0, 0), scale=(5, 2), z=1)
        
        # ==========================================
        # SCREEN 1: DIMENSIONS
        # ==========================================
        self.ui_panel = Entity(parent=camera.ui, y=0.35)

        header1 = Text("Terrace Dimensions", origin=(0, 0), scale=1.5)
        lbl_w = Text("Width (m):", origin=(0.5, 0))
        self.width_input = InputField(default_value='5.0', scale=(0.15, 0.05))
        lbl_h = Text("Height (m):", origin=(0.5, 0))
        self.height_input = InputField(default_value='2.0', scale=(0.15, 0.05))
        lbl_d = Text("Depth (m):", origin=(0.5, 0))
        self.depth_input = InputField(default_value='3.0', scale=(0.15, 0.05))

        self.apply_btn = Button(text='Apply Changes', scale=(0.25, 0.08), color=color.azure, highlight_scale=1, pressed_scale=1, on_click=self.apply_scale)
        self.reset_cam_btn = Button(text='Reset Camera', scale=(0.25, 0.08), color=color.dark_gray, highlight_scale=1, pressed_scale=1, on_click=self.reset_camera)
        self.maximize_btn = Button(text='Maximize 3D', scale=(0.25, 0.08), color=color.gray, highlight_scale=1, pressed_scale=1, on_click=self.toggle_maximize)
        
        self.to_mat_btn = Button(text='Edit Materials ->', scale=(0.25, 0.08), color=color.orange, highlight_scale=1, pressed_scale=1, on_click=self.show_materials)

        rows1 = [
            [header1], [], 
            [lbl_w, self.width_input],  
            [lbl_h, self.height_input], 
            [lbl_d, self.depth_input],  
            [], [self.apply_btn], [self.reset_cam_btn], [self.maximize_btn], [], [self.to_mat_btn]
        ]

        current_y = 0
        for row in rows1:  
            if len(row) == 0:
                current_y -= 0.05
                continue
                
            if len(row) == 1:
                row[0].parent = self.ui_panel
                row[0].position = (0, current_y)
            elif len(row) == 2:
                row[0].parent = self.ui_panel
                row[0].position = (-0.08, current_y) 
                row[1].parent = self.ui_panel
                row[1].position = (0.08, current_y)  
            current_y -= 0.08 


        # ==========================================
        # SCREEN 2: MATERIALS (DROPDOWN SELECTION)
        # ==========================================
        self.mat_panel = Entity(parent=camera.ui, y=0.35, enabled=False) 

        header2 = Text("Terrace Styling", origin=(0, 0), scale=1.5)
        
        # 1. Dropdown for Frame Color
        self.frame_dropdown = DropdownMenu(
            text='Frame: Dark Grey',
            buttons=(
                DropdownMenuButton('Dark Grey', on_click=Func(self.set_frame_color, '#2A2D34', 'Dark Grey')),
                DropdownMenuButton('White', on_click=Func(self.set_frame_color, '#FFFFFF', 'White')),
                DropdownMenuButton('Wood', on_click=Func(self.set_frame_color, '#A0522D', 'Wood')) 
            ),
            scale=(0.35, 0.08) # <--- INCREASED THICKNESS
        )
        self.frame_dropdown.z = -10 

        # 2. Dropdown for Roof Material
        self.roof_dropdown = DropdownMenu(
            text='Roof: Glass',
            buttons=(
                DropdownMenuButton('Glass (Clear)', on_click=Func(self.set_roof_material, 'glass', 'Glass')),
                DropdownMenuButton('Plastic (Opaque)', on_click=Func(self.set_roof_material, 'plastic', 'Plastic')),
                DropdownMenuButton('Iron (Solid)', on_click=Func(self.set_roof_material, 'iron', 'Iron'))
            ),
            scale=(0.35, 0.08) # <--- INCREASED THICKNESS
        )
        self.roof_dropdown.z = -5


        self.to_dim_btn = Button(text='<- Back to Dimensions', scale=(0.25, 0.08), color=color.orange, highlight_scale=1, pressed_scale=1, on_click=self.show_dimensions)

        rows2 = [
            [header2], [],
            [self.frame_dropdown], [], [], # Added extra spacers so the dropdown has room to fall down
            [self.roof_dropdown], [], [],
            [self.to_dim_btn]
        ]

        current_y = 0
        for row in rows2:
            if len(row) == 0:
                current_y -= 0.05
                continue
                
            row[0].parent = self.mat_panel
            row[0].position = (0, current_y)
            current_y -= 0.08

        # Floating Restore Button
        self.restore_btn = Button(parent=camera.ui, text='Restore Split', scale=(0.2, 0.05), color=color.gray, enabled=False, highlight_scale=1, pressed_scale=1, on_click=self.toggle_maximize)

    # ==========================================
    # MENU SWITCHING
    # ==========================================
    def show_materials(self):
        self.ui_panel.enabled = False
        self.mat_panel.enabled = True

    def show_dimensions(self):
        self.mat_panel.enabled = False
        self.ui_panel.enabled = True

    # ==========================================
    # MATERIAL LOGIC
    # ==========================================
    def set_frame_color(self, hex_code, name):
        new_color = color.hex(hex_code)
        self.terrace.color = new_color
        for child in self.terrace.children:
            child.color = new_color
            
        # Update the dropdown text to show what is currently selected
        self.frame_dropdown.text = f'Frame: {name}'

    def set_roof_material(self, mat_type, name):
        if mat_type == 'glass':
            mat_color = color.rgba(150, 180, 220, 100)
            trans = True
            alpha_val = 0.4
            is_unlit = True
        elif mat_type == 'plastic':
            mat_color = color.rgba(240, 240, 240, 220) 
            trans = True
            alpha_val = 0.8
            is_unlit = False
        elif mat_type == 'iron':
            mat_color = color.hex('#3A3D42') 
            trans = False
            alpha_val = 1.0
            is_unlit = False

        # Apply to the parent entity
        self.terrace_top.color = mat_color
        self.terrace_top.transparent = trans
        self.terrace_top.alpha = alpha_val
        self.terrace_top.unlit = is_unlit
        
        # Apply to all child meshes
        for child in self.terrace_top.children:
            child.color = mat_color
            child.transparent = trans
            child.alpha = alpha_val
            child.unlit = is_unlit
            
        # Update the dropdown text to show what is currently selected
        self.roof_dropdown.text = f'Roof: {name}' 
    # ==========================================
    # DIMENSION & SCALING LOGIC
    # ==========================================
    def apply_scale(self):
        try:
            meters_w = float(self.width_input.text)
            meters_h = float(self.height_input.text)
            meters_d = float(self.depth_input.text)

            steps_w = round((meters_w - 5.0) / 0.1)
            steps_h = round((meters_h - 2.0) / 0.1)
            steps_d = round((meters_d - 3.0) / 0.1)

            scale_step = 0.024 
            
            scale_w = 1.2 + (steps_w * scale_step)
            scale_h = 1.2 + (steps_h * scale_step)
            scale_d = 1.2 + (steps_d * scale_step)

            scale_w = max(0.1, scale_w)
            scale_h = max(0.1, scale_h)
            scale_d = max(0.1, scale_d)

            self.terrace.scale = (scale_w, scale_h, scale_d)
            self.terrace_top.scale = (scale_w, scale_h, scale_d)

            y_shift_multiplier = 1.5 
            y_offset = (scale_h - 1.2) * y_shift_multiplier
            
            z_shift_multiplier = 4.5 
            z_offset = (scale_w - 1.2) * z_shift_multiplier

            x_shift_multiplier = 4.5 
            x_offset = (scale_d - 1.2) * x_shift_multiplier
            
            self.terrace.y = 0.00 + y_offset
            self.terrace_top.y = 0.00 + y_offset
            
            self.terrace.z = self.terrace_start_z + z_offset
            self.terrace_top.z = self.terrace_start_z + z_offset

            self.terrace.x = self.terrace_start_x - x_offset
            self.terrace_top.x = self.terrace_start_x - x_offset

            house_scale_y = self.house_start_scale
            if meters_h > 2.8:
                house_scale_y += (meters_h - 2.8) * 0.25
            self.house.scale = (self.house_start_scale, house_scale_y, self.house_start_scale)

        except ValueError:
            pass 

    def reset_camera(self):
        camera.position = self.start_pos
        camera.rotation = self.start_rot

    def toggle_maximize(self):
        self.is_maximized = not self.is_maximized
        self.right_bg.enabled = not self.is_maximized
        self.ui_panel.enabled = False
        self.mat_panel.enabled = False
        self.restore_btn.enabled = self.is_maximized
        
        if not self.is_maximized:
            self.ui_panel.enabled = True

    def update_layout(self):
        center_x = window.top_right.x / 2
        ui_scale = min(1.0, window.top_right.x * 1.1) 
        
        self.ui_panel.x = center_x
        self.ui_panel.scale = ui_scale
        
        self.mat_panel.x = center_x
        self.mat_panel.scale = ui_scale
        
        self.restore_btn.position = window.top_right + Vec2(-0.15, -0.05)
