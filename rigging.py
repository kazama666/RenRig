import bpy
import math
from mathutils import Vector
from bpy.types import PoseBone

source_armature = None
regenerate_data = []
rig = None
data = None
settings = None
eb = None

deg2rad = math.pi / 180
half_pi = math.pi * 0.5
sides = [".L", ".R"]
 
def buildRig(activeObject: bpy.types.Object, rig_prop):
    global source_armature, rig, data, settings, eb
    settings = rig_prop
 
    if activeObject.type != 'ARMATURE':
        print(f"Error: Selected object '{activeObject.name}' is not an armature.")
        return False
    
    source_armature = activeObject
    print(f"RenRig is rigging for armature: {activeObject.name}")
    
    bpy.ops.object.mode_set(mode='OBJECT')

    collect_regenerate_data()
 
    # delete old one ------
    old_obj = bpy.data.objects.get(settings.rig_name)
    if old_obj is not None:
        data_name = old_obj.data.name
        bpy.data.objects.remove(old_obj, do_unlink=True)
        bpy.data.armatures.remove(bpy.data.armatures[data_name], do_unlink=True)
    # ----------------------------
    
    # duplicate activeObject
    bpy.ops.object.duplicate()
    rig = bpy.context.active_object
    rig.name = settings.rig_name
    rig.data.name = settings.rig_name
    
    data = rig.data
    eb = data.edit_bones
    init_bone_collections()
 
    bpy.ops.object.mode_set(mode='EDIT')
    new_edit_bone("Root", Vector((0, 0, 0)), Vector((0, 0.5, 0)))
 
    # ------------------------------------------------------------
    basic_setup()
 
    for side in sides:
        if settings.build_fingers:
            setup_fingers(side)
 
        if settings.build_toes:
            setup_toes(side)
 
        if settings.twist_bones > 1:
            setup_twist(side)
 
    setup_muscles()
    setup_self_collision()
    setup_auto_shoulder()

    setup_ui()
    update_bone_collections()
    set_color_palettes()
    set_custom_shapes()
 
    rig.data.ren_rig_props.tag = "Ren Rig"
    rig.data.ren_rig_props.source = source_armature.name
    rig.data.ren_rig_props.has_fingers = settings.build_fingers
    rig.data.ren_rig_props.has_toes = settings.build_toes

    rig.data.ren_rig_props.toggle_arm_L = True
    rig.data.ren_rig_props.toggle_arm_R = True
    rig.data.ren_rig_props.toggle_leg_L = True
    rig.data.ren_rig_props.toggle_leg_R = True
 
    # ------------------------------------------------------------
    resume_regenerate_data()
    redraw()
    print("Done")
    return True

def collect_regenerate_data():
    global regenerate_data
    regenerate_data = []

    linked_armatures = []
    for obj in bpy.data.objects:
        if is_ren_rig(obj):
            if obj.data.ren_rig_props.source == source_armature.name:
                linked_armatures.append(obj)

    for obj in linked_armatures:
        for child in obj.children:
            regenerate_data.append({"child": child, "parent_bone": child.parent_bone, "matrix":child.matrix_world.copy()})

def basic_setup():
    setup_head()
    setup_spine()

    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones
    waist = pb["Waist"]
    waist["knee_lock"] = 0.0
    waist.id_properties_ui("knee_lock").update(min=0.0, max=1.0)

    for side in sides:
        leg_bone_names = setup_leg(side)
        setup_foot(side, leg_bone_names)
        setup_arm(side)
        setup_scapula(side)
        setup_extra_bones(side, leg_bone_names[:2])
 
    setup_knee_locking()
    setup_match_fkik()
    clean_up()
 
def clean_up():
    bpy.ops.object.mode_set(mode='EDIT')
 
    names_to_remove = []
 
    if not settings.build_fingers:
        for side in sides:
            finger_names = [f"palm.0{i}{side}" for i in range(1,5)]
            names_to_remove += finger_names
            names = ["thumb","f_index", "f_middle", "f_ring", "f_pinky"]
 
            for name in names:
                for i in range(1,4):
                    names_to_remove.append(f"{name}.0{i}{side}")
 
    if not settings.build_toes:
        for side in sides:
            toe_names = [f'sole.0{i}{side}' for i in range(1,6)]
            names_to_remove += toe_names
 
            for i in range(1,6):
                count = 2 if i==1 else 3
                for j in range(1,count+1):
                    names_to_remove.append(f'toe.0{i}.0{j}{side}')

    if not settings.build_belly_muscles:
        names_to_remove.append("belly")
 
    for name in names_to_remove:
        bone = eb.get(name)
        if bone is not None:
            eb.remove(bone)
 
def setup_head():
    bpy.ops.object.mode_set(mode='EDIT')
 
    neck1 = eb["spine.004"]
    neck2 = eb["spine.005"]
    head = eb["spine.006"]
 
    neck1.name = "DEF.neck.001"
    neck2.name = "DEF.neck.002"
    head.name = "DEF.head"
 
    head_root = new_edit_bone("MCH.head.root", neck1.head, neck1.head + Vector((0, head.length*0.5, 0)))
    head_root.parent = neck1.parent
    head.use_connect = False
    head.parent = neck2
 
    head_con = new_edit_bone("Head", neck1.head, neck1.head + head.y_axis * head.length*0.5)
    head_con.use_connect = False
    head_con.parent = head_root

    start = neck1.head + neck1.y_axis * neck1.length
    neck_track_1 = new_edit_bone("MCH.neck.track_1", start, start+Vector((0, 0.05, 0)))
    neck_track_1.parent = head_con

    start = neck2.head + neck2.y_axis * neck2.length
    neck_track_2 = new_edit_bone("MCH.neck.track_2", start, start+Vector((0, 0.05, 0)))
    neck_track_2.parent = head_con

    start = neck1.head + Vector((0,-0.5,0))
    head_target = new_edit_bone("Head.Target", start, start+Vector((0, 0.05, 0)))
    head_target.parent = eb["Root"]
 
    # setup head constraints
    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones
    head_root = pb["MCH.head.root"]
    head = pb["DEF.head"]
    neck1 = pb["DEF.neck.001"]
    neck2 = pb["DEF.neck.002"]
    head_con = pb["Head"]
    head_con.rotation_mode = 'XZY'
    
    head_con["follow_target"] = 1.0
    head_con.id_properties_ui("follow_target").update(min=0.0, max=1.0, subtype='FACTOR')

    con = copy_rot(head_root, "Root")
    con.use_x = con.use_z = False
    con.euler_order = 'YXZ'
    con.owner_space = 'LOCAL_WITH_PARENT'
    con.target_space = 'LOCAL_WITH_PARENT'
    driver = simple_driver(con, "influence", 'pose.bones["Head"]["follow_target"]')
    driver.expression = "var*0.85"

    con = damped_track(head_root, "Head.Target")
    con.track_axis = 'TRACK_NEGATIVE_Y'
    simple_driver(con, "influence", 'pose.bones["Head"]["follow_target"]')
    copy_rot(head, "Head")
    
    con = damped_track(neck1, "MCH.neck.track_1")
    con.influence = 0.3

    con = copy_rot(neck2, "Head", 0.5)
    con.euler_order = 'YXZ'
    con.use_x = con.use_z = False
    con.owner_space = 'LOCAL_WITH_PARENT'
    con.target_space = 'LOCAL_WITH_PARENT'

    con = damped_track(neck2, "MCH.neck.track_2")
    con.influence = 0.5
    
def setup_spine():
    # collect spine's position
    spine0 = rig.pose.bones["spine"]
    spine1 = rig.pose.bones["spine.001"]
    spine2 = rig.pose.bones["spine.002"]
    spine3 = rig.pose.bones["spine.003"]
 
    spine_coords = []
    for bone in [spine0, spine1, spine2, spine3]:
        spine_coords.append(Vector(bone.head))
    spine_coords.append(Vector(spine3.tail))
 
    # create bones
    bpy.ops.object.mode_set(mode='EDIT')
    root = eb["Root"]

    pivot = new_edit_bone("Pivot", spine_coords[2], spine_coords[2] + Vector((0,0.5,0)))
    pivot.parent = root
 
    waist = new_edit_bone("Waist", spine_coords[2], spine_coords[2] + Vector((0,0.2,0)))
    waist.parent = pivot
 
    waist_prox = new_edit_bone("MCH.waist.prox", spine_coords[2], spine_coords[2] + Vector((0,0.1,0)))
    waist_prox.parent = waist
 
    spine = eb["spine"]
    spine.parent = waist_prox
 
    spine_1 = eb["spine.001"]
    spine_1.use_inherit_rotation = False
 
    hip = new_edit_bone("Hip", spine_coords[2], spine_coords[2] + Vector((0,0.15,0)))
    hip.parent = waist
 
    hip_prox = new_edit_bone("MCH.hip.prox", spine_coords[2], spine_coords[2] + Vector((0,0.1,0)))
    hip_prox.parent = hip
 
    hip_node_parent = new_edit_bone("MCH.hip.parent", spine_coords[2], spine_coords[2] + Vector((0,0.05,0)))
    hip_node_parent.parent = waist_prox
 
    hip_node = new_edit_bone("MCH.hip", spine_coords[0], spine_coords[0] + Vector((0,0.05,0)))
    hip_node.parent = hip_node_parent
 
    hip_node_mid = new_edit_bone("MCH.hip.mid", spine_coords[1], spine_coords[1] + Vector((0,0.05,0)))
    hip_node_mid.use_deform = False
    hip_node_mid.parent = waist_prox
 
    hip_node_mid_loc = new_edit_bone("MCH.hip.mid_location", spine_coords[1], spine_coords[1] + Vector((0,0.025,0)))
    hip_node_mid_loc.parent = hip_prox
 
    chest = new_edit_bone("Chest", spine_coords[2], spine_coords[2] + Vector((0,0.11,0)))
    chest.parent = waist_prox
 
    chest_parent = new_edit_bone("MCH.chest.parent", spine_coords[2], spine_coords[2] + Vector((0,0.06,0)))
    chest_parent.parent = waist_prox
 
    chest_node = new_edit_bone("MCH.chest", spine_coords[4], spine_coords[4] + Vector((0,0.05,0)))
    chest_node.parent = chest_parent
 
    chest_node_mid = new_edit_bone("MCH.chest.mid", spine_coords[3], spine_coords[3] + Vector((0,0.05,0)))
    chest_node_mid.parent = waist_prox
 
    chest_node_mid_loc = new_edit_bone("MCH.chest.mid_location", spine_coords[3], spine_coords[3] + Vector((0,0.025,0)))
    chest_node_mid_loc.parent = chest
 
    spine_pos_nodes = []
    for i, coord in enumerate(spine_coords):
        node = new_edit_bone("MCH.spine_pos." + str(i), coord, coord + Vector((0,0.0,0.05)) if i>3 else spine_coords[i+1])
        spine_pos_nodes.append(node)
        node.length*=0.5
        node.parent = waist_prox
 
    spine_bone_names = ["spine", "spine.001", "spine.002", "spine.003"]
    spine_rot_target_names = [f"MCH.spine_rot_target.{i}" for i in range(4)]
    spine_rot_target_parent_names = ["MCH.hip","MCH.hip.mid","Chest","Chest"]
    for i, bone_name in enumerate(spine_bone_names):
        spine_bone = eb[bone_name]
        spine_bone.name = "DEF."+bone_name
        rot_target = new_edit_bone(spine_rot_target_names[i], spine_bone.head, spine_bone.tail)
        rot_target.length *= 0.5
        rot_target.parent = eb[spine_rot_target_parent_names[i]]
    spine_bone_names = [f"DEF.{name}" for name in spine_bone_names]
 
    # setup constraints and drivers
    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones
 
    hip_node_parent = pb["MCH.hip.parent"]
    chest_node_parent = pb["MCH.chest.parent"]
    hip_node_mid = pb["MCH.hip.mid"]
    chest_node_mid = pb["MCH.chest.mid"]
    waist = pb["Waist"]
    chest = pb["Chest"]
    hip = pb["Hip"]
    chest.rotation_mode = 'XYZ'
    hip.rotation_mode = 'XYZ'
    hip.lock_location = (True, True, True)
 
    copy_rot(hip_node_parent, "MCH.hip.prox")
    copy_rot(chest_node_parent, "Chest")
    con = copy_loc(hip_node_mid, "MCH.hip.mid_location", 0.3)
    hip["follow_hip"] = 0.3
    simple_driver(con, "influence", 'pose.bones["Hip"]["follow_hip"]') 
    con = copy_loc(chest_node_mid, "MCH.chest.mid_location", 0.6)
    chest["follow_chest"] = 0.6
    simple_driver(con, "influence", 'pose.bones["Chest"]["follow_chest"]') 
 
    spine_curve_nodes = ["MCH.hip","MCH.hip.mid","MCH.hip.prox","MCH.chest.mid","MCH.chest"]
    spine_pos_node_names = [f"MCH.spine_pos.{i}" for i in range(5)]
    
    spine_pos_nodes = [pb[node_name] for node_name in spine_pos_node_names]
    spine_bones = [pb[node_name] for node_name in spine_bone_names]
 
    for i,node in enumerate(spine_pos_nodes):
        copy_loc(node, spine_curve_nodes[0])
 
    length = 0.0
    for i,node in enumerate(spine_pos_nodes[1:]):
        length += spine_bones[i].length
        node["reset_length"] = length
 
        for j,bone_name in enumerate(spine_curve_nodes[1:]):
            con = copy_loc(node, bone_name)
        
            fcurve = con.driver_add("influence")
            driver = fcurve.driver
            driver.type = "SCRIPTED"
        
            prop_var = driver.variables.new()
            prop_var.name = "reset_length"
            prop_var.type = "SINGLE_PROP"
        
            prop_target = prop_var.targets[0]
            prop_target.id = rig
            prop_target.data_path = f'pose.bones["{node.name}"]["reset_length"]'
        
            for k in range(4):
                add_distance_driver(driver, spine_curve_nodes[k], spine_curve_nodes[k+1], f"dist_{k+1}")
        
            driver.expression = f"point_on_curve(reset_length, dist_1, dist_2, dist_3, dist_4, {j})"
 
    for i,bone in enumerate(spine_bones):
        bone.rotation_mode = 'XYZ'
        tar1 = spine_pos_node_names[i]
        tar2 = spine_pos_node_names[i+1]
 
        copy_loc(bone, tar1)
        copy_rot(bone, spine_rot_target_names[i], 1.0 if i!=2 else 0.5)
 
        con = bone.constraints.new(type='STRETCH_TO')
        con.target = rig
        con.subtarget = tar2
        con.influence = 1.0
 
        con = bone.constraints.new(type="LIMIT_SCALE")
        con.use_min_x = True
        con.min_x = 1.0
        con.use_max_x = True
        con.max_x = 1.0
        con.use_min_y = True
        con.min_y = 1.0
        con.use_max_y = True
        con.max_y = 1.0
        con.use_min_z = True
        con.min_z = 1.0
        con.use_max_z = True
        con.max_z = 1.0
    
    head_target = pb["Head.Target"]
    damped_track(head_target, "DEF.spine.003", 1.0)
 
