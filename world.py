from ursina import *

def apply_material_recursively(entity, is_glass=False):
    if is_glass:
        entity.texture = None
        entity.transparent = True
        entity.color = color.rgba(150, 180, 220, 100)
        entity.alpha = 0.4          
        entity.unlit = True         
        entity.double_sided = True  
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

    # Main Terrace
    terrace = Entity(model='assets/models/terras.glb', position=terrace_pos, scale=(1.2, 1.2, 1.2), rotation_y=90, collider='mesh')
    apply_material_recursively(terrace, is_glass=False)

    # Top Panes (Roof)
    terrace_top = Entity(model='assets/models/top_panes.glb', position=terrace_pos, scale=(1.2, 1.2, 1.2), rotation_y=90, collider='mesh', transparent=True)
    apply_material_recursively(terrace_top, is_glass=True)
    
    # Side Panes
    left_pane = Entity(model='assets/models/left_panel.glb', position=terrace_pos, scale=(1.2, 1.2, 1.2), rotation_y=90, enabled=False)
    apply_material_recursively(left_pane, is_glass=True)
    
    right_pane = Entity(model='assets/models/right_panel.glb', position=terrace_pos, scale=(1.2, 1.2, 1.2), rotation_y=90, enabled=False)
    apply_material_recursively(right_pane, is_glass=True)

    # Front Panes (Left & Right)
    front_panel_left = Entity(model='assets/models/front_panel_left.glb', position=terrace_pos, scale=(1.2, 1.2, 1.2), rotation_y=90, enabled=False)
    apply_material_recursively(front_panel_left, is_glass=True)

    front_panel_right = Entity(model='assets/models/front_panel_right.glb', position=terrace_pos, scale=(1.2, 1.2, 1.2), rotation_y=90, enabled=False)
    apply_material_recursively(front_panel_right, is_glass=True)

    # Door Placeholder
    door = Entity(model='cube', position=(-8.92, 1.2, 9.5), scale=(1.5, 2.2, 0.1), color=color.rgba(200, 200, 200, 150), transparent=True, enabled=False)
    door_frame = Entity(parent=door, model='wireframe_cube', color=color.hex('#2A2D34'), scale=(1.05, 1.05, 1.5))

    entities = {
        'house': house,
        'terrace': terrace,
        'terrace_top': terrace_top,
        'left_pane': left_pane,
        'right_pane': right_pane,
        'front_panel_left': front_panel_left,
        'front_panel_right': front_panel_right,
        'door': door
    }
        
    return entities
