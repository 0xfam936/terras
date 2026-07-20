from ursina import *


def apply_material_recursively(entity, is_glass=False):
    if is_glass:
        entity.texture = None
        entity.transparent = True
        entity.color = color.rgba(150, 180, 220, 100)
        entity.alpha = 0.4          # Forces the engine to blend the transparency
        entity.unlit = True         # Prevents lighting from making the glass solid white
        entity.double_sided = True  # Ensures both sides of the glass render
    else:
        entity.texture = None
        entity.color = color.hex('#2A2D34')
        
    for child in entity.children:
        apply_material_recursively(child, is_glass)


def create_world():
    Sky()

    sun = DirectionalLight(shadows=True)
    sun.look_at(Vec3(1, -1, 1))
    AmbientLight(color=color.rgba(100, 100, 100, 0.1))

    ground = Entity(model='plane', scale=(200, 1, 200), color=color.hex('#1A3318'), collider='box')
    house = Entity(model='assets/models/Home.obj', position=(0, 0, 0), collider='box')
    terrace_pos = (-8.92, 0.00, 7.70) 

    # --- Terrace Frame ---
    terrace = Entity(
        model='assets/models/terras.glb', position=terrace_pos, scale=(1.2, 1.2, 1.2), 
        rotation_y=90, collider='mesh'
    )
    # Apply frame material through all layers
    apply_material_recursively(terrace, is_glass=False)

    # --- Terrace Glass ---
# 1. Create the entity with transparent settings applied directly to it
    terrace_top = Entity(
        model='assets/models/top_panes.glb', 
        position=terrace_pos, 
        scale=(1.2, 1.2, 1.2),                             
        rotation_y=90, 
        collider='mesh', 
        transparent=True, 
        color=color.rgba(150, 180, 220, 80)
    )
    
    # 2. Force Ursina to drop any solid textures baked into the GLB
    terrace_top.texture = None 
    
    # (Delete the 'for child in terrace_top.children:' loop completely)
# Apply glass material through all layers
    apply_material_recursively(terrace_top, is_glass=True)
        
    return terrace, terrace_top, house