def setup_leg(side):
    leg_bone_names = ["thigh","shin","foot","toe","heel.02"]
 
    bpy.ops.object.mode_set(mode='EDIT')
 
    leg_parent = eb["DEF.spine"]
 
    leg_bone_names =  [f"{name}{side}" for name in leg_bone_names]
    org_bones = [eb[name] for name in leg_bone_names]
 
    org_bones[0].name = "DEF.Thigh" + side
    org_bones[1].name = "DEF.Shin" + side
 
    if settings.build_extra_kneel or settings.build_extra_groin:
        org_bones[0].name = "MCH.thigh" + side
        if settings.build_extra_kneel:
            org_bones[1].name = "MCH.shin" + side
 
    leg_bone_names[0] = org_bones[0].name
    leg_bone_names[1] = org_bones[1].name
 
    leg_root = new_edit_bone("MCH.Leg.parent" + side, org_bones[0].head, org_bones[0].tail)
    leg_root.length*=0.1
    leg_root.parent = leg_parent
 
    pole = org_bones[0].tail + (org_bones[0].tail -(org_bones[0].head + org_bones[1].tail)*0.5)
    org_bones[0].roll = compute_roll(org_bones[0], pole)
    org_bones[1].roll = compute_roll(org_bones[1], pole)
 
    # setup leg --------
    leg_names = ["thigh", "shin"]
    fk_bones = []
    ik_bones = []
    for i,name in enumerate(leg_names):
        org_bone = org_bones[i]
        fk_bones.append(new_edit_bone(f"FK.{name}{side}", org_bone.head, org_bone.tail, org_bone.roll))
        ik_bones.append(new_edit_bone(f"MCH.IK.{name}{side}", org_bone.head, org_bone.tail, org_bone.roll))
 
    fk_bones[0].parent = leg_root
    fk_bones[1].parent = fk_bones[0]

    fk_foot = new_edit_bone("FK.foot" + side, org_bones[2].head, org_bones[2].tail)
    fk_foot.parent = eb[leg_bone_names[2]].parent
 
    ik_bones[0].parent = leg_root
    ik_bones[1].parent = ik_bones[0]

    org_bones[0].parent = leg_root
    org_bones[1].parent = org_bones[0]
 
    # regular IK
    ik_leg = new_edit_bone("IK.Leg" + side, org_bones[1].tail, org_bones[1].tail + Vector((0, org_bones[2].length, 0)))
    ik_leg.parent = eb["Pivot"]

    ik_leg_vec = new_edit_bone("MCH.ik.leg.vec" + side, org_bones[0].head, org_bones[1].tail)
    ik_leg_vec.length = 0.1
    ik_leg_vec.parent = eb["Hip"]

    ik_soft = new_edit_bone("MCH.ik.leg.soft" + side, org_bones[0].head, org_bones[1].tail)
    ik_soft.length = 0.05
    ik_soft.parent = ik_leg_vec

    side_dir = Vector((0.1, 0, 0)) if side == ".L" else Vector((-0.1, 0, 0))
    side_vec = new_edit_bone("MCH.ik.leg.vec_side" + side, org_bones[0].head, org_bones[0].head + side_dir)
    side_vec.length = 0.05
    side_vec.parent = eb["Hip"]

    up_vec = new_edit_bone("MCH.ik.leg.vec_up" + side, org_bones[0].head, org_bones[0].head + Vector((0, -1.0, 1.0)))
    up_vec.length = 0.05
    up_vec.parent = eb["Hip"]

    ik_pole_parent = new_edit_bone("MCH.ik.leg.pole.parent" + side, ik_leg_vec.head, ik_leg_vec.tail)
    ik_pole_parent.length = 0.05
    ik_pole_parent.parent = None

    pole_pos = ik_bones[0].tail + ik_bones[0].z_axis * ik_bones[0].length * 1.2   
    ik_pole = new_edit_bone("IK.Leg.Pole" + side, pole_pos, pole_pos + Vector((0, 0.1, 0)))
    ik_pole.parent = ik_pole_parent

    ik_pole_wire = new_edit_bone("IK.Leg.Pole.Wire" + side, org_bones[1].head, ik_pole.head)
    ik_pole_wire.parent = leg_root
 
    ik_leg_match = new_edit_bone("MCH.ik_leg_match" + side, ik_leg.head, ik_leg.tail)
    ik_leg_match.parent = eb["foot" + side]
 
    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones
    leg_root = pb["MCH.Leg.parent" + side]
    # leg_root["ikfk"] = [0.0, 1.0]
    leg_root.lock_location = (True, True, True)
    leg_root.lock_rotation = (True, True, True)
    leg_root.lock_rotation_w = True
    leg_root.lock_scale = (True, True, True)

    fk_foot = pb["FK.foot" + side]
    fk_foot.lock_location = (True, True, True)
    fk_foot["ikfk"] = [0.0, 1.0]
    fk_foot.id_properties_ui("ikfk").update(min=0.0, max=1.0)
 
    org_bones = [pb[name] for name in leg_bone_names]
    fk_bones = [pb[f"FK.{name}{side}"] for name in leg_names]
    ik_bones = [pb[f"MCH.IK.{name}{side}"] for name in leg_names]
 
    fk_bones[1].rotation_mode = 'XYZ'
    fk_bones[1].lock_rotation = (False, True, True)
    for bn in fk_bones:
        bn.lock_location = (True, True, True)

    ik_leg_vec = pb["MCH.ik.leg.vec" + side]
    damped_track(ik_leg_vec, "IK.Leg" + side)
    
    ik_leg = pb["IK.Leg" + side]
    ik_soft = pb["MCH.ik.leg.soft" + side]

    setup_soft_ik(ik_soft, ik_leg, org_bones[0].length + org_bones[1].length, 0.01)
    
    ik_pole = pb["IK.Leg.Pole" + side]
    ik_pole_wire = pb["IK.Leg.Pole.Wire" + side]
    copy_loc(ik_pole_wire, 'MCH.IK.shin' + side)
    simple_muscle(ik_pole_wire, "IK.Leg.Pole" + side)
    ik_pole_wire.bone.display_type = 'WIRE'
    ik_pole_wire.bone.hide_select = True
    
    ik_shin = pb["MCH.IK.shin" + side]
    con = ik_shin.constraints.new(type='IK')
    con.target = rig
    con.subtarget = ik_soft.name
    con.pole_target = rig
    con.pole_subtarget = ik_pole.name
    con.chain_count = 2 
    con.pole_angle = 90 * deg2rad
 
    copy_rot(org_bones[0], ik_bones[0].name)
    con = copy_rot(org_bones[0], fk_bones[0].name, 0)
    simple_driver(con, "influence", f'pose.bones["FK.foot{side}"]["ikfk"][0]')
 
    copy_rot(org_bones[1], ik_bones[1].name)
    con = copy_rot(org_bones[1], fk_bones[1].name, 0)
    simple_driver(con, "influence", f'pose.bones["FK.foot{side}"]["ikfk"][0]')

    ik_pole = pb["IK.Leg.Pole" + side]
    ik_pole["auto_pole"] = 1.0
    ik_pole.id_properties_ui("auto_pole").update(min=0.0, max=1.0, default=1.0, subtype='FACTOR')

    ik_pole_parent = pb["MCH.ik.leg.pole.parent" + side]
    ik_pole_parent.rotation_mode = 'XYZ'

    sub_targets = ["Pivot", "MCH.ik.leg.vec"+ side]
    con = ik_pole_parent.constraints.new(type='ARMATURE')
    for i in range(2):
        tar  = con.targets.new()
        tar.target = rig
        tar.subtarget = sub_targets[i]
        driver = simple_driver(tar, 'weight', f'pose.bones["IK.Leg.Pole{side}"]["auto_pole"]')
        add_driver(driver, f'pose.bones["Waist"]["knee_lock"]', "lock")

        if i==0:
            driver.expression = "lock*(1.0-var)"
        else:
            driver.expression = "var*(1.0-lock)"

    driver = simple_driver(ik_pole_parent, "rotation_euler", f'pose.bones["IK.Leg.Pole{side}"]["auto_pole"]', 1, "auto")
    add_driver(driver, 'pose.bones["Waist"]["knee_lock"]', "lock")
    driver_with_matrix(driver, [ik_leg_vec.name, "MCH.ik.leg.vec_side" + side, "MCH.ik.leg.vec_up" + side])
    add_distance_driver(driver, ik_leg_vec.name, "IK.Leg" + side, "dist")
    add_driver(driver, 'pose.bones["Hip"].rotation_euler[0]', "bend")
    add_driver(driver, 'pose.bones["Hip"].rotation_euler[1]', "y")
    add_driver(driver, 'pose.bones["Hip"].rotation_euler[2]', "z")

    reset_length = org_bones[0].length + org_bones[1].length
    dist = f"min(dist, {reset_length})/{reset_length}"
    
    exp = f"dot(mat1, mat2) * pow(max(0.0,{dist}-0.5)/0.5,5)"
    exp2 = f"(bend - (1.0-{dist})) * dot(mat1, mat3)"
    exp3 = "max(0.0,2*y+z)"

    var = -half_pi
    if side == ".R":
        var = half_pi
        exp2 = "-" + exp2
        exp3 = "min(0.0, 2*y+z)"

    driver.expression = f"auto*(1.0-lock)*({var} * {exp} + {exp2} + {exp3})"

    return leg_bone_names

