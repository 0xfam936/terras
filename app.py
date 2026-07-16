from ursina import *
from ursina.shaders import lit_with_shadows_shader
import random

app = Ursina()

# 1. APPLY REALISTIC SHADER
Entity.default_shader = lit_with_shadows_shader

# 2. ADD LIGHTING & SHADOWS
sun = DirectionalLight(shadows=True)
sun.look_at(Vec3(1, -1, 1))
AmbientLight(color=color.rgba(100, 100, 100, 0.1))

# 3. FIX THE GROUND
ground = Entity(
    model='plane',
    scale=(200, 1, 200),
    color=color.hex('#1A3318'),
    collider='box'
)

# 4. LOAD THE HOUSE
house = Entity(
    model='assets/models/home.obj',
    position=(0, 0, 0),
    collider='mesh'
)

# 4.5 LOAD THE TERRACE
# Set Y back to 0 so it sits on the grass
terrace_pos = (-8.5, 0, 2.5) 

terrace = Entity(
    # CHANGE .obj to .glb
    model='assets/models/terras.glb', 
    position=terrace_pos,
    scale=1, 
    rotation_y=90, 
    collider='mesh'
)

# 5. SPAWN A COZY LAWN
spacing = 2.0
grass_master = Entity()

x_pos = -15.0
while x_pos < 15.0:
    z_pos = -15.0
    while z_pos < 15.0:

        # Don't spawn grass inside the 16x16 house area
        if not (-8 < x_pos < 8 and -8 < z_pos < 8):
            offset_x = random.uniform(-0.4, 0.4)
            offset_z = random.uniform(-0.4, 0.4)

            Entity(
                parent=grass_master,
                model='assets/models/grass.obj',
                position=(x_pos + offset_x, 0, z_pos + offset_z),
                rotation_y=random.uniform(0, 360),
                scale=random.uniform(1.8, 2.5),
                color=color.hex('#458B00'),
                double_sided=True
            )
        z_pos += spacing
    x_pos += spacing









# 7. CUSTOM CONTROLS (Movement)
def update():
    move_speed = 10 * time.dt
    vertical_speed = 20 * time.dt  
    look_sensitivity = 100  

    # --- MOUSE LOOK (Only when locked!) ---
    if mouse.locked:
        camera.rotation_y += mouse.velocity[0] * look_sensitivity
        camera.rotation_x -= mouse.velocity[1] * look_sensitivity 

    # --- UP / DOWN (+ and - Keys) ---
    if held_keys['+'] or held_keys['=']:
        camera.position += camera.up * vertical_speed
    if held_keys['-']:
        camera.position -= camera.up * vertical_speed

    # --- FORWARD / BACKWARD ---
    if held_keys['up arrow']:
        camera.position += camera.forward * move_speed
    if held_keys['down arrow']:
        camera.position -= camera.forward * move_speed

    # --- LEFT & RIGHT ---
    if held_keys['left arrow']:
        camera.position -= camera.right * move_speed
    if held_keys['right arrow']:
        camera.position += camera.right * move_speed


# 8. MOUSE LOCK TOGGLE (Esc to unlock, Click to lock)
def input(key):
    if key == 'escape':
        mouse.locked = False
    
    if key == 'left mouse down':
        mouse.locked = True

app.run()









