from ursina import *

# 1. Initialize the Ursina engine
app = Ursina()

# 2. Setup the Environment
# Adding a simple ground plane so the grass isn't floating in an empty void
ground = Entity(
    model='plane',
    scale=(10, 1, 10),
    color=color.dark_gray,
    collider='box'
)

# 3. Setup the Grass Entity
# Using the exact file path from your previous directory tree
grass_blade = Entity(
    model='assets/models/grass.obj',
    texture='assets/models/textures/grass.png', # Point to the unpacked image
    scale=(1, 1, 1),
    position=(0, 0, 0)
)
# 5. Run the application
app.run()