def setup_foot(side, leg_bone_names):
    bpy.ops.object.mode_set(mode='EDIT')
 
    foot = eb[leg_bone_names[2]]
    ik_leg = eb["IK.Leg" + side]
    ik_soft = eb["MCH.ik.leg.soft" + side]
 
    toe = eb[leg_bone_names[3]]
    heel = eb[leg_bone_names[4]]
    heel.use_deform = False
 
    foot.name = "DEF." + foot.name
    toe.name = "DEF.Toe" + side
    heel.name = "MCH." + heel.name

    toe.tail = toe.head - ik_leg.y_axis * toe.length
  
    fk_foot = eb["FK.foot" + side]

    toe_con_parent = new_edit_bone("MCH.toe.parent" + side, toe.head, toe.head + ik_leg.y_axis * toe.length)
    toe_con_parent.parent = eb["DEF.foot" + side]

    toe_con = new_edit_bone("Toe" + side, toe.head, toe.tail, toe.roll)
    toe_con.parent = toe_con_parent

    toe.use_connect = False
    toe.parent = toe_con
 
    ik_grounding = new_edit_bone("MCH.ik.grounding" + side, foot.head, foot.head + ik_leg.y_axis * foot.length*0.5)
    ik_grounding.parent = eb["IK.Leg" + side]

    ik_heel = new_edit_bone("MCH.ik.heel" + side, heel.center, heel.center + ik_leg.y_axis * heel.length)
    ik_heel.parent = ik_grounding

    ik_roll_A = new_edit_bone("MCH.ik.roll.A" + side, heel.head, heel.head + ik_leg.y_axis * heel.length*0.5)
    ik_roll_A.parent = ik_heel

    ik_roll_B = new_edit_bone("MCH.ik.roll.B" + side, heel.tail, heel.tail + ik_leg.y_axis * heel.length*0.5)
    ik_roll_B.parent = ik_roll_A

    ik_toe_rev = new_edit_bone("MCH.ik.toe.rev" + side, toe.tail, toe.head)
    ik_toe_rev.parent = ik_roll_B

    ik_foot_rev = new_edit_bone("MCH.ik.foot.rev" + side, foot.tail, foot.head)
    ik_foot_rev.parent = ik_toe_rev
 
    ik_soft_target = new_edit_bone("MCH.ik.leg.soft.target" + side, foot.head, foot.head + Vector((0, 0.03, 0)))
    ik_soft_target.parent = ik_foot_rev

    ik_foot = new_edit_bone("MCH.ik.foot" + side, foot.head, foot.tail)
    ik_foot.parent = ik_foot_rev

    ik_toe_parent = new_edit_bone("MCH.ik.toe.parent" + side, toe.head, toe.tail, toe.roll)
    ik_toe_parent.parent = ik_foot

    ik_toe_rotz = new_edit_bone("MCH.ik.toe.rotz" + side, toe.head, toe.head + ik_leg.y_axis * 0.1)
    ik_toe_rotz.parent = ik_toe_parent
 
    # setup constraint for foot IK --------  
    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones
 
    ik_leg = pb["IK.Leg" + side]
    ik_leg["grounding"] = 1.0
    ik_leg["pivot_offset"] = 0.0
    ik_leg.id_properties_ui("grounding").update(min=0.0, max=1.0, default=1.0)
    ik_leg.id_properties_ui("pivot_offset").update(min=0.0, max=1.0, default=0.0)

    ik_soft = pb["MCH.ik.leg.soft" + side]

    ik_soft_vec = pb["MCH.ik.leg.vec" + side]
    con = ik_soft_vec.constraints['Damped Track']
    con.subtarget = "MCH.ik.leg.soft.target" + side

    fcurves = pb.id_data.animation_data.drivers
    for fcurve in fcurves:
        if fcurve.data_path == f'pose.bones["{ik_soft.name}"].location' and fcurve.array_index == 1:
            driver = fcurve.driver
            driver.variables[0].targets[1].bone_target = "MCH.ik.leg.soft.target" + side
            break

    ik_foot = pb["MCH.ik.foot" + side]
    copy_loc(ik_foot, "MCH.ik.leg.soft" + side)
    damped_track(ik_foot, "MCH.ik.foot.rev" + side)

    ik_toe_parent = pb["MCH.ik.toe.parent" + side]
    con = damped_track(ik_toe_parent, "MCH.ik.toe.rev" + side)

    ik_grounding = pb["MCH.ik.grounding" + side]
    con = copy_rot(ik_grounding, "Pivot")
    simple_driver(con, "influence", f'pose.bones["IK.Leg{side}"]["grounding"]')

    ik_toe_rev = pb["MCH.ik.toe.rev" + side]
    con = copy_rot(ik_toe_rev, "IK.Leg" + side)
    con.target_space = 'LOCAL'
    con.owner_space = 'LOCAL'
    driver = simple_driver(con, "influence", f'pose.bones["IK.Leg{side}"]["grounding"]')
    add_driver(driver, f'pose.bones["IK.Leg{side}"]["pivot_offset"]', "var1")
    driver.expression = 'var * var1'

    con = ik_toe_rev.constraints.new(type='LIMIT_ROTATION')
    con.use_limit_x = True
    con.use_limit_y = True
    con.max_x = math.pi
    con.owner_space = 'LOCAL'
    simple_driver(con, "influence", f'pose.bones["IK.Leg{side}"]["grounding"]')

    ik_foot_rev = pb["MCH.ik.foot.rev" + side]
    con = copy_rot(ik_foot_rev, "IK.Leg" + side)
    con.target_space = 'LOCAL'
    con.owner_space = 'LOCAL'
    driver = simple_driver(con, "influence", f'pose.bones["IK.Leg{side}"]["grounding"]')
    add_driver(driver, f'pose.bones["IK.Leg{side}"]["pivot_offset"]', "var1")
    driver.expression = 'var * (1.0-var1)'

    con = ik_foot_rev.constraints.new(type='LIMIT_ROTATION')
    con.use_limit_x = True
    con.use_limit_y = True
    con.max_x = half_pi
    con.owner_space = 'LOCAL'
    simple_driver(con, "influence", f'pose.bones["IK.Leg{side}"]["grounding"]')

    ik_heel = pb["MCH.ik.heel" + side]
    con = copy_rot(ik_heel, "IK.Leg" + side)
    con.target_space = 'LOCAL'
    con.owner_space = 'LOCAL'
    simple_driver(con, "influence", f'pose.bones["IK.Leg{side}"]["grounding"]')

    con = ik_heel.constraints.new(type='LIMIT_ROTATION')
    con.use_limit_x = True
    con.use_limit_y = True
    con.use_limit_z = True
    con.min_x = -half_pi
    con.owner_space = 'LOCAL'
    simple_driver(con, "influence", f'pose.bones["IK.Leg{side}"]["grounding"]')

    ik_roll_A = pb["MCH.ik.roll.A" + side]
    con = copy_rot(ik_roll_A, "IK.Leg" + side)
    simple_driver(con, "influence", f'pose.bones["IK.Leg{side}"]["grounding"]')

    ik_toe_rotz = pb["MCH.ik.toe.rotz" + side]
    con = copy_rot(ik_toe_rotz, "IK.Leg" + side)
    con.target_space = 'LOCAL'
    con.owner_space = 'LOCAL'
    driver = simple_driver(con, "influence", f'pose.bones["IK.Leg{side}"]["grounding"]')
    add_driver(driver, f'pose.bones["IK.Leg{side}"]["pivot_offset"]', "var1")
    driver.expression = 'var * (1.0-var1)'

    con = ik_toe_rotz.constraints.new(type='LIMIT_ROTATION')
    con.use_limit_x = True
    con.use_limit_y = True
    con.owner_space = 'LOCAL'
    simple_driver(con, "influence", f'pose.bones["IK.Leg{side}"]["grounding"]')

    con = ik_roll_A.constraints.new(type='LIMIT_ROTATION')
    con.use_limit_x = True
    con.use_limit_y = True
    con.use_limit_z = True
    if side == ".L":
        con.min_y = -half_pi
    else:
        con.max_y = half_pi
    con.owner_space = 'LOCAL'
    simple_driver(con, "influence", f'pose.bones["IK.Leg{side}"]["grounding"]')

    ik_roll_B = pb["MCH.ik.roll.B" + side]
    con = copy_rot(ik_roll_B, "IK.Leg" + side)
    simple_driver(con, "influence", f'pose.bones["IK.Leg{side}"]["grounding"]')

    con = ik_roll_B.constraints.new(type='LIMIT_ROTATION')
    con.use_limit_x = True
    con.use_limit_y = True
    con.use_limit_z = True
    if side == ".L":
        con.max_y = half_pi
    else:
        con.min_y = -half_pi
    con.owner_space = 'LOCAL'
    simple_driver(con, "influence", f'pose.bones["IK.Leg{side}"]["grounding"]')
 
    foot = pb["DEF.foot" + side]
    copy_rot(foot, "MCH.ik.foot" + side) 
    con = copy_rot(foot, "FK.foot" + side)
    driver = simple_driver(con, "influence", f'pose.bones["FK.foot{side}"]["ikfk"][0]')
    add_driver(driver, f'pose.bones["FK.foot{side}"]["ikfk"][1]', "var1")
    add_driver(driver, f'pose.bones["IK.Leg{side}"]["grounding"]', "var2")
    driver.expression = 'max(var, var1*(1.0-var2))'

    toe_con_parent = pb["MCH.toe.parent" + side]
    copy_loc(toe_con_parent, "DEF.foot" + side, 1.0, 1.0)
    con = copy_rot(toe_con_parent,"MCH.ik.toe.rotz" + side)
    driver = simple_driver(con, "influence", f'pose.bones["FK.foot{side}"]["ikfk"][0]')
    add_driver(driver, f'pose.bones["FK.foot{side}"]["ikfk"][1]', "var1")
    add_driver(driver, f'pose.bones["IK.Leg{side}"]["grounding"]', "var2")
    driver.expression = 'max((1.0-var1), var2)*(1.0 - var)'

def setup_knee_locking():
    bpy.ops.object.mode_set(mode='EDIT')
 
    waist = eb["Waist"]
    hip = eb["Hip"]
    spine = eb["DEF.spine"]
    waist_bn = eb["DEF.spine.001"]
 
    kl_thighs = []
    thigh_head_pos = []
    for side in sides:
        ik_thigh = eb["MCH.IK.thigh" + side]
        ik_shin = eb["MCH.IK.shin" + side]
        ik_pole = eb["IK.Leg.Pole" + side]
 
        leg_parent = eb["MCH.Leg.parent" + side]
        leg_parent.parent = eb["MCH.hip.prox"]
 
        thigh_head_pos.append(ik_thigh.head)
 
        kl_thigh = new_edit_bone("MCH.KL.thigh" + side, ik_thigh.tail, ik_thigh.head)
        kl_thigh.parent = ik_pole
        kl_thighs.append(kl_thigh)
 
        kl_ik_tar = new_edit_bone("MCH.KL.ik_target" + side, ik_thigh.head, ik_thigh.head + Vector((0,0.05,0)))
        kl_ik_tar.parent = hip
 
    vec = thigh_head_pos[0] - thigh_head_pos[1]
    length = Vector(vec).length
 
    kl_thigh_link = new_edit_bone("MCH.KL.thigh_link", kl_thighs[0].tail, kl_thighs[1].tail)
    kl_thigh_link.parent = hip
 
    kl_hip = new_edit_bone("MCH.KL.hip", spine.head, spine.tail)
    kl_hip.parent = kl_thigh_link
 
    kl_waist = new_edit_bone("MCH.KL.waist", waist_bn.head, waist_bn.tail)
    kl_waist.parent = waist
 
    kl_waist_tar_parent = new_edit_bone("MCH.KL.waist_target.parent", waist_bn.head, kl_hip.head)
    kl_waist_tar_parent.parent = kl_hip
 
    kl_waist_tar = new_edit_bone("MCH.KL.waist_target", hip.head, hip.tail, hip.roll)
    kl_waist_tar.parent = kl_waist_tar_parent
 
    kl_mid_node = new_edit_bone("MCH.KL.mid", spine.head, spine.head + Vector((0,0.05,0)))
    kl_mid_node.parent = eb["Pivot"]
 
    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones
 
    kl_waist_tar_parent = pb["MCH.KL.waist_target.parent"]
    copy_loc(kl_waist_tar_parent, "MCH.KL.waist", 1.0, 1.0)
    damped_track(kl_waist_tar_parent, "MCH.KL.hip")


    for side in sides:
        ik_pole = pb["IK.Leg.Pole" + side]
        kl_thigh = pb["MCH.KL.thigh" + side]
        copy_loc(kl_thigh, "IK.Leg.Pole" + side)
        damped_track(kl_thigh, "MCH.KL.ik_target" + side)
 
        leg_parent = pb["MCH.Leg.parent" + side]
        con = copy_loc(leg_parent, "MCH.KL.thigh_link", 0.0, 1.0 if side==".R" else 0.0)
        driver = simple_driver(con, "influence", f'pose.bones["Waist"]["knee_lock"]')
 
    kl_thigh_link = pb["MCH.KL.thigh_link"]
    con = copy_loc(kl_thigh_link, "MCH.KL.thigh.L", 1.0, 1.0)
    con = damped_track(kl_thigh_link, "MCH.KL.thigh.R", 1.0)
 
    kl_waist = pb["MCH.KL.waist"]
    copy_loc(kl_waist, "MCH.KL.hip", 1.0, 1.0)
    con = copy_rot(kl_waist, "MCH.KL.hip")
    simple_driver(con, "influence", 'pose.bones["Waist"]["follow_waist"]')
 
    hip_prox = pb["MCH.hip.prox"]
    waist_prox = pb["MCH.waist.prox"]
    con_1 = copy_loc(hip_prox, "MCH.waist.prox")
    con_2 = copy_rot(hip_prox, "MCH.KL.waist_target")
    con_3 = copy_loc(waist_prox, "MCH.KL.waist_target")
 
    for con in [con_1, con_2, con_3]:
        driver = simple_driver(con, "influence", 'pose.bones["Waist"]["knee_lock"]')
        driver.expression = 'var'
 
    kl_waist_tar = pb["MCH.KL.waist_target"]
    copy_loc(kl_waist_tar, "MCH.KL.waist", 1.0, 1.0)
 
    con = kl_thigh_link.constraints.new(type='LIMIT_DISTANCE')
    con.target = rig
    con.subtarget = "MCH.KL.thigh.R"
    con.head_tail = 1.0
    con.distance = length
    con.limit_mode = 'LIMITDIST_ONSURFACE'
    con.influence = 0.5
 
def setup_extra_bones(side, leg_bone_names):
    if settings.build_extra_elbow:
        setup_extra_elbow(side)
    
    if settings.build_extra_hip:
        setup_extra_hip(side, leg_bone_names)
 
    if settings.build_extra_kneel:
        setup_extra_kneel(side, leg_bone_names)
 
    if settings.build_extra_groin:
        setup_extra_groin(side, leg_bone_names)
 
def setup_extra_elbow(side):
    bpy.ops.object.mode_set(mode='EDIT')
    eb = data.edit_bones
 
    upper_arm = eb['DEF.upper_arm' + side]
    forearm = eb['DEF.forearm' + side]
 
    elbow_dir = (upper_arm.head - forearm.tail) * 0.5
    elbow_dir = elbow_dir.normalized()
    elbow_parent = new_edit_bone("MCH.elbow_parent" + side, upper_arm.tail, upper_arm.tail - elbow_dir * 0.01, upper_arm.roll)
    elbow_parent.parent = upper_arm
 
    elbow_dir = elbow_parent.matrix.to_3x3() @ Vector((0, 0, 1))
    elbow = new_edit_bone("DEF.elbow" + side, upper_arm.tail, upper_arm.tail + elbow_dir * upper_arm.length*0.15)
    elbow.use_deform = True
    elbow.parent = elbow_parent
 
    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones
 
    elbow_parent = pb["MCH.elbow_parent" + side]
    constraint = copy_rot(elbow_parent, "DEF.forearm" + side, 0.5)
    constraint.target_space = 'LOCAL'
    constraint.owner_space = 'LOCAL'
    constraint.use_y = False
    constraint.use_z = False
 
    elbow = pb["DEF.elbow" + side]
    elbow['fix_volume'] = [0.2, 0.05]
 
    fcurve = elbow.driver_add("location", 1)
    driver = fcurve.driver
    driver.use_self = True
    driver.type = "SCRIPTED"
    driver_with_matrix(driver, ["DEF.upper_arm" + side, "DEF.forearm" + side])
    exp = f"(-dot(mat1, mat2, False)*0.5 + 0.5)"
    exp = f"max(0,{exp} - self['fix_volume'][0])/(1.0-self['fix_volume'][0])"
    driver.expression = f"self['fix_volume'][1] * {exp}"

def setup_extra_hip(side, leg_bone_names):
    bpy.ops.object.mode_set(mode='EDIT')
    leg_parent = eb["MCH.Leg.parent" + side]
    org_bones = [eb[name] for name in leg_bone_names]

    extra_hip_parent = new_edit_bone("MCH.extra_hip_parent" + side, org_bones[0].head, org_bones[0].tail, org_bones[0].roll)
    extra_hip_parent.length = 0.04
    extra_hip_parent.parent = leg_parent

    extra_hip = new_edit_bone("DEF.hip" + side, leg_parent.head, leg_parent.head + Vector((0.0, 0.08, 0.0)))
    extra_hip.use_deform = True
    extra_hip.parent = extra_hip_parent

    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones
    con = damped_track(pb["MCH.extra_hip_parent" + side], leg_bone_names[1])
    con.influence = 0.5

