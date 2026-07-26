from panda3d.core import loadPrcFileData, AntialiasAttrib
loadPrcFileData('', 'framebuffer-multisample 1')
loadPrcFileData('', 'multisamples 8')  # Or 4 if 8 causes performance issues

from ursina import *
from world import create_world
from ui import SplitUI
import setup_database

# Initialize DB using the updated function name
setup_database.setup_complete_database()

app = Ursina()

# --- THE MISSING PIECE ---
# Force the renderer to actually use the multisampling on your models
render.setAntialias(AntialiasAttrib.MMultisample)
# -------------------------

START_POS = (-60.12, 15.09, -25.55)
START_ROT = (10.12, 76.77, 0.00)

camera.position = START_POS
camera.rotation = START_ROT

window.fps_counter.enabled = False
window.exit_button.enabled = False

# Fetch all models as a single dictionary and load UI
entities = create_world()
ui = SplitUI(entities, START_POS, START_ROT)

def update():
    ui.update_layout()

    move_speed = 10 * time.dt
    vertical_speed = 20 * time.dt  
    look_sensitivity = 100  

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
        if mouse.x < 0: 
            mouse.locked = True

app.run()
