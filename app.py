from ursina import *

app = Ursina()

# --- CAMERA START POSITION & ROTATION ---
# Save the exact starting coordinates to variables so we can return to them later
START_POS = (-60.12, 15.09, -25.55)
START_ROT = (10.12, 76.77, 0.00)

camera.position = START_POS
camera.rotation = START_ROT

# HIDE DEFAULT TOP-RIGHT UI
window.fps_counter.enabled = False
window.exit_button.enabled = False

# 1. LIGHTING & GROUND
sun = DirectionalLight(shadows=True)
sun.look_at(Vec3(1, -1, 1))
AmbientLight(color=color.rgba(100, 100, 100, 0.1))

ground = Entity(model='plane', scale=(200, 1, 200), color=color.hex('#1A3318'), collider='box')

# 2. LOAD MODELS (House, Terrace, Top Panes)
house = Entity(model='assets/models/Home.obj', position=(0, 0, 0), collider='mesh')

terrace_pos = (-8.92, 0.00, 7.70) 
terrace = Entity(
    model='assets/models/terras.glb', position=terrace_pos, scale=(1.2, 1.2, 1.2), 
    rotation_y=90, collider='mesh', texture='white_cube', color=color.hex('#2A2D34')
)
for child in terrace.children:
    child.texture = 'white_cube'      
    child.color = color.hex('#2A2D34')

terrace_top = Entity(
    model='assets/models/top_panes.glb', position=terrace_pos, scale=(1.2, 1.2, 1.2),                             
    rotation_y=90, collider='mesh', transparent=True, texture='white_cube', color=color.rgba(150, 180, 220, 80)
)
for child in terrace_top.children:
    child.texture = 'white_cube'      
    child.transparent = True
    child.color = color.rgba(150, 180, 220, 80)


# =================================================================
# --- SPLIT SCREEN UI SETUP (AUTO-LAYOUT) ---
# =================================================================

# 1. Solid background for the right panel
right_bg = Entity(
    parent=camera.ui, model='quad', color=color.hex('#1E1E1E'), 
    origin=(-0.5, 0), position=(0, 0), scale=(5, 2), z=1 
)

# 2. Master UI Container 
ui_panel = Entity(parent=camera.ui, y=0.35)

# 3. Define Elements
header = Text("Terrace Dimensions", origin=(0, 0), scale=1.5)

lbl_w = Text("Width (X):", origin=(0.5, 0))
width_input = InputField(default_value='1.2', scale=(0.15, 0.05))

lbl_h = Text("Height (Y):", origin=(0.5, 0))
height_input = InputField(default_value='1.2', scale=(0.15, 0.05))

lbl_d = Text("Depth (Z):", origin=(0.5, 0))
depth_input = InputField(default_value='1.2', scale=(0.15, 0.05))

def apply_scale():
    try:
        w, h, d = float(width_input.text), float(height_input.text), float(depth_input.text)
        terrace.scale = (w, h, d)
        terrace_top.scale = (w, h, d)
    except ValueError:
        pass 

apply_btn = Button(text='Apply Changes', scale=(0.25, 0.08), color=color.azure, on_click=apply_scale)

# Reset Logic Setup
def reset_camera():
    camera.position = START_POS
    camera.rotation = START_ROT

reset_cam_btn = Button(text='Reset Camera', scale=(0.25, 0.08), color=color.dark_gray, on_click=reset_camera)

# Maximize Logic Setup
is_maximized = False
restore_btn = Button(parent=camera.ui, text='Restore Split', scale=(0.2, 0.05), color=color.gray, enabled=False)

def toggle_maximize():
    global is_maximized
    is_maximized = not is_maximized
    ui_panel.enabled = not is_maximized
    right_bg.enabled = not is_maximized
    restore_btn.enabled = is_maximized

maximize_btn = Button(text='Maximize 3D', scale=(0.25, 0.08), color=color.gray, on_click=toggle_maximize)
restore_btn.on_click = toggle_maximize


# 4. THE AUTO-LAYOUT ENGINE
rows = [
    [header],              
    [],                    
    [lbl_w, width_input],  
    [lbl_h, height_input], 
    [lbl_d, depth_input],  
    [],                    
    [apply_btn],
    [reset_cam_btn],        # <-- Added Reset Button to the layout    
    [maximize_btn]         
]

current_y = 0
for row in rows:
    if len(row) == 1:
        row[0].parent = ui_panel
        row[0].position = (0, current_y)
    elif len(row) == 2:
        row[0].parent = ui_panel
        # Slightly wider spacing (-0.08 / 0.08) so text doesn't squish when window is narrow
        row[0].position = (-0.08, current_y) 
        row[1].parent = ui_panel
        row[1].position = (0.08, current_y)  
        
    current_y -= 0.08 


# =================================================================
# --- CUSTOM MOVEMENT & CONTROLS ---
# =================================================================

def update():
    # --- DYNAMIC UI ANCHORS & SCALING ---
    # Keeps the panel perfectly centered in the right half
    ui_panel.x = window.top_right.x / 2
    
    # DYNAMIC SCALING: Shrinks the entire UI if the window gets too narrow
    ui_panel.scale = min(1.0, window.top_right.x * 1.1) 
    
    restore_btn.position = window.top_right + Vec2(-0.15, -0.05)

    move_speed = 10 * time.dt
    vertical_speed = 20 * time.dt  
    look_sensitivity = 100  

    # Restrict movement entirely to mouse lock
    if mouse.locked:
        camera.rotation_y += mouse.velocity[0] * look_sensitivity
        camera.rotation_x -= mouse.velocity[1] * look_sensitivity 

        if held_keys['w'] or held_keys['up arrow']: camera.position += camera.forward * move_speed
        if held_keys['s'] or held_keys['down arrow']: camera.position -= camera.forward * move_speed
        if held_keys['a'] or held_keys['left arrow']: camera.position -= camera.right * move_speed
        if held_keys['d'] or held_keys['right arrow']: camera.position += camera.right * move_speed
        if held_keys['e'] or held_keys['+']: camera.position += camera.up * vertical_speed
        if held_keys['q'] or held_keys['-']: camera.position -= camera.up * vertical_speed

def input(key):
    if key == 'escape':
        mouse.locked = False
    
    if key == 'left mouse down':
        if is_maximized or mouse.x < 0:
            mouse.locked = True

    if key == 'c':
        print(f"COPY THIS -> camera.position = ({camera.x:.2f}, {camera.y:.2f}, {camera.z:.2f})")
        print(f"COPY THIS -> camera.rotation = ({camera.rotation_x:.2f}, {camera.rotation_y:.2f}, {camera.rotation_z:.2f})")
        
    # --- RESET HOTKEY ---
    if key == 'r':
        reset_camera()

app.run()