def setup_extra_kneel(side, leg_bone_names):
    bpy.ops.object.mode_set(mode='EDIT')
    eb = data.edit_bones
    org_bones = [eb[name] for name in leg_bone_names]
 
    kneel_dir = org_bones[1].tail - org_bones[0].head
    kneel_dir = kneel_dir.normalized()
 
    kneel_rot = new_edit_bone("MCH.kneel.rot" + side, org_bones[0].head, org_bones[0].head + kneel_dir * 0.05, org_bones[0].roll)
    kneel_rot.parent = org_bones[0]
 
    kneel_vec = new_edit_bone("MCH.kneel.vec" + side, org_bones[0].tail, org_bones[0].tail + kneel_dir * 0.05, kneel_rot.roll)
    kneel_vec.parent = org_bones[0]
 
    kneel_pos_tar_head = kneel_vec.matrix @ Vector((0, 0, -settings.kneel_radius))
    kneel_pos_tar = new_edit_bone("MCH.kneel.pos_target" + side, kneel_pos_tar_head, kneel_pos_tar_head + Vector((0, 0.02, 0)))
    kneel_pos_tar.parent = kneel_vec
 
    d = org_bones[0].y_axis.dot(org_bones[1].y_axis)
    t = -d*0.5 + 0.5
 
    pos = Vector(org_bones[0].tail).lerp(kneel_pos_tar.head, t)
    kneel_parent = new_edit_bone("MCH.kneel.parent" + side, pos, pos + Vector((0, 0, 0.01)))
    kneel_parent.parent = kneel_vec
 
    kneel = new_edit_bone("DEF.Kneel" + side, pos - kneel_dir * settings.kneel_radius, pos + kneel_dir * settings.kneel_radius, org_bones[0].roll)
    kneel.use_deform = True
    kneel.parent = kneel_parent
 
    def_thigh = new_edit_bone("DEF.Thigh" + side, org_bones[0].head, kneel.head, org_bones[0].roll)
    def_thigh.parent = org_bones[0]
    def_thigh.use_deform = True
 
    def_shin = new_edit_bone(f'DEF.Shin{side}', kneel.tail, org_bones[1].tail, org_bones[1].roll)
    def_shin.parent = org_bones[1]
    def_shin.use_deform = True
    
    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones
 
    kneel_rot = pb["MCH.kneel.rot" + side]
    kneel_vec = pb["MCH.kneel.vec" + side]
    kneel_parent = pb["MCH.kneel.parent" + side]
    def_thigh = pb["DEF.Thigh" + side]
    def_shin = pb["DEF.Shin" + side]
 
    damped_track(kneel_rot, "DEF.foot" + side)
 
    copy_rot(kneel_vec, kneel_rot.name)
    copy_loc(kneel_parent, leg_bone_names[0], 1, 1)
    constraint = copy_loc(kneel_parent, "MCH.kneel.pos_target" + side)
 
    fcurve = constraint.driver_add("influence")
    driver = fcurve.driver
    driver.type = "SCRIPTED"
    driver_with_matrix(driver, leg_bone_names)
 
    exp = '-dot(mat1, mat2, False)*0.5 + 0.5'
    driver.expression = exp
 
    damped_track(def_thigh, "DEF.Kneel" + side)
    copy_loc(def_shin, "DEF.Kneel" + side, 1.0, 1.0)
    damped_track(def_shin, leg_bone_names[1], 1.0)
    
def setup_extra_groin(side, leg_bone_names):
    bpy.ops.object.mode_set(mode='EDIT')
    eb = data.edit_bones
    leg_root = eb["MCH.Leg.parent" + side]
    org_bones = [eb[name] for name in leg_bone_names]
 
    thigh = org_bones[0]
    if settings.build_extra_kneel:
        thigh = eb['DEF.Thigh'+side]
 
    groin_rot = new_edit_bone('MCH.groin.rot'+side, thigh.head, thigh.tail, thigh.roll)
    groin_rot.length = settings.groin_radius
    groin_rot.parent = leg_root
 
    def_groin = new_edit_bone('DEF.Groin'+side, thigh.head, thigh.tail, thigh.roll)
    def_groin.length = settings.groin_radius
    def_groin.parent = leg_root
    def_groin.use_deform = True
 
    if not settings.build_extra_kneel:
        def_thigh = new_edit_bone('DEF.Thigh'+side, def_groin.tail, org_bones[0].tail, org_bones[0].roll)
        def_thigh.parent = org_bones[0]
        def_thigh.use_deform = True
    else:
        thigh.head = def_groin.tail
 
    bpy.ops.object.mode_set(mode='POSE')
    pb = pb = rig.pose.bones
    groin_rot = pb['MCH.groin.rot'+side]
    def_groin = pb['DEF.Groin'+side]
 
    copy_rot(groin_rot, leg_bone_names[0], 0.5)
    damped_track(def_groin, "MCH.groin.rot" + side, 1.0)
 
    def_thigh = pb['DEF.Thigh'+side]
    copy_loc(def_thigh, 'DEF.Groin'+side, 1.0, 1.0)
 
    if not settings.build_extra_kneel:
        damped_track(def_thigh, leg_bone_names[1])
    else:
        def_thigh.constraints.move(1, 0)
 
def setup_toes(side):
    sole_bone_names = [f'sole.0{i}{side}' for i in range(1, 6)]
    toe_bone_names = []
 
    for i in range(1, 6):
        count = 2 if i==1 else 3
        names = [f'toe.0{i}.0{j}{side}' for j in range(1, count+1)]
        toe_bone_names.append(names)
 
    bpy.ops.object.mode_set(mode='EDIT')
    
    toe = eb[f'DEF.Toe{side}']
    foot = eb["DEF.foot" + side]
    toe.use_deform = False
 
    for i in range(5):
        sole = eb[sole_bone_names[i]]
        sole_parent = new_edit_bone(f'MCH.sole.parent.0{i+1}{side}', sole.head, sole.tail, sole.roll)
        sole_parent.length *= 0.2
        sole_parent.parent = foot
        sole.parent = sole_parent
 
        first_bone_name = toe_bone_names[i][0]
        first_bone = eb[first_bone_name]
 
        toe_con_rot = new_edit_bone(f'MCH.toe_con.rot.0{i+1}{side}', first_bone.head, first_bone.tail, first_bone.roll)
        toe_con_rot.length *= 0.3
        toe_con_rot.parent = sole_parent
 
        toe_con_rot_tar = new_edit_bone(f'MCH.toe_con.rot_tar.0{i+1}{side}', first_bone.head, first_bone.tail, first_bone.roll)
        toe_con_rot_tar.length *= 0.2
        toe_con_rot_tar.parent = eb["DEF.Toe" + side]
 
        toe_con_parent = new_edit_bone(f'MCH.toe_con.parent.0{i+1}{side}', first_bone.head, first_bone.tail, first_bone.roll)
        toe_con_parent.length *= 0.2
        toe_con_parent.parent = toe_con_rot
 
        toe_con = new_edit_bone(f'Toe.0{i+1}{side}', first_bone.head, first_bone.tail, first_bone.roll)
        toe_con.length *= 1.5
        toe_con.parent = toe_con_parent
 
    last_sole_bone_name = sole_bone_names[-1]
    last_sole_bone = eb[last_sole_bone_name]
    sole_con = new_edit_bone(f'Sole{side}', last_sole_bone.head, last_sole_bone.tail, last_sole_bone.roll)
    sole_con.length *= 1.5
    sole_con.parent = foot
 
    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones
    toe = pb[f'Toe{side}']
 
    for i in range(5):
        sole_parent = pb[f'MCH.sole.parent.0{i+1}{side}']
        if i>0:
            con = copy_rot(sole_parent, f'Sole{side}')
            con.influence = i*0.25
            con.owner_space = 'LOCAL'
            con.target_space = 'LOCAL'
 
        toe_con = pb[f'Toe.0{i+1}{side}']
        first_bone = pb[toe_bone_names[i][0]]
        copy_rot(first_bone, toe_con.name)
 
        toe_con_rot = pb[f'MCH.toe_con.rot.0{i+1}{side}']
        con = copy_rot(toe_con_rot, f'MCH.toe_con.rot_tar.0{i+1}{side}')
        con.target_space = 'LOCAL_WITH_PARENT'
        con.owner_space = 'LOCAL_WITH_PARENT'
 
        toe_con_parent = pb[f'MCH.toe_con.parent.0{i+1}{side}']
        toe_con_parent.rotation_mode = 'XYZ'
        driver = simple_driver(toe_con_parent, 'rotation_euler', f'pose.bones["Toe{side}"].rotation_euler[0]', 0)
        driver.expression = '-var'
 
        driver = simple_driver(toe_con_parent, 'rotation_euler', f'pose.bones["Toe{side}"].scale[0]', 2)
        mult = -0.75*half_pi*(i - 2)
        if side == ".R":
            mult = -mult
        driver.expression = f'{mult}*(min(1.1,max(0.98, var))-1.0)'
 
        for j in range(1, len(toe_bone_names[i])):
            bn = pb[toe_bone_names[i][j]]
            bn.rotation_mode = 'XYZ'
            exp = "-1.5 * 3.1416 * (var + min(1.1,var1) - 2.0)"
            driver = simple_driver(bn, "rotation_euler", f'pose.bones["{toe_con.name}"].scale[1]', 0)
            add_driver(driver, f'pose.bones["Toe{side}"].scale[1]', "var1")
            driver.expression = exp
 
        sole = pb[sole_bone_names[i]]
        damped_track(sole, toe_con.name)
 
        toe_con.rotation_mode = 'YZX'
        con = toe_con.constraints.new(type='LIMIT_DISTANCE')
        con.target = rig
        con.subtarget = sole_parent.name
        con.limit_mode = 'LIMITDIST_ONSURFACE'
 
    for i in range(5):
        name = sole_bone_names[i]
        data.bones[name].name = "DEF." + name
 
        for j in range(len(toe_bone_names[i])):
            name = toe_bone_names[i][j]
            data.bones[name].name = "DEF." + name
 
