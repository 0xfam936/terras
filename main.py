import os
from panda3d.core import loadPrcFileData, AntialiasAttrib
loadPrcFileData('', 'framebuffer-multisample 1')
loadPrcFileData('', 'multisamples 8')

from ursina import *
from world import create_world
from ui import SplitUI
import setup_database

# Only run setup if database.db does not exist[cite: 4]
if not os.path.exists('terras.db'):
    setup_database.create_and_populate_db('terras.db')

app = Ursina()

render.setAntialias(AntialiasAttrib.MMultisample)

START_POS = (-60.12, 15.09, -25.55)
START_ROT = (10.12, 76.77, 0.00)

camera.position = START_POS
camera.rotation = START_ROT

window.fps_counter.enabled = False
window.exit_button.enabled = False

entities = create_world()
ui = SplitUI(entities, START_POS, START_ROT)

# --- Top-Left Control Buttons Setup ---

def reset_camera():
    camera.position = START_POS
    camera.rotation = START_ROT
    mouse.locked = False

# Placed in the former 'Maximize Screen' position
reset_btn = Button(
    parent=camera.ui, 
    text='Reset View', 
    scale=(0.18, 0.04), 
    position=(-0.51, 0.46), 
    color=color.dark_gray, 
    on_click=reset_camera, 
    z=20
)

def update():
    ui.update_layout()
    move_speed = 10 * time.dt
    vertical_speed = 20 * time.dt  
    look_sensitivity = 100  

    # Ensure movement works smoothly via keyboard controls
    if held_keys['w'] or held_keys['up arrow']: camera.position += camera.forward * move_speed
    if held_keys['s'] or held_keys['down arrow']: camera.position -= camera.forward * move_speed
    if held_keys['a'] or held_keys['left arrow']: camera.position -= camera.right * move_speed
    if held_keys['d'] or held_keys['right arrow']: camera.position += camera.right * move_speed
    if held_keys['e'] or held_keys['+']: camera.position += camera.up * vertical_speed
    if held_keys['q'] or held_keys['-']: camera.position -= camera.up * vertical_speed

    if mouse.locked:
        camera.rotation_y += mouse.velocity[0] * look_sensitivity
        camera.rotation_x -= mouse.velocity[1] * look_sensitivity 

def input(key):
    if key == 'escape':
        mouse.locked = False
    
    if key == 'left mouse down':
        sidebar_left_edge = ui.sidebar_center - (ui.sidebar_width / 2.0)
        
        # Lock mouse if clicking the left side, as long as it's not a UI Button
        if mouse.x < sidebar_left_edge and not isinstance(mouse.hovered_entity, Button): 
            mouse.locked = True

app.run()
