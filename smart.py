import bpy
from bpy.app.handlers import persistent
from .rigging import is_ren_rig
from .event import EventMan as evt

_last_active_pbone = None
_last_active_object = None
_previous_mode = None

# auto toggle IK/FK bone collections based on IK<->FK parameter
def on_ikfk_changed(obj, pbones):
    toggle_names = ["toggle_leg_L", "toggle_leg_R", "toggle_arm_L", "toggle_arm_R"]
    bone_names = ["FK.foot.L", "FK.foot.R","FK.hand.L", "FK.hand.R"]
    fk_collections = ["Leg.L (FK)", "Leg.R (FK)", "Arm.L (FK)", "Arm.R (FK)"]
    ik_collections = ["Leg.L (IK)", "Leg.R (IK)", "Arm.L (IK)", "Arm.R (IK)"]

    for pbone in pbones:
        index = bone_names.index(pbone.name) if pbone.name in bone_names else -1
        if index == -1:
            continue

        fk_collection = fk_collections[index]
        ik_collection = ik_collections[index]
        toggle_name = toggle_names[index]
        toggle = obj.data.ren_rig_props.get(toggle_name)

        if not toggle:
            obj.data.collections[fk_collection].is_visible = False
            obj.data.collections[ik_collection].is_visible = False
        else:
            cur_ikfk = pbone["ikfk"][0]
            obj.data.collections[fk_collection].is_visible = cur_ikfk>0.0
            obj.data.collections[ik_collection].is_visible = cur_ikfk<1.0

def on_active_object_change(last, current):
    if current is None:
        return
    if not is_ren_rig(current):
        return

    # save the current IK/FK state when ren rig is active
    holder_names = ["FK.foot.L", "FK.foot.R","FK.hand.L", "FK.hand.R"]
    for i,name in enumerate(holder_names):
        current.data.ren_rig_props.pre_ikfk[i] = current.pose.bones.get(name)["ikfk"][0]

def check_active_pose_bone():
    global _last_active_pbone

    obj = bpy.context.object
    if not obj or obj.type != 'ARMATURE':
        return

    if bpy.context.mode != 'POSE':
        return

    pbone = bpy.context.active_pose_bone

    if pbone != _last_active_pbone:
        _last_active_pbone = pbone
        evt.trigger('on_pose_bone_changed', {'pbone': pbone})

def check_active_object():
    global _last_active_object
    obj = bpy.context.object
    if obj != _last_active_object:
        on_active_object_change(_last_active_object, obj)
        _last_active_object = obj

def check_pose_mode():
    global _previous_mode
    
    if bpy.context.active_object is None:
        return

    active_obj = bpy.context.active_object
    
    current_mode = active_obj.mode
    
    if _previous_mode is not None and current_mode != _previous_mode:
        if current_mode == 'POSE':
            evt.trigger('on_pose_mode_enter', {'object': bpy.context.active_object})
        elif _previous_mode == 'POSE':
            evt.trigger('on_pose_mode_exit', {'object': bpy.context.active_object})
    
    _previous_mode = current_mode

def check_ikfk_change():
    obj = bpy.context.object
    if obj is None:
        return

    if not is_ren_rig(obj):
        return

    if bpy.context.mode != 'POSE':
        return

    _last_ikfk = obj.data.ren_rig_props.pre_ikfk

    names = ["FK.foot.L", "FK.foot.R","FK.hand.L", "FK.hand.R"]

    is_dirty = False
    dirty_bones = []
    for i, name in enumerate(names):
        pb = obj.pose.bones.get(name)
        if not pb:
            continue

        val = pb["ikfk"][0]

        if val != _last_ikfk[i]:
            obj.data.ren_rig_props.pre_ikfk[i] = val
            is_dirty = True
            dirty_bones.append(pb)

    if is_dirty:
        on_ikfk_changed(obj, dirty_bones)

@persistent
def depsgraph_watcher(scene, depsgraph):
    check_active_object()
    check_active_pose_bone()
    check_pose_mode()
    check_ikfk_change()

@persistent  
def on_file_loaded(scene):
    global _previous_mode, _last_active_pbone, _last_active_object
    _last_active_pbone = None
    _last_active_object = None
    _previous_mode = None

def register():
    bpy.app.handlers.depsgraph_update_post.append(depsgraph_watcher)
    bpy.app.handlers.load_post.append(on_file_loaded)

def unregister():
    bpy.app.handlers.depsgraph_update_post.remove(depsgraph_watcher)
    bpy.app.handlers.load_post.remove(on_file_loaded)
    