def setup_arm(side):
    org_bone_names = ["shoulder", "upper_arm", "forearm", "hand"]
    org_bone_names = [f"{name}{side}" for name in org_bone_names]
    def_bone_names = [f"DEF.{name}" for name in org_bone_names]
 
    bpy.ops.object.mode_set(mode='EDIT')
    parent = eb["DEF.spine.003"]
 
    def_bones = [eb[name] for name in org_bone_names]
    for i,bone in enumerate(def_bones):
        bone.name = def_bone_names[i]
        bone.use_connect = False
 
    shoulder_start = Vector(def_bones[0].head)
    shoulder_end = Vector(def_bones[0].tail)
    shoulder_dir = shoulder_end - shoulder_start
    shoulder_dir = shoulder_dir.normalized()
    shoulder_start.y = shoulder_end.y
    shoulder_start.z = shoulder_end.z
 
    arm_root = new_edit_bone("MCH.arm.root" + side, shoulder_start, shoulder_end)
    arm_root.length *= 0.1
    arm_root.parent = parent
 
    shoulder_parent = new_edit_bone("MCH.shoulder.parent" + side, shoulder_start, shoulder_end)
    shoulder_parent.length *= 0.1
    shoulder_parent.parent = arm_root
 
    shoulder = new_edit_bone("Shoulder" + side, shoulder_start, shoulder_end)
    shoulder.parent = shoulder_parent
 
    shoulder_rot_ref = new_edit_bone("MCH.shoulder.rot" + side, shoulder_start, shoulder_start + shoulder_dir*0.01)
    shoulder_rot_ref.parent = shoulder
 
    up_vector = new_edit_bone("MCH.shoulder.up" + side, shoulder_start, shoulder_start + Vector((0,0,0.02)))
    up_vector.parent = parent
 
    back_vector = new_edit_bone("MCH.shoulder.back" + side, shoulder_start, shoulder_start + Vector((0,0.02,0)))
    back_vector.parent = parent

    front_vector = new_edit_bone("MCH.shoulder.front" + side, shoulder_start, shoulder_start + Vector((-0.02 if side == ".L" else 0.02, -0.02, 0)))
    front_vector.parent = parent

    side_vector = new_edit_bone("MCH.shoulder.side" + side, shoulder_start, shoulder_start + Vector((0.02 if side == ".L" else -0.02, 0, 0)))
    side_vector.parent = parent

    arm_parent = new_edit_bone("MCH.Arm.parent" + side, shoulder.tail, shoulder.tail + (shoulder.tail - shoulder.head) * 0.2)
    arm_parent.parent = arm_root

    vec = Vector((0, 1.0, 1.0)).normalized()
    tail = arm_parent.head + vec*0.05
    twist_vec = new_edit_bone("MCH.upper_arm.twist.vector" + side, arm_parent.head, tail)
    twist_vec.parent = arm_parent
 
    pole = def_bones[1].tail + (def_bones[1].tail - (def_bones[1].head + def_bones[2].tail) * 0.5)
    def_bones[1].roll = compute_roll(def_bones[1], pole)
    def_bones[2].roll = compute_roll(def_bones[2], pole)
 
    def_bones[1].parent = arm_parent
 
    ik_upper_arm = new_edit_bone("MCH.ik.upper_arm" + side, def_bones[1].head, def_bones[1].tail, def_bones[1].roll)
    ik_upper_arm.parent = arm_parent
 
    ik_forearm = new_edit_bone("MCH.ik.forearm" + side, def_bones[2].head, def_bones[2].tail, def_bones[2].roll)
    ik_forearm.parent = ik_upper_arm
 
    ik_hand_parent = new_edit_bone("MCH.ik.hand.parent" + side, def_bones[3].head, def_bones[3].tail, def_bones[3].roll)
    ik_hand_parent.parent = None
 
    ik_arm = new_edit_bone("IK.Arm" + side, def_bones[3].head, def_bones[3].tail, def_bones[3].roll)
    ik_arm.parent = ik_hand_parent

    arm_reset_vec = new_edit_bone("MCH.arm.reset.vec" + side, def_bones[1].head, def_bones[2].tail)
    arm_reset_vec.parent = parent

    ik_arm_vec = new_edit_bone("MCH.ik.arm.vec" + side, def_bones[1].head, def_bones[2].tail, def_bones[1].roll)
    ik_arm_vec.length = 0.1
    ik_arm_vec.parent = arm_parent

    ik_arm_pose_vec = new_edit_bone("MCH.ik.arm_pole.vec" + side, def_bones[1].head, def_bones[2].tail, def_bones[1].roll)
    ik_arm_pose_vec.length = 0.1
    ik_arm_pose_vec.parent = parent

    ik_soft = new_edit_bone("MCH.ik.arm.soft" + side, def_bones[1].head, def_bones[2].tail, def_bones[1].roll)
    ik_soft.length = 0.05
    ik_soft.parent = ik_arm_vec

    ik_pole_parent = new_edit_bone("MCH.ik.arm.pole.parent" + side, def_bones[1].head, def_bones[2].tail)
    ik_pole_parent.length = 0.1
    ik_pole_parent.parent = None
    
    head =  def_bones[1].tail + def_bones[1].z_axis*def_bones[1].length*1.2
    ik_pole = new_edit_bone("IK.Arm.Pole" + side, head, head + Vector((0,0.05,0)))
    ik_pole.parent = ik_pole_parent
 
    ik_pole_wire = new_edit_bone("IK.Arm.Pole.Wire" + side, ik_forearm.head, ik_pole.head)
    ik_pole_wire.parent = arm_parent
 
    fk_upper_arm = new_edit_bone("FK.upper_arm" + side, def_bones[1].head, def_bones[1].tail, def_bones[1].roll)
    fk_upper_arm.parent = arm_root
 
    fk_forearm = new_edit_bone("FK.forearm" + side, def_bones[2].head, def_bones[2].tail, def_bones[2].roll)
    fk_forearm.parent = fk_upper_arm
 
    fk_hand = new_edit_bone("FK.hand" + side, def_bones[3].head, def_bones[3].tail, def_bones[3].roll)
    fk_hand.parent = def_bones[2]

    reset_length = def_bones[1].length + def_bones[2].length

    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones
    
    shoulder = pb["Shoulder" + side]
    shoulder.rotation_mode = 'XYZ'
    shoulder.lock_location = (True, True, True)

    fk_bones_names = ["FK.upper_arm" + side, "FK.forearm" + side, "FK.hand" + side]
    fk_bones = [pb[name] for name in fk_bones_names]
    for fk_bone in fk_bones:
        fk_bone.lock_location = (True, True, True)

    ik_hand_parent = pb["MCH.ik.hand.parent" + side]
    ik_arm = pb["IK.Arm" + side]
    ik_arm["parent_node"] = [0.0, 1.0, 0.0, 0.0, 0.0]

    ik_soft = pb["MCH.ik.arm.soft" + side]
    setup_soft_ik(ik_soft, ik_arm, reset_length)
 
    ik_pole_wire = pb["IK.Arm.Pole.Wire" + side]
    copy_loc(ik_pole_wire, "MCH.ik.forearm" + side)
    simple_muscle(ik_pole_wire, "IK.Arm.Pole" + side)
    ik_pole_wire.bone.display_type = 'WIRE'
    ik_pole_wire.bone.hide_select = True
 
    sub_targets = ["Pivot", "DEF.spine.003", "DEF.spine.001", "DEF.spine", "DEF.head"]
    con = ik_hand_parent.constraints.new(type='ARMATURE')
    for i in range(5):
        tar  = con.targets.new()
        tar.target = rig
        tar.subtarget = sub_targets[i]
        tar.weight = 1.0 if i==1 else 0.0
        simple_driver(tar, 'weight', f'pose.bones["IK.Arm{side}"]["parent_node"][{i}]')
 
    arm_parent = pb["MCH.Arm.parent" + side]
    copy_loc(arm_parent,"DEF.shoulder" + side, 1,1)
 
    fk_upper_arm = pb["FK.upper_arm" + side]
    fk_upper_arm.rotation_mode = 'YXZ'
 
    fk_forearm = pb["FK.forearm" + side]
    fk_forearm.lock_rotation = (False, True, True)
    fk_forearm.rotation_mode = 'XYZ'
 
    fk_hand = pb["FK.hand" + side]
    fk_hand.rotation_mode = 'XZY'
    fk_hand["ikfk"] = [0.0, 1.0]
    fk_hand.id_properties_ui("ikfk").update(min=0.0, max=1.0)
 
    def_shoulder = pb["DEF.shoulder" + side]
    constraint = copy_rot(def_shoulder, "MCH.shoulder.rot" + side)
    constraint.use_y = False
 
    def_upperarm = pb["DEF.upper_arm" + side]
    copy_rot(def_upperarm, "MCH.ik.upper_arm" + side)
    constraint =  copy_rot(def_upperarm, "FK.upper_arm" + side)
    simple_driver(constraint, "influence", f'pose.bones["FK.hand{side}"]["ikfk"][0]')
 
    def_forearm = pb["DEF.forearm" + side]
    copy_rot(def_forearm, "MCH.ik.forearm" + side)
    constraint = copy_rot(def_forearm, "FK.forearm" + side)
    simple_driver(constraint, "influence", f'pose.bones["FK.hand{side}"]["ikfk"][0]')
 
    def_hand = pb["DEF.hand" + side]
    copy_rot(def_hand, "IK.Arm" + side)
    constraint = copy_rot(def_hand, "FK.hand" + side)
    simple_driver(constraint, "influence", f'pose.bones["FK.hand{side}"]["ikfk"][1]')
 
    ik_forearm = pb["MCH.ik.forearm" + side]
    constraint = ik_forearm.constraints.new(type='IK')
    constraint.target = rig
    constraint.subtarget = "MCH.ik.arm.soft" + side
    constraint.pole_target = rig
    constraint.pole_subtarget = "IK.Arm.Pole" + side
    constraint.chain_count = 2 
    constraint.pole_angle = 90.0 * deg2rad

    ik_arm_vec = pb["MCH.ik.arm.vec" + side]
    ik_arm_vec.rotation_mode = 'XYZ'
    damped_track(ik_arm_vec, "IK.Arm" + side)

    ik_arm_pose_vec = pb["MCH.ik.arm_pole.vec" + side]
    ik_arm_pose_vec.rotation_mode = 'XYZ'
    damped_track(ik_arm_pose_vec, "IK.Arm" + side)

    # auto pole for IK ---------
    ik_pole = pb["IK.Arm.Pole" + side]
    ik_pole["auto_pole"] = 1.0
    ik_pole_parent = pb["MCH.ik.arm.pole.parent" + side]
    ik_pole_parent.rotation_mode = 'XZY'

    driver = new_driver(ik_arm_vec, "rotation_euler", 1)
    driver_with_matrix(driver, ["MCH.upper_arm.twist.vector"+side, "MCH.ik.arm_pole.vec" + side])
    var = half_pi
    if side == ".L":
        var = -var
    exp = 'max(0,(dot(mat1, mat2, False)-0.5))*2'
    driver.expression = f'{var} * ({exp})'

    sub_targets = ["Pivot", "MCH.ik.arm_pole.vec" + side]
    con = ik_pole_parent.constraints.new(type='ARMATURE')
    for i in range(2):
        tar  = con.targets.new()
        tar.target = rig
        tar.subtarget = sub_targets[i]
        driver = simple_driver(tar, 'weight', f'pose.bones["IK.Arm.Pole{side}"]["auto_pole"]')
        if i==0:
            driver.expression = "1.0-var"

    driver = new_driver(ik_pole_parent, "rotation_euler",1)
    add_driver(driver, f'pose.bones["IK.Arm.Pole{side}"]["auto_pole"]', "auto")
    driver_with_matrix(driver, ["MCH.ik.arm_pole.vec" + side, "MCH.shoulder.side" + side, "MCH.shoulder.back" + side, "MCH.shoulder.up" + side, "MCH.arm.reset.vec" + side])
    add_distance_driver(driver, "MCH.ik.arm_pole.vec" + side, "IK.Arm" + side, "dist")

    driver.expression = f"auto_pole_arm(auto, {side=='.R'}, dist, {reset_length}, mat1, mat2, mat3, mat4, mat5)"
    
def setup_fingers(side):
    palm_bone_names = [f"palm.0{i}{side}" for i in range(1,5)]
    finger_names = ["index", "middle", "ring", "pinky"]
    first_bone_names = [f"f_{name}.01{side}" for name in finger_names]
    first_bone_names.append(f"thumb.02{side}")
    root_bone_names = palm_bone_names + ["thumb.01" + side]
    palm_parent_names = []
    finger_con_names = []
 
    rest_bone_names = [["thumb.03" + side]]
    for name in finger_names:
        rest_bone_names.append([f"f_{name}.02{side}", f"f_{name}.03{side}"])
 
    root_bone_names = [root_bone_names[-1]] + root_bone_names[:-1]
    first_bone_names = [first_bone_names[-1]] + first_bone_names[:-1]
 
    bpy.ops.object.mode_set(mode='EDIT')
    hand = eb["DEF.hand" + side]
    for i in range(5):
        root_bone = eb[root_bone_names[i]]
        first_bone = eb[first_bone_names[i]]
        second_bone = eb[rest_bone_names[i][0]]
        
        finger_con = new_edit_bone(f"Finger.0{i+1}" + side, first_bone.head, first_bone.tail, first_bone.roll)
        finger_con_names.append(finger_con.name)
        finger_con.length *= 2.5
        finger_con.parent = hand
 
        palm_parent = new_edit_bone(f"MCH.palm.0{i}.parent" + side, root_bone.head, root_bone.tail, root_bone.roll)
        palm_parent_names.append(palm_parent.name)
        palm_parent.parent = hand
 
        root_bone.parent = palm_parent
        finger_con.parent = palm_parent
            
    p_name = "palm.04" + side
    palm_con = new_edit_bone(f"Palm" + side, eb[p_name].head, eb[p_name].tail, eb[p_name].roll)
    palm_con.length *= 1.5
    palm_con.parent = hand
 
    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones

    palm_con = pb["Palm" + side]
    palm_con.lock_location = (True, True, True)
 
    for i in range(5):
        root_bone = pb[root_bone_names[i]]
        first_bone = pb[first_bone_names[i]]
        second_bone = pb[rest_bone_names[i][0]]
        finger_con = pb[finger_con_names[i]]
 
        finger_con.rotation_mode = 'XYZ'
        second_bone.rotation_mode = 'XYZ'
        
        copy_rot(first_bone, finger_con_names[i])
        damped_track(root_bone, finger_con_names[i])
 
        constraint = finger_con.constraints.new(type='LIMIT_DISTANCE')
        constraint.target = rig
        constraint.subtarget = palm_parent_names[i]
        constraint.limit_mode = 'LIMITDIST_ONSURFACE'
 
        exp = "1.5 * -3.1416 * (var - 1)"
 
        driver = simple_driver(second_bone, "rotation_euler", f'pose.bones["{finger_con.name}"].scale[1]', 0)
        driver.expression = exp
 
        if i>0:
            finger_con["rotate_offset"] = 0.5
 
            add_driver(driver,f'pose.bones["{finger_con.name}"]["rotate_offset"]', "var1")
            driver.expression = "var1 * 1.5 * -3.1416 * (var - 1)"
 
            third_bone = pb[rest_bone_names[i][1]]
            third_bone.rotation_mode = 'XYZ'
            driver = simple_driver(third_bone, "rotation_euler", f'pose.bones["{finger_con.name}"].scale[1]', 0)
            add_driver(driver,f'pose.bones["{finger_con.name}"]["rotate_offset"]', "var1")
 
            driver.expression = "(1.0 - var1) * 1.5 * -3.1416 * (var - 1)"
 
        if i>1:
            palm_parent = pb[palm_parent_names[i]]
            constraint = copy_rot(palm_parent, "Palm" + side)
            constraint.influence = float(i-1)/3.0
            constraint.owner_space = 'LOCAL'
            constraint.target_space = 'LOCAL'
 
    for name in palm_bone_names:
        data.bones[name].name = "DEF." + name
    
    for i in range(1, 4):
        for name in finger_names:
            n = f"f_{name}.0{i}{side}"
            data.bones[n].name = "DEF." + n
 
        n = f"thumb.0{i}{side}"
        data.bones[n].name = "DEF." + n
 
