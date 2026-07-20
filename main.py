from panda3d.core import loadPrcFileData
loadPrcFileData('', 'framebuffer-multisample 1')
loadPrcFileData('', 'multisamples 8')

from ursina import *
from world import create_world
from ui import SplitUI

app = Ursina()

START_POS = (-60.12, 15.09, -25.55)
START_ROT = (10.12, 76.77, 0.00)

camera.position = START_POS
camera.rotation = START_ROT
# Removed camera.shader = fxaa_shader

window.fps_counter.enabled = False
window.exit_button.enabled = False


window.fps_counter.enabled = False
window.exit_button.enabled = False

# Ontvang nu 3 variabelen uit de wereld (inclusief het huis)
terrace, terrace_top, house = create_world()

# Geef het huis door aan de UI
ui = SplitUI(terrace, terrace_top, house, START_POS, START_ROT)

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
        if ui.is_maximized or mouse.x < 0:
            mouse.locked = True

    if key == 'c':
        print(f"COPY THIS -> camera.position = ({camera.x:.2f}, {camera.y:.2f}, {camera.z:.2f})")
        print(f"COPY THIS -> camera.rotation = ({camera.rotation_x:.2f}, {camera.rotation_y:.2f}, {camera.rotation_z:.2f})")
        
    if key == 'r':
        ui.reset_camera()

app.run()