def setup_twist(side):
    twist_seg = settings.twist_bones
 
    # upper_arm
    bpy.ops.object.mode_set(mode='EDIT')
    eb = data.edit_bones
 
    arm_parent = eb['MCH.Arm.parent' + side]
    def_upper_arm = eb['DEF.upper_arm' + side]
    def_upper_arm.display_type = 'WIRE'
    def_upper_arm.use_deform = False
 
    twist_bones =  div_twist_bones(def_upper_arm, twist_seg)
    twist_bones_names = []
    for i in range(twist_seg):
        name = f"DEF.upper_arm.twist00{i+1}{side}"
        twist_bones[i].name = name
        twist_bones_names.append(name)
        twist_bones[i].parent = arm_parent if i==0 else def_upper_arm
    
    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones
 
    for i, name in enumerate(twist_bones_names):
        bn = pb[name]
        copy_loc(bn, 'DEF.upper_arm' + side, 1, i/twist_seg)
        if i>0 and i < twist_seg-1:
            t = i/(twist_seg-1)
            copy_rot(bn, twist_bones_names[0], 1.0-t)
            copy_rot(bn, 'DEF.upper_arm' + side, t)
 
    def_upperarm_twist = pb[twist_bones_names[0]]
    damped_track(def_upperarm_twist, 'DEF.forearm'+side)
 
    pb[twist_bones_names[0]].rotation_mode = 'YXZ'
    # fcurve = pb[twist_bones_names[0]].driver_add("rotation_euler", 1)
    # driver = fcurve.driver
    # driver.type = 'SCRIPTED'
    driver = new_driver(pb[twist_bones_names[0]], "rotation_euler", 1)
    driver_with_matrix(driver, ["MCH.upper_arm.twist.vector"+side, "DEF.upper_arm"+side])
    var = 90.0 * deg2rad
    if side == ".L":
        var = -var
 
    exp = 'max(0,(dot(mat1, mat2, False)-0.5))*2'
    driver.expression = f'{var} * ({exp})'
 
    # forearm
    bpy.ops.object.mode_set(mode='EDIT')
    eb = data.edit_bones
 
    def_forearm = eb['DEF.forearm' + side]
    def_forearm.display_type = 'WIRE'
    def_forearm.use_deform = False
    hand = eb[f'DEF.hand{side}']
 
    twist_bones =  div_twist_bones(def_forearm, twist_seg)
    twist_bones_names = []
    for i in range(twist_seg):
        name = f"DEF.forearm.twist00{i+1}{side}"
        twist_bones[i].name = name
        twist_bones_names.append(name)
        twist_bones[i].parent = def_forearm if i<twist_seg-1 else hand
 
    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones
 
    for i, name in enumerate(twist_bones_names):
        bn = pb[name]
        copy_loc(bn, 'DEF.forearm' + side, 1, i/twist_seg)
        if i>0 and i < twist_seg-1:
            t = i/(twist_seg-1)
            copy_rot(bn, twist_bones_names[twist_seg-1], 1.0-t)
            copy_rot(bn, 'DEF.forearm' + side, t)
    
    def_forearm_twist = pb[twist_bones_names[twist_seg-1]]
    damped_track(def_forearm_twist, 'DEF.hand'+side)
 
    # thigh
    bpy.ops.object.mode_set(mode='EDIT')
    eb = data.edit_bones
 
    leg_parent = eb['MCH.Leg.parent' + side]
    def_thigh = eb['DEF.Thigh' + side]
    def_thigh.display_type = 'WIRE'
    def_thigh.use_deform = False
 
    twist_bones =  div_twist_bones(def_thigh, twist_seg)
    twist_bones_names = []
    for i in range(twist_seg):
        name = f"DEF.Thigh.twist00{i+1}{side}"
        twist_bones[i].name = name
        twist_bones_names.append(name)
        twist_bones[i].parent = leg_parent if i==0 else def_thigh
 
    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones
 
    for i, name in enumerate(twist_bones_names):
        bn = pb[name]
        copy_loc(bn, 'DEF.Thigh' + side, 1, i/twist_seg)
        if i>0 and i < twist_seg-1:
            t = i/(twist_seg-1)
            copy_rot(bn, twist_bones_names[0], 1.0-t)
            copy_rot(bn, 'DEF.Thigh' + side, t)
 
    def_thigh_twist = pb[twist_bones_names[0]]
    damped_track(def_thigh_twist, 'DEF.Thigh'+side, 1.0)
 
    # shin
    bpy.ops.object.mode_set(mode='EDIT')
    eb = data.edit_bones
 
    def_shin = eb['DEF.Shin' + side]
    def_shin.display_type = 'WIRE'
    def_shin.use_deform = False
    foot = eb[f'DEF.foot{side}']
 
    twist_bones =  div_twist_bones(def_shin, twist_seg)
    twist_bones_names = []
    for i in range(twist_seg):
        name = f"DEF.Shin.twist00{i+1}{side}"
        twist_bones[i].name = name
        twist_bones_names.append(name)
        twist_bones[i].parent = def_shin if i<twist_seg-1 else foot
 
    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones
 
    for i, name in enumerate(twist_bones_names):
        bn = pb[name]
        copy_loc(bn, 'DEF.Shin' + side, 1, i/twist_seg)
        if i>0 and i < twist_seg-1:
            t = i/(twist_seg-1)
            copy_rot(bn, twist_bones_names[twist_seg-1], 1.0-t)
            copy_rot(bn, 'DEF.Shin' + side, t)
    
    def_forearm_twist = pb[twist_bones_names[twist_seg-1]]
    damped_track(def_forearm_twist, 'DEF.foot'+side)
 
def setup_muscles():
    bpy.ops.object.mode_set(mode='EDIT')
    eb = data.edit_bones
 
    if settings.build_belly_muscles and eb.get("belly") is not None:
        hip_spine = eb["DEF.spine"]
        chest_spine = eb["DEF.spine.002"]
        belly_muscle = eb["belly"]
        belly_muscle.name = "DEF.belly.muscle"
        belly_muscle.use_deform = True
        belly_muscle.parent = chest_spine
        
        belly_tar = new_edit_bone("MCH.belly.tar", belly_muscle.tail, belly_muscle.tail + belly_muscle.y_axis * 0.02)
        belly_tar.parent = hip_spine
 
        bpy.ops.object.mode_set(mode='POSE')
        pb = rig.pose.bones
        belly_muscle = pb["DEF.belly.muscle"]
        con = simple_muscle(belly_muscle, "MCH.belly.tar", 2.5)
        con.use_bulge_max = True
        con.bulge_max = 7.0
 
    for side in sides:
        bpy.ops.object.mode_set(mode='EDIT')
 
        def_bones = [eb[name+side] for name in ["DEF.shoulder", "DEF.upper_arm", "DEF.forearm", "DEF.hand"]]
 
        head = Vector(def_bones[1].head)
        tail = Vector(def_bones[1].tail)
        end = head.lerp(tail, 0.25)
 
        if settings.build_shoulder_muscles:
            def_should_muscle = new_edit_bone("DEF.shoulder.muscle" + side, def_bones[0].center, end)
            def_should_muscle.use_deform = True
            def_should_muscle.parent = def_bones[0]

        parent = eb["DEF.spine.002"]
        if settings.build_chest_muscles:
            chest_muscle_pos = parent.head + parent.z_axis * parent.length*0.5
            chest_muscle_pos.x = parent.length*0.2 if side==".L" else -parent.length*0.2
            def_chest_muscle = new_edit_bone("DEF.chest.muscle" + side, chest_muscle_pos, end)
            def_chest_muscle.use_deform = True
            def_chest_muscle.parent = parent
 
        if settings.build_back_muscles:
            back_muscle_pos = parent.center - parent.z_axis * parent.length*0.3
            back_muscle_pos.x = parent.length*0.2 if side==".L" else -parent.length*0.2
            def_back_muscle = new_edit_bone("DEF.back.muscle" + side, back_muscle_pos, end)
            def_back_muscle.use_deform = True
            def_back_muscle.parent = parent
 
        if settings.build_upper_arm_muscles:
            head = Vector(def_bones[1].head)
            tail = Vector(def_bones[1].tail)
            start = head.lerp(tail, 0.25)
 
            head = Vector(def_bones[2].head)
            tail = Vector(def_bones[2].tail)
            end = head.lerp(tail, 0.25)
 
            def_arm_muscle = new_edit_bone("DEF.arm.muscle" + side, start, end)
            def_arm_muscle.use_deform = True
            def_arm_muscle.parent = def_bones[1]
 
        if settings.build_leg_muscles:
            hip = eb["DEF.spine"]
            thigh = eb["DEF.Thigh" + side]
 
            leg_muscle2 = new_edit_bone("DEF.leg.muscle2" + side, hip.head, thigh.tail)
            leg_muscle2.use_deform = True
            leg_muscle2.parent = hip
 
        # -------------setup constraints
        bpy.ops.object.mode_set(mode='POSE')
        pb = rig.pose.bones

        if settings.build_shoulder_muscles:
            simple_muscle(pb["DEF.shoulder.muscle" + side], "DEF.upper_arm" + side, 0, 0.25)
        if settings.build_back_muscles:
            simple_muscle(pb["DEF.back.muscle" + side], "DEF.upper_arm" + side, 0, 0.25)
        if settings.build_chest_muscles:
            simple_muscle(pb["DEF.chest.muscle" + side], "DEF.upper_arm" + side, 0, 0.25)
 
        if settings.build_leg_muscles:
            leg_muscle2 = pb["DEF.leg.muscle2" + side]
            simple_muscle(leg_muscle2, "DEF.Thigh" + side, 0, 1.0)
        
        if settings.build_upper_arm_muscles:
            def_arm_muscle = pb["DEF.arm.muscle" + side]
            simple_muscle(def_arm_muscle, "DEF.forearm" + side, 4.0, 0.25)
 
def setup_self_collision():
    for side in sides:
        # kneel area
        if settings.build_kneel_area:
            bpy.ops.object.mode_set(mode='EDIT')
            eb = data.edit_bones
 
            def_thigh = eb["DEF.Thigh" + side]
            def_shin = eb["DEF.Shin" + side]
 
            sc_thigh = new_edit_bone("DEF.SC.Thigh" + side, def_thigh.center, def_thigh.center + def_thigh.y_axis * def_thigh.length*0.2, def_thigh.roll)
            sc_thigh.use_deform = True
            sc_thigh.parent = def_thigh
 
            sc_shin = new_edit_bone("DEF.SC.Shin" + side, def_shin.center - def_shin.y_axis * def_shin.length*0.2, def_shin.center, def_shin.roll)
            sc_shin.use_deform = True
            sc_shin.parent = def_shin
 
            bpy.ops.object.mode_set(mode='POSE')
            sc_thigh = rig.pose.bones["DEF.SC.Thigh" + side]
            sc_shin = rig.pose.bones["DEF.SC.Shin" + side]
 
            for scbone in [sc_thigh, sc_shin]:
                scbone['sc_from'] = 0.65
                scbone['sc_push'] = [0.07, 1.2]
 
                fcurve = scbone.driver_add("location", 2)
                driver = fcurve.driver  
                driver.use_self = True
                driver.type = 'SCRIPTED' 

                shin_name = "MCH.shin" if settings.build_extra_kneel else "DEF.Shin"
 
                driver_with_matrix(driver,["MCH.thigh" + side, shin_name + side])
                exp = f"max(0,-dot(mat1, mat2, False))"
                
                exp = f"smoother(max(0,{exp}- self['sc_from'])/(1.0-self['sc_from']))"
 
                driver.expression = f"self['sc_push'][0] * {exp}"
 
                fcurve = scbone.driver_add("scale", 0)
                driver = fcurve.driver  
                driver.use_self = True
                driver.type = 'SCRIPTED' 
                driver_with_matrix(driver,["MCH.thigh" + side, shin_name + side])
                driver.expression = f"1 + self['sc_push'][1] * {exp}"
 
        # elbow area
        if settings.build_elbow_area:
            bpy.ops.object.mode_set(mode='EDIT')
 
            upper_arm = data.edit_bones["DEF.upper_arm" + side]
            forearm = data.edit_bones["DEF.forearm" + side]
 
            sc_upper_arm = data.edit_bones.new("DEF.SC.upper_arm" + side)
 
            mat = upper_arm.matrix.to_3x3()
            dir = mat @ Vector((0, 0, -1))
            sc_upper_arm.head = upper_arm.center
            dir = mat.to_3x3() @ Vector((0, 1, 0))
            sc_upper_arm.tail = sc_upper_arm.head + dir*upper_arm.length*0.2
            sc_upper_arm.roll = upper_arm.roll
            sc_upper_arm.use_deform = True
            sc_upper_arm.parent = upper_arm
 
            sc_forearm = data.edit_bones.new("DEF.SC.forearm" + side)
            mat = forearm.matrix.to_3x3()
            dir = mat @ Vector((0, 0, -1))
            sc_forearm.head = forearm.center - forearm.y_axis * forearm.length*0.2
            sc_forearm.tail = forearm.center
            sc_forearm.roll = forearm.roll
            sc_forearm.use_deform = True
            sc_forearm.parent = forearm
 
            bpy.ops.object.mode_set(mode='POSE')    
            pb = rig.pose.bones
            sc_upper_arm = pb["DEF.SC.upper_arm" + side]
            sc_forearm = pb["DEF.SC.forearm" + side]
            for scbone in [sc_upper_arm, sc_forearm]:
                scbone['sc_from'] = 0.2
                scbone['sc_push'] = [0.04, 1.5]
 
                fcurve = scbone.driver_add("location", 2)
                driver = fcurve.driver  
                driver.use_self = True
                driver.type = 'SCRIPTED' 
 
                driver_with_matrix(driver,["DEF.upper_arm" + side, "DEF.forearm" + side])
                exp = f"max(0,-dot(mat1, mat2, False))"
 
                exp = f"smoother(max(0,{exp}- self['sc_from'])/(1.0-self['sc_from']))"
                driver.expression = f"self['sc_push'][0] * {exp}"
 
                fcurve = scbone.driver_add("scale", 0)
                driver = fcurve.driver  
                driver.use_self = True
                driver_with_matrix(driver,["DEF.upper_arm" + side, "DEF.forearm" + side])
                driver.type = 'SCRIPTED' 
                driver.expression = f"1 + self['sc_push'][1] * {exp}"
 
        # armpit area
        if settings.twist_bones>1 and settings.build_armpit_area:
            bpy.ops.object.mode_set(mode='EDIT')
            eb = data.edit_bones
 
            upper_arm_twist = eb["DEF.upper_arm.twist001" + side]
            upper_arm = eb["DEF.upper_arm" + side]
 
            sc_armpit = new_edit_bone("DEF.SC.armpit" + side, upper_arm.center - upper_arm.y_axis * upper_arm.length * 0.2, upper_arm.center)
            # sc_armpit.head = upper_arm.center - upper_arm.y_axis * upper_arm.length * 0.2
            # sc_armpit.tail = upper_arm.center
            roll = compute_roll(sc_armpit, sc_armpit.tail + Vector((0,1,0)))
            sc_armpit.roll = roll
            sc_armpit.use_deform = True
            sc_armpit.parent = upper_arm_twist
 
            bpy.ops.object.mode_set(mode='POSE')
            pb = rig.pose.bones
 
            sc_armpit = pb["DEF.SC.armpit" + side]
            sc_armpit['sc_from'] = 0.9
            sc_armpit['sc_push'] = [0.08, 1.0]
 
            fcurve = sc_armpit.driver_add("location", 0)
            driver = fcurve.driver  
            driver.use_self = True
            driver.type = 'SCRIPTED' 
 
            driver_with_matrix(driver,["DEF.upper_arm" + side, "DEF.spine.003"])
            exp = f"max(0,-dot(mat1, mat2, False))"
            exp = f"smoother(max(0,{exp}- self['sc_from'])/(1.0-self['sc_from']))"
 
            var = 1 if side == ".L" else -1
            driver.expression = f"{var} * self['sc_push'][0] * {exp}"
 
            fcurve = sc_armpit.driver_add("scale", 2)
            driver = fcurve.driver  
            driver.use_self = True
            driver_with_matrix(driver,["DEF.upper_arm" + side, "DEF.spine.003"])
            driver.type = 'SCRIPTED' 
            driver.expression = f"1 + self['sc_push'][1] * {exp}"
 
def setup_scapula(side):
    if data.bones["scapula"+side] is None:
        return
 
    bpy.ops.object.mode_set(mode='EDIT')
 
    parent = data.edit_bones["DEF.spine.003"]
    shoulder = data.edit_bones["DEF.shoulder" + side]
 
    def_bone = data.edit_bones["scapula" + side]
    def_bone.name = "DEF.scapula" + side
    def_bone.tail.y = def_bone.head.y
    def_bone.tail.z = def_bone.head.z
    def_bone.parent = parent
 
    scapula_pos = data.edit_bones.new("MCH.scapula.pos" + side)
    scapula_pos.roll = def_bone.roll
    scapula_pos.head = def_bone.head
    scapula_pos.tail = def_bone.tail
    scapula_pos.length *= 0.1
    scapula_pos.use_deform = False
    scapula_pos.parent = shoulder
 
    scapula_tar = data.edit_bones.new("MCH.scapula.tar" + side)
    tar_pos = Vector(def_bone.tail)
    tar_pos.x = 0.0
    scapula_tar.head = tar_pos
    scapula_tar.tail = tar_pos + Vector((0.0, 0.0, 0.05))
    scapula_tar.use_deform = False
    scapula_tar.parent = parent
 
    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones
    def_bone = pb["DEF.scapula" + side]
    copy_loc(def_bone, "MCH.scapula.pos" + side)
 
    damped_track(def_bone, "MCH.scapula.tar" + side)
 
def setup_auto_shoulder():
    bpy.ops.object.mode_set(mode='EDIT')
    for side in sides:
        shoulder_parent = eb["MCH.shoulder.parent" + side]
        upper_arm = eb["DEF.upper_arm" + side]
        forearm = eb["DEF.forearm" + side]

        # used for avoid dependency circle
        autoshoulder_start = new_edit_bone("MCH.autoshoulder.start" + side, upper_arm.head, upper_arm.head + Vector((0,0.01,0)))
        autoshoulder_start.parent = shoulder_parent.parent

        # by ik
        ik_autoshoulder = new_edit_bone("MCH.ik.autoshoulder" + side, shoulder_parent.head, shoulder_parent.tail, shoulder_parent.roll)
        ik_autoshoulder.parent = shoulder_parent.parent

        ik_autoshoulder_vec = new_edit_bone("MCH.ik.autoshoulder.vec" + side, upper_arm.head, upper_arm.tail, upper_arm.roll)
        ik_autoshoulder_vec.parent = shoulder_parent.parent
        ik_autoshoulder_vec_forearm = new_edit_bone("MCH.ik.autoshoulder.forearm" + side, forearm.head, forearm.tail, forearm.roll)
        ik_autoshoulder_vec_forearm.parent = ik_autoshoulder_vec

        # by fk
        fk_autoshoulder = new_edit_bone("MCH.fk.autoshoulder" + side, shoulder_parent.head, shoulder_parent.tail, shoulder_parent.roll)
        fk_autoshoulder.parent = shoulder_parent.parent

    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones
 
    for side in sides:
        shoulder_parent = pb["MCH.shoulder.parent" + side]
        shoulder = pb[f"Shoulder{side}"]
        shoulder["auto_shoulder"] = 1.0
        shoulder.id_properties_ui("auto_shoulder").update(min=0.0, max=1.0, default=1.0)

        upper_arm = pb[f'DEF.upper_arm{side}']
        forearm = pb[f'DEF.forearm{side}']
        reset_length = upper_arm.length + forearm.length

        copy_rot(shoulder_parent, "MCH.ik.autoshoulder" + side)
        con = copy_rot(shoulder_parent, "MCH.fk.autoshoulder" + side)
        simple_driver(con, "influence", f'pose.bones["FK.hand{side}"]["ikfk"][0]')

        # prox ik solver
        ik_autoshoulder_vec_forearm = pb["MCH.ik.autoshoulder.forearm" + side]
        con = ik_autoshoulder_vec_forearm.constraints.new(type='IK')
        con.target = rig
        con.subtarget = "IK.Arm" + side
        con.pole_target = rig
        con.pole_subtarget = "IK.Arm.Pole" + side
        con.pole_angle = 90.0 * deg2rad
        con.chain_count = 2

        ik_autoshoulder = pb["MCH.ik.autoshoulder" + side]
        fk_autoshoulder = pb["MCH.fk.autoshoulder" + side]
        ik_autoshoulder.rotation_mode = 'YZX'
        fk_autoshoulder.rotation_mode = 'YZX'

        def setup_autoshoulder_drivers(pb, refbone_name):
            driver = new_driver(pb, "rotation_euler", 0)
            add_driver(driver, f'pose.bones["Shoulder{side}"]["auto_shoulder"]', "auto")
            ang = 15 * deg2rad
            driver_with_matrix(driver,[refbone_name, 'MCH.shoulder.up' + side])
            exp1 = f"smooth(dot(mat1, mat2))"
            driver.expression = f"auto* {ang} * {exp1}"

            driver = new_driver(pb, "rotation_euler", 2)
            add_driver(driver, f'pose.bones["Shoulder{side}"]["auto_shoulder"]', "auto")
            driver_with_matrix(driver,[refbone_name, 'MCH.shoulder.up' + side, 'MCH.shoulder.back' + side, 'MCH.shoulder.front' + side])
            exp2 = "0.5*smooth(min(1.0,dot(mat1, mat3)))"
            add_distance_driver(driver, "MCH.autoshoulder.start" + side, "IK.Arm" + side, "dist")
            dist = f"pow(min(dist*0.85, {reset_length})/{reset_length}, 5)"
            exp3 = f"{dist}*dot(mat1, mat4)"

            ang = 30.0 * deg2rad
            if side==".R":
                ang = -ang
                exp2 = "-"+exp2
                exp3 = "-"+exp3

            driver.expression = f"auto*({ang}*{exp1} + {exp2} - {exp3})"

        setup_autoshoulder_drivers(ik_autoshoulder, "MCH.ik.autoshoulder.vec" + side)
        setup_autoshoulder_drivers(fk_autoshoulder, "FK.upper_arm" + side)

def setup_soft_ik(ik_soft:PoseBone, ik_con:PoseBone, reset_length:float, default = 0.02):
    ik_con["soft_ik"] = default
    ik_con.id_properties_ui("soft_ik").update(min=0.0, max=0.05, default=default)
    driver = new_driver(ik_soft, "location", 1)
    add_distance_driver(driver, ik_soft.bone.parent.name, ik_con.name, "dist")
    add_driver(driver, f'pose.bones["{ik_con.name}"]["soft_ik"]', "soft")
    driver.expression = f"soft_ik(soft, dist, {reset_length})"

def new_edit_bone(name, head, tail, roll=None, use_deform=False):
    bone = eb.new(name)
    bone.head = head
    bone.tail = tail
    bone.use_deform = use_deform

    if roll is not None:
        bone.roll = roll
    return bone
 
def setup_match_fkik():
    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones
 
    for side in sides:
        # leg
        match_group = "Leg"
 
        fk_bones = [pb[f"FK.{name}{side}"] for name in ["thigh", "shin", "foot"]]
        fk_targets = ["MCH.thigh", "MCH.shin", "DEF.foot"]
        for i in range(3):
            fk_bones[i].ren_rig_tags.match_group = match_group
            fk_bones[i].ren_rig_tags.match_order = i
            fk_bones[i].ren_rig_tags.match_type = "rot"
            fk_bones[i].ren_rig_tags.match_target = fk_targets[i]

        ik_bones = [pb[f"IK.{name}{side}"] for name in ["Leg", "Leg.Pole"]]
        ik_targets = ["MCH.ik_leg_match", "MCH.thigh"]
        ik_match_type = ["loc_rot", "pole"]
        for i,bn in enumerate(ik_bones):
            bn.ren_rig_tags.match_group = match_group
            bn.ren_rig_tags.match_order = i
            bn.ren_rig_tags.match_type = ik_match_type[i]
            bn.ren_rig_tags.match_target = ik_targets[i]

        toe = pb[f'Toe{side}']
        toe.ren_rig_tags.match_group = match_group
        toe.ren_rig_tags.match_order = 3
        toe.ren_rig_tags.match_type = "rot"
        toe.ren_rig_tags.match_target = "DEF.Toe"
 
        # arm
        match_group = "Arm"

        fk_bones = [pb[f"FK.{name}{side}"] for name in ["upper_arm", "forearm", "hand"]]
        fk_targets = ["DEF.upper_arm", "DEF.forearm", "DEF.hand"]
        for i in range(3):
            fk_bones[i].ren_rig_tags.match_group = match_group
            fk_bones[i].ren_rig_tags.match_type = "rot"
            fk_bones[i].ren_rig_tags.match_order = i
            fk_bones[i].ren_rig_tags.match_target = fk_targets[i]

        ik_bones = [pb[f"IK.{name}{side}"] for name in ["Arm", "Arm.Pole"]]
        ik_targets = ["DEF.hand", "DEF.upper_arm"]
        ik_match_type = ["loc_rot", "pole"]
        for i, bn in enumerate(ik_bones):
            bn.ren_rig_tags.match_group = match_group
            bn.ren_rig_tags.match_order = i
            bn.ren_rig_tags.match_type = ik_match_type[i]
            bn.ren_rig_tags.match_target = ik_targets[i]
 
def setup_ui():
    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones

    head_con = pb["Head"]
    head_con.ren_rig_tags.target = "Head"
    head_con.ren_rig_tags.param = "follow_target"
    head_con.ren_rig_tags.text = "Follow Head Target"
 
    chest = pb["Chest"]
    chest.id_properties_ui("follow_chest").update(min=0.0, max=1.0, default=0.6)
    chest.ren_rig_tags.target = "Chest"
    chest.ren_rig_tags.param = "follow_chest"
    chest.ren_rig_tags.text = "Mid Chest Follow(0.6)"
 
    hip = pb["Hip"]
    hip.id_properties_ui("follow_hip").update(min=0.0, max=1.0, default=0.3)
    hip.ren_rig_tags.target = "Hip"
    hip.ren_rig_tags.param = "follow_hip"
    hip.ren_rig_tags.text = "Mid Hip Follow(0.3)"

    waist = pb["Waist"]
    waist.ren_rig_tags.target = "Waist"
 
    for side in sides:
        for name in ["FK.thigh", "FK.shin", "FK.foot"]:
            bone = pb[f"{name}{side}"]
            bone.ren_rig_tags.target = "FK.foot"
            bone.ren_rig_tags.param = "ikfk"

        ik_leg = pb[f"IK.Leg{side}"]
        ik_leg.ren_rig_tags.target = "FK.foot | IK.Leg"
        ik_leg.ren_rig_tags.param = "ikfk | soft_ik, grounding, pivot_offset"
        ik_leg.ren_rig_tags.text = f"_ | Soft IK, Grounding, Pivot Offset"

        ik_pole = pb[f"IK.Leg.Pole{side}"]
        ik_pole.ren_rig_tags.target = "FK.foot | IK.Leg.Pole"
        ik_pole.ren_rig_tags.param = "ikfk | auto_pole"
        ik_pole.ren_rig_tags.text = f"_ | Auto Pole"

    for side in sides:
        shoulder = pb[f"Shoulder{side}"]
        shoulder.ren_rig_tags.target = "Shoulder"
        shoulder.ren_rig_tags.param = "auto_shoulder"
        shoulder.ren_rig_tags.text = f"Auto Shoulder"

        pb[f"IK.Arm.Pole{side}"].id_properties_ui("auto_pole").update(min=0.0, max=1.0, default=1.0, subtype='FACTOR')
        pb[f"IK.Arm{side}"].id_properties_ui("soft_ik").update(min=0.0, max=0.1, default=0.02, subtype='FACTOR')

        for name in ["FK.upper_arm", "FK.forearm", "FK.hand"]:
            bone = pb[f"{name}{side}"]
            bone.ren_rig_tags.target = f"FK.hand"
            bone.ren_rig_tags.param = "ikfk"

        ik_arm = pb[f"IK.Arm{side}"]
        ik_arm.ren_rig_tags.target = "FK.hand | IK.Arm"
        ik_arm.ren_rig_tags.param = "ikfk | soft_ik"
        ik_arm.ren_rig_tags.text = f"_ | Soft IK"

        ik_pole = pb[f"IK.Arm.Pole{side}"]
        ik_pole.ren_rig_tags.target = "FK.hand | IK.Arm.Pole"
        ik_pole.ren_rig_tags.param = "ikfk | auto_pole"
        ik_pole.ren_rig_tags.text = f"_ | Auto Pole"

        if settings.build_fingers:
            for i in range(1,5):
                finger_name = f"Finger.0{i+1}"
                finger = pb[finger_name + side]
                finger.id_properties_ui("rotate_offset").update(min=0.0, max=1.0)
                finger.ren_rig_tags.target = finger_name
                finger.ren_rig_tags.param = "rotate_offset"
                finger.ren_rig_tags.text = f"Rotate Offset"
    
def init_bone_collections():
    collections_to_del = ["Torso (Tweak)", "Fingers (Detail)", "Arm.L (Tweak)", "Arm.R (Tweak)", "Leg.L (Tweak)", "Leg.R (Tweak)"]
    for collection_name in collections_to_del:
        collection = data.collections.get(collection_name)
        if collection is not None:
            data.collections.remove(collection)
 
    collections_to_add = ['Toes']
    for collection_name in collections_to_add:
        data.collections.new(name=collection_name)
 
def update_bone_collections():
    mch_bones = []
    def_bones = []
 
    for bone in data.bones:
        if bone.name.startswith("MCH."):
            mch_bones.append(bone)
        
        if bone.name.startswith("DEF."):
            def_bones.append(bone)
 
    for bone in mch_bones:
        for collection in bone.collections:
            collection.unassign(bone)
 
    for bone in def_bones:
        for collection in bone.collections:
            collection.unassign(bone)
 
    collection = data.collections.new(name="MCH")
    for bone in mch_bones:
        if "MCH" not in bone.collections:
            collection.assign(bone)

    setting = data.ren_rig_props

    collection = data.collections.new(name="DEF")
    for bone in def_bones:
        if "DEF" not in bone.collections:
            collection.assign(bone)
    collection.is_visible = setting.toggle_deform
 
    hide_collections = ["MCH", "Arm.R (FK)", "Arm.L (FK)", "Leg.R (FK)", "Leg.L (FK)", "Fingers", "Toes"]
    for collection_name in hide_collections:
        collection = data.collections.get(collection_name)
        if collection is not None:
            collection.is_visible = False
 
    collection = data.collections.get("Torso")
    bone_names = ["Waist", "Chest", "Hip", "Head", "Head.Target"]
    bones = [data.bones.get(name) for name in bone_names]
    for bone in bones:
        collection.assign(bone)
    collection.is_visible = setting.toggle_torso

    collection = data.collections.get("Root")
    bone_names = ["Root", "Pivot"]
    bones = [data.bones.get(name) for name in bone_names]
    for bone in bones:
        collection.assign(bone)
    collection.is_visible = setting.toggle_root
 
    for side in sides:
        collection = data.collections.get(f"Leg{side} (IK)")
        bone_names = [f"{name}{side}" for name in ["IK.Leg", "IK.Heel", "IK.Leg.Pole", "IK.Leg.Pole.Wire", "IK.Toe", "FK.foot", "Sole"]]
        bones = [data.bones.get(name) for name in bone_names]
        for bone in bones:
            if bone is not None:
                collection.assign(bone)
 
        collection = data.collections.get(f"Leg{side} (FK)")
        bone_names = [f"{name}{side}" for name in ["FK.thigh", "FK.shin", "FK.foot", "FK.Toe", "Sole"]]
        bones = [data.bones.get(name) for name in bone_names]
        for bone in bones:
            if bone is not None:
                collection.assign(bone)
 
        collection = data.collections.get(f"Arm{side} (IK)")
        bone_names = [f"{name}{side}" for name in ["IK.Arm", "IK.Arm.Pole", "IK.Arm.Pole.Wire", "FK.hand", "Shoulder"]]
        bones = [data.bones.get(name) for name in bone_names]
        for bone in bones:
            if bone is not None:
                collection.assign(bone)
 
        collection = data.collections.get(f"Arm{side} (FK)")
        bone_names = [f"{name}{side}" for name in ["FK.upper_arm", "FK.forearm", "FK.hand", "Shoulder"]]
        bones = [data.bones.get(name) for name in bone_names]
        for bone in bones:
            if bone is not None:
                collection.assign(bone)
 
        collection = data.collections.get("Fingers")
        bone_names = [f"Finger.0{i}{side}" for i in range(1, 6)]
        bones = [data.bones.get(name) for name in bone_names]
        for bone in bones:
            if bone is not None:
                collection.assign(bone)
        collection.assign(data.bones.get("Palm"+side))
        collection.is_visible = setting.toggle_finger
 
        collection = data.collections.get("Toes")
        bone_names = [f'Toe.0{i}{side}' for i in range(1, 6)]
        bone_names.append(f'Sole{side}')
        bones = [data.bones.get(name) for name in bone_names]
        for bone in bones:
            if bone is not None:
                collection.assign(bone)
        collection.is_visible = setting.toggle_toes
 
def set_custom_shapes():
    for bone in data.bones:
        if bone.name.startswith("MCH."):
            bone.display_type = 'WIRE'
 
    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones
 
    ignore_length = ["Root", "Pivot", "Head", "Head.Target", "Waist", "Hip", "Chest", "Shoulder.L", "Shoulder.R", 
    "IK.Arm.Pole.L", "IK.Arm.Pole.R", "IK.Leg.Pole.R", "IK.Leg.Pole.L"]
 
    override_transform = {
        "Chest": "DEF.spine.003",
        "Hip": "DEF.spine",
        "Head": "DEF.head",
        "IK.Leg.L": "DEF.foot.L",
        "IK.Leg.R": "DEF.foot.R",
        "FK.foot.L": "DEF.foot.L",
        "FK.foot.R": "DEF.foot.R",
        "FK.upper_arm.L": "DEF.upper_arm.L",
        "FK.upper_arm.R": "DEF.upper_arm.R",
        "FK.forearm.L": "DEF.forearm.L",
        "FK.forearm.R": "DEF.forearm.R",
    }

    for name in ignore_length:
        pb[name].use_custom_shape_bone_size = False

    for name in override_transform:
        pb[name].custom_shape_transform = pb[override_transform[name]]
 
    for pbone in pb:
        target_curve_name = f"{source_armature.name}.WGT.{pbone.name}"
        shape = bpy.data.objects.get(target_curve_name)
        if shape is not None:
            pbone.custom_shape = shape
            pbone.custom_shape_wire_width = 1.2

    for side in sides:
        pb[f"IK.Leg.Pole.Wire{side}"].custom_shape_wire_width = 1.0
        pb[f"IK.Arm.Pole.Wire{side}"].custom_shape_wire_width = 1.0
 
def set_color_palettes():
    red_bones = ["Hip", "Chest"]
    for bone_name in red_bones:
        bone = data.bones.get(bone_name)
        bone.color.palette = 'THEME01'  
 
    yellow_bones = ["Root", "Pivot", "Head", "Head.Target", "Waist"]
    for bone_name in yellow_bones:
        bone = data.bones.get(bone_name)
        bone.color.palette = 'THEME09'  
 
    for bone in data.bones:
        if bone.name.startswith("DEF."):
            bone.color.palette = 'THEME13'
        else:
            if not bone.name.startswith("MCH."):
                if bone.name.endswith(".L"):
                    bone.color.palette = 'THEME04'
                elif bone.name.endswith(".R"):
                    bone.color.palette = 'THEME03'

    pink_bones = ["FK.foot","FK.hand"]
    for side in sides:
        for name in pink_bones:
            data.bones[name + side].color.palette = 'THEME05'
 
def compute_roll(ebone, pole):
    ebone.roll = 0
    M = ebone.matrix
    Y = M.col[1].xyz.normalized()
    Z = M.col[2].xyz.normalized()
 
    V = pole - ebone.head
    Zt = V - Y * V.dot(Y)
 
    if Zt.length < 1e-6:
        return 0.0
 
    Zt.normalize()
 
    cos_t = Z.dot(Zt)
    sin_t = Z.cross(Zt).dot(Y)
 
    return math.atan2(sin_t, cos_t)
 
def copy_rot(pbone, target_name, influence = 1.0):
    constraint = pbone.constraints.new(type='COPY_ROTATION')
    constraint.target = rig
    constraint.subtarget = target_name
    constraint.influence = influence
    return constraint
 
def copy_loc(pbone, target_name, influence = 1.0, head_tail = 0.0):
    constraint = pbone.constraints.new(type='COPY_LOCATION')
    constraint.target = rig
    constraint.subtarget = target_name
    constraint.influence = influence
    constraint.head_tail = head_tail
    return constraint

def damped_track(pbone, target_name, head_tail=0.0):
    con = pbone.constraints.new(type='DAMPED_TRACK')
    con.target = rig
    con.subtarget = target_name
    con.head_tail = head_tail
    return con

def new_driver(node, path, pass_index = -1):
    if pass_index != -1:
        fcurve = node.driver_add(path, pass_index)
    else:
        fcurve = node.driver_add(path)
 
    driver = fcurve.driver
    driver.type = "SCRIPTED"
    return driver

def simple_driver(node, path, data_path, pass_index = -1, var_name = "var"):
    driver = new_driver(node, path, pass_index)

    prop_var = driver.variables.new()
    prop_var.name = var_name
    prop_var.type = "SINGLE_PROP"
    prop_target = prop_var.targets[0]
    prop_target.id = rig
    prop_target.data_path = data_path
    driver.expression = var_name
    return driver
 
def add_driver(driver, data_path, var_name):
    prop_var = driver.variables.new()
    prop_var.name = var_name
    prop_var.type = "SINGLE_PROP"
    prop_target = prop_var.targets[0]
    prop_target.id = rig
    prop_target.data_path = data_path

def add_distance_driver(driver, boneA_name, boneB_name, var_name):
    dist_var = driver.variables.new()
    dist_var.name = var_name
    dist_var.type = "LOC_DIFF"

    dist_target1 = dist_var.targets[0]
    dist_target1.id = rig
    dist_target1.bone_target = boneA_name
    dist_target1.transform_space = "WORLD_SPACE"

    dist_target2 = dist_var.targets[1]
    dist_target2.id = rig
    dist_target2.bone_target = boneB_name
    dist_target2.transform_space = "WORLD_SPACE"
 
def driver_with_matrix(driver, bone_names):
    var_names = [f'mat{i+1}' for i in range(len(bone_names))]
    for i, bn_name in enumerate(bone_names):
        prop_var = driver.variables.new()
        prop_var.name = var_names[i]
        prop_var.type = "SINGLE_PROP"
        prop_target = prop_var.targets[0]
        prop_target.id = rig
        prop_target.data_path = f'pose.bones["{bn_name}"].matrix'
 
def resume_regenerate_data():
    source_armature.hide_viewport = True

    for data in regenerate_data:
        child = data["child"]
        parent_bone = data["parent_bone"]
        matrix = data["matrix"]

        child.parent = rig
        if parent_bone != "":
            child.parent_type = 'BONE'
            child.parent_bone = parent_bone
            child.matrix_world = matrix
        
        for modifier in child.modifiers:
            if modifier.type == 'ARMATURE':
                    modifier.object = rig

    bpy.ops.object.mode_set(mode='OBJECT')
    
def div_twist_bones(ebone, segment):
    head = Vector(ebone.head)
    tail = Vector(ebone.tail)
    roll = ebone.roll
 
    t = 1.0/segment
 
    twist_bones = []
    _from = 0.0
    _to = t
    for i in range(segment):
        _to = min(1.0, _to)
        start = head.lerp(tail, _from)
        end = head.lerp(tail, _to)
 
        bone = new_edit_bone(f"{ebone.name}.Twist.00{i+1}", start, end, roll)
        bone.use_deform = True
        twist_bones.append(bone)
 
        _from += t
        _to += t
 
    return twist_bones
 
def simple_muscle(pbone, target_name, bulge=0.0, head_tail=0.0):
    pbone.bone.display_type = 'STICK'
    con = pbone.constraints.new(type='STRETCH_TO')
    con.target = rig
    con.subtarget = target_name
    con.bulge = bulge
    con.head_tail = head_tail
    return con
 
# ------------------------------------------------------------
 
def align_location(src_bone, des_bone):
    src_local_mat = src_bone.bone.matrix_local.inverted() @ des_bone.matrix
    src_bone.location = src_local_mat.translation
 
def align_rotation(src_bone, des_bone):
    src_local_mat = src_bone.bone.matrix_local.inverted() @ des_bone.matrix
    rot_mode = src_bone.rotation_mode
    if rot_mode == "QUATERNION":
        src_bone.rotation_quaternion = src_local_mat.to_quaternion()
    elif rot_mode == "AXIS_ANGLE":
        src_bone.rotation_axis_angle = src_local_mat.to_axis_angle()
    else:
        src_bone.rotation_euler = src_local_mat.to_euler(src_bone.rotation_mode)

def is_ren_rig(obj):
    return obj.type == 'ARMATURE' and obj.data.ren_rig_props.tag == "Ren Rig"

def redraw():
    if bpy.context.object is None:
        return
        
    bpy.context.view_layer.update()
    bpy.context.object.update_tag(refresh={'OBJECT'})
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == 'VIEW_3D':
                area.tag_redraw()

# def update_k_rig(scene):
#     rigObjects = [obj for obj in scene.objects if is_ren_rig(obj)]
#     if not rigObjects or len(rigObjects) == 0:
#         return False

#     for obj in rigObjects:
#         obj.update_tag(refresh={'OBJECT'})
 
# def on_timer(args):
#     context = args['context']
#     update_k_rig(context.scene)

#     context.view_layer.update()
#     for window in context.window_manager.windows:
#         for area in window.screen.areas:
#             if area.type == 'VIEW_3D':
#                 area.tag_redraw()
 
 
# @persistent  
# def on_file_loaded(scene):
#     evt.remove('ontimer', on_timer)
#     rigObjects = [obj for obj in bpy.context.scene.objects if is_ren_rig(obj)]
#     if rigObjects:
#         evt.add('ontimer', on_timer)

class RenRigTagsProperties(bpy.types.PropertyGroup):
    # for parameters UI
    target: bpy.props.StringProperty(name="Target", default='NONE') #type: ignore
    param: bpy.props.StringProperty(name="Parameter") #type: ignore
    text: bpy.props.StringProperty(name="Parameter Name") #type: ignore
    minmax: bpy.props.FloatVectorProperty(name="Parameter MinMax", size=2, default=(0.0, 1.0)) #type: ignore
 
    # for match IK/FK
    match_order: bpy.props.IntProperty(name="Match Order") #type: ignore
    match_group: bpy.props.StringProperty(name="Match Group", default='NONE') #type: ignore
    match_target: bpy.props.StringProperty(name="Match Target", default='NONE') #type: ignore
    match_type: bpy.props.StringProperty(name="Match Type") #type: ignore

def register():
    # bpy.app.handlers.load_post.append(on_file_loaded)
 
    bpy.utils.register_class(RenRigTagsProperties)
    bpy.types.PoseBone.ren_rig_tags = bpy.props.PointerProperty(type=RenRigTagsProperties)
 
def unregister():
    # bpy.app.handlers.load_post.remove(on_file_loaded)
    # evt.remove('ontimer', on_timer)
 
    bpy.utils.unregister_class(RenRigTagsProperties)
    del bpy.types.PoseBone.ren_rig_tags
# ------------------------------------------------------------