import os
import bpy
from mathutils import Matrix, Quaternion, Vector
import json

from . import driver, event, timer, smart
from . import rigging as rig
from .rigging import redraw, align_location, align_rotation, is_ren_rig, sides

bl_info = {
    "name": "Ren Rig",
    "author": "Kazama666",
    "description": "A nice rigging tool for human characters",
    "blender": (4, 2, 0),
    "version": (0, 5, 0),
    "location": "View3D > Tool Panel",
    "warning": "",
    "category": "Generic",
}

def update_bone_collections(self, context):
    active_obj = context.active_object
    prop = active_obj.data.ren_rig_props
    data = active_obj.data
    data.collections["Torso"].is_visible = prop.toggle_torso
    data.collections["Fingers"].is_visible = prop.toggle_finger
    data.collections["Toes"].is_visible = prop.toggle_toes
    data.collections["Root"].is_visible = prop.toggle_root
    data.collections["DEF"].is_visible = prop.toggle_deform

def update_arm_collections(self, context):
    active_obj = context.active_object
    prop = active_obj.data.ren_rig_props
    data = active_obj.data

    pb = active_obj.pose.bones

    toggle_names = ["toggle_arm_L", "toggle_arm_R"]
    fk_collections = ["Arm.L (FK)", "Arm.R (FK)"]
    ik_collections = ["Arm.L (IK)", "Arm.R (IK)"]
    for i,side in enumerate(sides):
        fk_collection = fk_collections[i]
        ik_collection = ik_collections[i]
        toggle = getattr(prop, toggle_names[i])

        if not toggle:
            data.collections[fk_collection].is_visible = False
            data.collections[ik_collection].is_visible = False
        else:
            ikfk = pb["FK.hand" + side]["ikfk"][0]
            data.collections[fk_collection].is_visible = ikfk>0.0
            data.collections[ik_collection].is_visible = ikfk<1.0

def update_leg_collections(self, context):
    active_obj = context.active_object
    prop = active_obj.data.ren_rig_props
    data = active_obj.data

    pb = active_obj.pose.bones

    toggle_names = ["toggle_leg_L", "toggle_leg_R"]
    fk_collections = ["Leg.L (FK)", "Leg.R (FK)"]
    ik_collections = ["Leg.L (IK)", "Leg.R (IK)"]
    for i,side in enumerate(sides):
        fk_collection = fk_collections[i]
        ik_collection = ik_collections[i]
        toggle = getattr(prop, toggle_names[i])

        if not toggle:
            data.collections[fk_collection].is_visible = False
            data.collections[ik_collection].is_visible = False
        else:
            ikfk = pb["FK.foot" + side]["ikfk"][0]
            data.collections[fk_collection].is_visible = ikfk>0.0
            data.collections[ik_collection].is_visible = ikfk<1.0

def update_hand_parent(self, context):
    active_obj = context.active_object
    active_bone = active_obj.data.bones.active
    if active_bone is None:
        return

    prop = None
    if active_bone.name == "IK.Arm.L":
        prop = active_obj.data.ren_rig_props.hand_parent_L
    elif active_bone.name == "IK.Arm.R":
        prop = active_obj.data.ren_rig_props.hand_parent_R

    if prop == None:
        return

    ik_hand = active_obj.pose.bones[active_bone.name]

    for i in range(5):
        ik_hand["parent_node"][i] = 0.0

    match prop:
        case "PIVOT":
            ik_hand["parent_node"][0] = 1.0
        case "CHEST":
            ik_hand["parent_node"][1] = 1.0
        case "WAIST":
            ik_hand["parent_node"][2] = 1.0
        case "HIPS":
            ik_hand["parent_node"][3] = 1.0
        case "HEAD":
            ik_hand["parent_node"][4] = 1.0

def get_file_path(file_name):
    addon_dir = os.path.dirname(os.path.realpath(__file__))
    return os.path.join(addon_dir, "blender", file_name)

class RiggingSettingProperties(bpy.types.PropertyGroup):
    show_setting: bpy.props.BoolProperty(name="Show Setting", default=False)  # type: ignore
    show_layer: bpy.props.BoolProperty(name="Show Layer", default=True)  # type: ignore
    show_property: bpy.props.BoolProperty(name="Show Property", default=True)  # type: ignore

    rig_name: bpy.props.StringProperty(name="Name", default="Ren Rig")  # type: ignore

    show_basic: bpy.props.BoolProperty(name="Basic", default=True)  # type: ignore
    twist_bones: bpy.props.IntProperty(name="Twist Bone Segments", default=2, min=1, max=5)  # type: ignore
    build_fingers: bpy.props.BoolProperty(name="Fingers", default=False)  # type: ignore
    build_toes: bpy.props.BoolProperty(name="Toes", default=False)  # type: ignore

    show_extra: bpy.props.BoolProperty(name="Extra", default=True)  # type: ignore
    build_extra_elbow: bpy.props.BoolProperty(name="Elbow", default=False)  # type: ignore
    build_extra_hip: bpy.props.BoolProperty(name="Hip", default=False)  # type: ignore
    build_extra_kneel: bpy.props.BoolProperty(name="Kneel", default=False)  # type: ignore
    kneel_radius: bpy.props.FloatProperty(name="radius", default=0.02)  # type: ignore
    build_extra_groin: bpy.props.BoolProperty(name="Groin", default=False)  # type: ignore
    groin_radius: bpy.props.FloatProperty(name="length", default=0.04)  # type: ignore

    show_muscles: bpy.props.BoolProperty(name="Muscles", default=True)  # type: ignore
    build_shoulder_muscles: bpy.props.BoolProperty(name="Shoulder", default=True)  # type: ignore
    build_upper_arm_muscles: bpy.props.BoolProperty(name="Upper Arm", default=False)  # type: ignore
    build_leg_muscles: bpy.props.BoolProperty(name="Thigh", default=False)  # type: ignore
    build_chest_muscles: bpy.props.BoolProperty(name="Chest", default=False)  # type: ignore
    build_back_muscles: bpy.props.BoolProperty(name="Back", default=False)  # type: ignore
    build_belly_muscles: bpy.props.BoolProperty(name="Belly", default=False)  # type: ignore

    show_self_collision: bpy.props.BoolProperty(name="Self Collision", default=True)  # type: ignore
    build_kneel_area: bpy.props.BoolProperty(name="Kneel Area", default=False)  # type: ignore
    build_elbow_area: bpy.props.BoolProperty(name="Elbow Area", default=False)  # type: ignore
    build_armpit_area: bpy.props.BoolProperty(name="Armpit Area", default=False)  # type: ignore

class RenRigProperties(bpy.types.PropertyGroup):
    tag: bpy.props.StringProperty(name="Tag", default="NONE")  # type: ignore
    source: bpy.props.StringProperty(name="Source", default="NONE")  # type: ignore
    has_fingers: bpy.props.BoolProperty(name="Has Fingers", default=False)  # type: ignore
    has_toes: bpy.props.BoolProperty(name="Has Toes", default=False)  # type: ignore
    
    toggle_torso: bpy.props.BoolProperty(name="Torso", default=True, update=update_bone_collections)  # type: ignore

    toggle_arm_R: bpy.props.BoolProperty(name="Arm.R", default=True, update=update_arm_collections)  # type: ignore
    toggle_arm_L: bpy.props.BoolProperty(name="Arm.L", default=True, update=update_arm_collections)  # type: ignore

    toggle_finger: bpy.props.BoolProperty(name="Fingers", default=False, update=update_bone_collections)  # type: ignore

    toggle_leg_R: bpy.props.BoolProperty(name="Leg.R", default=True, update=update_leg_collections)  # type: ignore
    toggle_leg_L: bpy.props.BoolProperty(name="Leg.L", default=True, update=update_leg_collections)  # type: ignore

    toggle_toes: bpy.props.BoolProperty(name="Toes", default=False, update=update_bone_collections)  # type: ignore
    toggle_root: bpy.props.BoolProperty(name="Root", default=False, update=update_bone_collections)  # type: ignore
    toggle_deform: bpy.props.BoolProperty(name="Deform Bones", default=True, update=update_bone_collections)  # type: ignore

    pre_ikfk:bpy.props.FloatVectorProperty(name="Pre IK/FK", default=(0.0, 0.0, 0.0, 0.0), size=4) # type: ignore

    hand_parent_items = [
        ("NONE", "None", "无"),
        ("PIVOT", "Pivot", "中心"),
        ("CHEST", "Chest", "胸"),
        ("WAIST", " Waist", "腰"),
        ("HIPS", "Hips", "臀"),
        ("HEAD", "Head", "头"),
    ]

    hand_parent_L: bpy.props.EnumProperty(  # type: ignore
        name="Hand Parent",
        items=hand_parent_items,
        default="CHEST",
        update=update_hand_parent,
    )
    hand_parent_R: bpy.props.EnumProperty(  # type: ignore
        name="Hand Parent",
        items=hand_parent_items,
        default="CHEST",
        update=update_hand_parent,
    )

class Ren_RIG_OT_actions(bpy.types.Operator):
    """Execute the main operation"""

    bl_idname = "ren_rig.actions"
    bl_label = "Build Rig"
    bl_description = "operates for ren_rig"
    bl_options = {"REGISTER", "UNDO"}

    action: bpy.props.StringProperty(name="Action", default="BUILD")  # type: ignore
    params: bpy.props.StringProperty(default="{}")  # type: ignore

    # BUILD
    def buildRig(self, context):
        if context.active_object is None:
            return

        rigprop = context.scene.ren_rig_settings
        rig.buildRig(context.active_object, rigprop)

    # ADD_FEMALE
    def add_female(self, context):
        file_path = get_file_path("rig.blend")

        before_objs = set(context.scene.objects)
        bpy.ops.wm.append(filename="WGTS_Ren_rig", directory=file_path + "/Collection/", link=False)
        after_objs = set(context.scene.objects)
        new_objs = after_objs - before_objs

        rig = None
        for obj in new_objs:
            if obj.type == "ARMATURE":
                rig = obj
                break
        pre_name = rig.name
        for obj in new_objs:
            if obj.name.startswith("WGT."):
                obj.name = f"{pre_name}.{obj.name}"

        if context.active_object is not None:
            bpy.ops.object.mode_set(mode="OBJECT")

        bpy.ops.object.select_all(action="DESELECT")
        rig.select_set(True)
        bpy.context.view_layer.objects.active = rig

    def exclude_collections(self, collection):
        if collection.name.startswith("backup") or collection.name.startswith("OpenPose"):
            collection.exclude = True
        for child in collection.children:
            self.exclude_collections(child)

    def default_scene_setting(self):
        for area in bpy.context.screen.areas:
            if area.type != 'VIEW_3D':
                continue

            for space in area.spaces:
                if space.type != 'VIEW_3D':
                    continue
                
                space.overlay.show_relationship_lines = False

                if space.lens == 50.0:
                    space.lens = 150.0

                if space.shading.studiolight_intensity == 1.0:
                    space.shading.studiolight_intensity = 0.2
                space.shading.use_scene_lights = True

    # ADD_REN
    def add_ren(self, context):
        file_path = get_file_path("ren.blend")

        before_objs = set(context.scene.objects)
        bpy.ops.wm.append(filename="Ren", directory=file_path + "/Collection/", link=False)
        after_objs = set(context.scene.objects)

        context.scene.render.hair_type = 'STRIP'

        self.exclude_collections(context.view_layer.layer_collection)
        self.default_scene_setting()
        
        new_objs = after_objs - before_objs
        rig = None
        for obj in new_objs:
            if is_ren_rig(obj):
                rig = obj
                break

        if rig is None:
            return

        bpy.ops.object.select_all(action="DESELECT")
        rig.select_set(True)
        bpy.context.view_layer.objects.active = rig
        redraw()

    # KEY_PARENT
    def key_parent(self, context):
        active_obj = context.active_object
        active_bone = active_obj.data.bones.active
        if active_bone is None:
            return

        prop = None
        if active_bone.name == "IK.Arm.L":
            prop = active_obj.data.ren_rig_props.hand_parent_L
        elif active_bone.name == "IK.Arm.R":
            prop = active_obj.data.ren_rig_props.hand_parent_R

        if prop == None:
            return

        ik_hand = active_obj.pose.bones[active_bone.name]
        frame = context.scene.frame_current
        for i in range(5):
            ik_hand.keyframe_insert(
                data_path=f'["parent_node"]', index=i, frame=frame, group="ParentNode"
            )

    # KEY_MATCH_IKFK
    def key_match_ikfk(self, context):
        active_obj = context.active_object
        active_bone = active_obj.data.bones.active
        if active_bone is None:
            return

        pb = active_obj.pose.bones
        active_pbone = pb[active_bone.name]
        match_group = active_pbone.ren_rig_tags.match_group

        match_bones = []
        for bn in pb:
            if bn.ren_rig_tags.match_group == match_group:
                match_bones.append(bn)

        loc_types = ["loc", "loc_rot", "pole", "zero"]
        rot_types = ["rot", "loc_rot", "zero"]

        frame = context.scene.frame_current

        for bn in match_bones:
            if bn.name == "IK.Leg.L" or bn.name == "IK.Leg.R":
                bn.keyframe_insert(
                    data_path='["grounding"]',
                    frame=context.scene.frame_current,
                )
                bn.keyframe_insert(
                    data_path='["pivot_offset"]',
                    frame=context.scene.frame_current,
                )
            
            if bn.name == "FK.foot.L" or bn.name == "FK.foot.R" or bn.name == "FK.hand.L" or bn.name == "FK.hand.R":
                bn.keyframe_insert(
                    data_path='["ikfk"]',
                    frame=context.scene.frame_current,
                )

            if bn.ren_rig_tags.match_type in loc_types:
                bn.keyframe_insert(
                    data_path="location",
                    frame=frame,
                )
            if bn.ren_rig_tags.match_type in rot_types:
                rot_path = (
                    "rotation_quaternion"
                    if bn.rotation_mode == "QUATERNION"
                    else "rotation_euler"
                )
                bn.keyframe_insert(
                    data_path=rot_path,
                    frame=frame,
                )

    # PARAM_TO_MIN
    def param_to_min(self, context):
        active_obj = context.active_object
        if active_obj is None:
            return

        pb = active_obj.pose.bones
        params = json.loads(self.params)

        target = pb[params["target"]]
        param_name = params["param"]
        index = params["index"]

        ui = target.id_properties_ui(f"{param_name}")
        min = ui.as_dict().get("min")

        if index > -1:
            target[f"{param_name}"][index] = min
        else:
            target[f"{param_name}"] = min

    # PARAM_TO_MAX
    def param_to_max(self, context):
        active_obj = context.active_object
        if active_obj is None:
            return

        pb = active_obj.pose.bones
        params = json.loads(self.params)

        target = pb[params["target"]]
        param_name = params["param"]
        index = params["index"]

        ui = target.id_properties_ui(f"{param_name}")
        max = ui.as_dict().get("max")

        if index > -1:
            target[f"{param_name}"][index] = max
        else:
            target[f"{param_name}"] = max

    # KEY_PARAM
    def key_param(self, context):
        active_obj = context.active_object
        active_bone = active_obj.data.bones.active
        if active_bone is None:
            return

        act_pb = active_obj.pose.bones[active_bone.name]
        node_name = act_pb.ren_rig_tags.target
        if node_name == "NONE":
            return

        side = ""
        if active_bone.name.endswith(".R"):
            side = ".R"
        elif active_bone.name.endswith(".L"):
            side = ".L"

        node = active_obj.pose.bones[node_name + side]
        param_name = act_pb.ren_rig_tags.param
        if param_name == "NONE":
            return

        if node.get(param_name) is None:
            return

        node.keyframe_insert(
            data_path=f'["{param_name}"]',
            index=self.index,
            frame=context.scene.frame_current,
            group=param_name,
        )

    # KEY_KNEE_LOCK
    def key_knee_lock(self, context):
        active_obj = context.active_object
        active_bone = active_obj.data.bones.active
        if active_bone is None:
            return

        frame = context.scene.frame_current

        pb = active_obj.pose.bones

        pb["Waist"].keyframe_insert(
            data_path='["knee_lock"]', frame=frame, group="Knee Lock"
        )

        knee_bone_names = [
            "IK.Leg.Pole.L",
            "IK.Leg.Pole.R",
            "IK.Leg.L",
            "IK.Leg.R",
            "Waist",
            "Hip",
        ]
        for name in knee_bone_names:
            bn = pb[name]
            bn.keyframe_insert(data_path="location", frame=frame, group="Knee Lock")

            data_path = (
                "rotation_quaternion"
                if bn.rotation_mode == "QUATERNION"
                else "rotation_euler"
            )
            bn.keyframe_insert(data_path=data_path, frame=frame, group="Knee Lock")

    # LOCK_KNEE
    def lock_knee(self, context):
        active_obj = context.active_object
        active_bone = active_obj.data.bones.active
        if active_bone is None:
            return

        name = active_bone.name
        if not name.startswith("IK.Leg") and name != "Waist":
            return

        pb = active_obj.pose.bones

        pb["Waist"]["knee_lock"] = 1.0

        for side in [".L", ".R"]:
            ik_pole = pb[f"IK.Leg.Pole{side}"]
            align_location(ik_pole, pb["MCH.IK.shin" + side])

    # UNLOCK_KNEE
    def unlock_knee(self, context):
        active_obj = context.active_object
        active_bone = active_obj.data.bones.active
        if active_bone is None:
            return

        name = active_bone.name
        if not name.startswith("IK.Leg") and name != "Waist":
            return

        pb = active_obj.pose.bones
        if pb["Waist"]["knee_lock"] == 0.0:
            return

        mats = {}
        for side in sides:
            shin = pb.get("MCH.shin" + side)
            if shin is None:
                shin = pb.get("DEF.shin" + side)

            mats[side] = shin.matrix.copy()
        
        hip_mat = pb["Hip"].matrix.copy()

        pb["Waist"]["knee_lock"] = 0.0

        align_location(pb["Waist"], pb["MCH.KL.waist_target"])

        pb["Hip"].matrix = hip_mat
        pb["Hip"].location = Vector((0, 0, 0))

        context.view_layer.update()
        for side in sides:
            ik_pole = pb[f"IK.Leg.Pole{side}"]
            ik_pole.matrix = mats[side]
            ik_pole.rotation_quaternion = Quaternion()
            ik_pole.rotation_euler = Vector((0, 0, 0))

    # MATCH_IKFK
    def match_ikfk(self, context):
        active_obj = context.active_object
        if active_obj is None or active_obj.type != "ARMATURE":
            return {"CANCELLED"}

        tag = active_obj.data.ren_rig_props.tag
        if tag != "Ren Rig":
            return {"CANCELLED"}

        if context.active_object.mode != "POSE":
            return {"CANCELLED"}

        active_bone = active_obj.data.bones.active
        if active_bone is None:
            return {"CANCELLED"}

        active_bone_name = active_bone.name
        active_pose_bone = active_obj.pose.bones[active_bone_name]
        match_group = active_pose_bone.ren_rig_tags.match_group
        if match_group is None or match_group == "NONE":
            return {"CANCELLED"}

        side = ""
        if active_bone_name.endswith(".R"):
            side = ".R"
        elif active_bone_name.endswith(".L"):
            side = ".L"

        pb = active_obj.pose.bones

        parent = None
        if match_group == "Arm":
            parent = pb["FK.hand" + side]
        elif match_group == "Leg":
            parent = pb["FK.foot" + side]

        ik_fk = parent["ikfk"][0]

        match_bones = []
        for bn in pb:
            if bn.name.endswith(side) and bn.ren_rig_tags.match_group == match_group:
                if ik_fk > 0.0 and bn.name.startswith("IK."):
                    match_bones.append(bn)
    
                if ik_fk < 1.0 and bn.name.startswith("FK."):
                    match_bones.append(bn)

        if match_group == "Leg":
            match_bones.append(pb["IK.Leg" + side])
            match_bones.append(pb["Toe" + side])

        if match_group == "Arm" and ik_fk == 0.0:
            match_bones.append(pb["IK.Arm" + side])

        target_matrix = {}
        for bn in match_bones:
            mat = Matrix.Identity(4)
            if bn.ren_rig_tags.match_target != "NONE":
                target = pb[bn.ren_rig_tags.match_target + side]
                mat = target.matrix.copy()

            target_matrix[bn] = mat

        def match_bone(bn):
            if bn.name == "IK.Leg.L" or bn.name == "IK.Leg.R":
                bn["grounding"] = 0.0

            mat = bn.matrix
            mat_tar = target_matrix[bn]

            match bn.ren_rig_tags.match_type:
                case "loc":
                    bn.matrix = mat_tar
                    bn.rotation_quaternion = Quaternion()
                    bn.rotation_euler = Vector((0, 0, 0))
                case "rot":
                    bn.matrix = mat_tar
                    bn.location = Vector((0, 0, 0))
                case "loc_rot":
                    bn.matrix = mat_tar
                case "pole":
                    pbone = pb[bn.ren_rig_tags.match_target + side]
                    if pb["Waist"]["knee_lock"] != 1.0 or not bn.name.startswith("IK.Leg.Pole"):
                        length = pbone.length
                        dir = mat_tar.to_3x3() @ Vector((0, 0, 1))
                        pos = pbone.tail + dir * length * 1.2
                        mat.translation = pos
                case "zero":
                    bn.location = Vector((0, 0, 0))
                    bn.rotation_quaternion = Quaternion()
                    bn.rotation_euler = Vector((0, 0, 0))
            
        for i in range(4):
            for bn in match_bones:
                if bn.ren_rig_tags.match_order == i:
                    match_bone(bn)
                        
            context.view_layer.update()

    # DEBUG
    def debug(self, context):
        active_obj = context.active_object
        if active_obj is None or active_obj.type != "ARMATURE":
            return {"CANCELLED"}

        if context.active_object.mode != "POSE":
            return {"CANCELLED"}

        active_bone = active_obj.data.bones.active
        if active_bone is None:
            return {"CANCELLED"}

        s = "Abc.abc.L, Bbb.bbb.L"
        s1 = s.split("|")
        s1 = [s.strip() for s in s1]
        print(s1)
        
        pass

    def execute(self, context):
        match self.action:
            case "BUILD":
                self.buildRig(context)
            case "ADD_FEMALE":
                self.add_female(context)
            case "ADD_REN":
                self.add_ren(context)
            case "KEY_PARENT":
                self.key_parent(context)
            case "KEY_MATCH_IKFK":
                self.key_match_ikfk(context)
            case "KEY_PARAM":
                self.key_param(context)
            case "PARAM_TO_MIN":
                self.param_to_min(context)
            case "PARAM_TO_MAX":
                self.param_to_max(context)
            case "KEY_KNEE_LOCK":
                self.key_knee_lock(context)
            case "LOCK_KNEE":
                self.lock_knee(context)
            case "UNLOCK_KNEE":
                self.unlock_knee(context)
            case "MATCH_IKFK":
                self.match_ikfk(context)
            case "DEBUG":
                self.debug(context)

        redraw()

        return {"FINISHED"}

class Ren_Rig_PT_panel(bpy.types.Panel):
    bl_label = "Ren Rig"
    bl_idname = "REN_RIG_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Item"

    @classmethod
    def poll(cls, context):
        active_obj = context.active_object
        return (active_obj is not None) and (active_obj.type == "ARMATURE")

    # def draw_header_preset(self, context):
    #     layout = self.layout
    #     rigprop = context.scene.ren_rig_settings
    #     row = layout.row()
    #     row.prop(rigprop, "show_setting", icon="PREFERENCES", text="", toggle=True)

    def draw_setting(self, context):
        timer_properties = context.scene.ren_rig_timer
        layout = self.layout
        col = layout.column()
        col.prop(timer_properties, "enabled", toggle=True, text="RealTime")
        col.prop(timer_properties, "fps")

        active_obj = context.active_object
        tag = active_obj.data.ren_rig_props.tag
        if tag != "Ren Rig":
            return

        # col.operator(K_RIG_OT_actions.bl_idname, text="Debug").action = "DEBUG"

        layout.separator(type="LINE")

    def draw_builder(self, context):
        layout = self.layout
        rigprop = context.scene.ren_rig_settings

        row = layout.row()
        row.prop(rigprop, "rig_name")
        layout.separator(type="LINE")

        if self.draw_group_header(rigprop, "show_basic", "Basic"):
            col = layout.column()
            row = col.row()
            row.prop(rigprop, "build_fingers")
            row.prop(rigprop, "build_toes")
            col.prop(rigprop, "twist_bones")
        layout.separator(type="LINE")

        if self.draw_group_header(rigprop, "show_extra", "Extra"):
            row = layout.row()
            row.prop(rigprop, "build_extra_elbow")
            row.prop(rigprop, "build_extra_hip")
            row = layout.row()
            row.prop(rigprop, "build_extra_kneel")
            row.prop(rigprop, "kneel_radius")
            row = layout.row()
            row.prop(rigprop, "build_extra_groin")
            row.prop(rigprop, "groin_radius")
        layout.separator(type="LINE")

        if self.draw_group_header(rigprop, "show_muscles", "Muscles"):
            row = layout.row()
            row.prop(rigprop, "build_shoulder_muscles")
            row.prop(rigprop, "build_belly_muscles")
            row = layout.row()
            row.prop(rigprop, "build_chest_muscles")
            row.prop(rigprop, "build_back_muscles")
            row = layout.row()
            row.prop(rigprop, "build_upper_arm_muscles")
            row.prop(rigprop, "build_leg_muscles")
        layout.separator(type="LINE")

        if self.draw_group_header(rigprop, "show_self_collision", "Self Collision"):
            row = layout.row()
            row.prop(rigprop, "build_kneel_area")
            row.prop(rigprop, "build_elbow_area")

            if rigprop.twist_bones > 1:
                row = layout.row()
                row.prop(rigprop, "build_armpit_area")

        layout.separator(type="LINE")

        layout.operator(Ren_RIG_OT_actions.bl_idname, text="Build Rig").action = "BUILD"

    def draw_group_header(self, prop, prop_name, group_name, icon_name="NONE"):
        layout = self.layout
        icon = "DOWNARROW_HLT" if prop.get(prop_name) else "RIGHTARROW"
        col = layout.column()
        row = col.row(align=True)
        row.prop(prop, prop_name, text="", emboss=False, icon=icon)
        row.label(text=group_name, icon=icon_name)

        return prop.get(prop_name)

    def draw_enum(self, prop, prop_name, text, icon="CON_CHILDOF", parent=None):
        layout = self.layout if parent is None else parent

        split = layout.split(factor=0.5, align=True)
        col_left = split.column(align=True)
        col_left.label(text=text, icon=icon)
        col_right = split.column(align=True)
        col_right.prop(prop, prop_name, text="", emboss=True)

    def draw_param(self, target, params, param_names):
        row = self.layout.row()

        for i in range(len(params)):
            param = params[i]
            if param == "":
                continue
            if param == "ikfk":
                arm_texts = ["Arm IK<->FK", "Hand IK<->FK"]
                leg_texts = ["Leg IK<->FK", "Foot IK<->FK"]

                texts = arm_texts if target.name.startswith("FK.hand") else leg_texts

                for i in range(2):
                    row = self.layout.row()

                    op = row.operator(Ren_RIG_OT_actions.bl_idname, text="", icon="TRIA_LEFT_BAR")
                    op.action = "PARAM_TO_MIN"
                    op.params = json.dumps({
                        "target": target.name,
                        "param": param,
                        "index": i    
                    })

                    op = row.operator(Ren_RIG_OT_actions.bl_idname, text="", icon="TRIA_RIGHT_BAR")
                    op.action = "PARAM_TO_MAX"
                    op.params = json.dumps({
                        "target": target.name,
                        "param": param,
                        "index": i    
                    })

                    row.prop(target, '["ikfk"]', index=i, text=texts[i], slider=True)

                # op = row.operator(K_RIG_OT_actions.bl_idname, text="", icon="KEY_HLT")
                # op.action = "KEY_PARAM"
                # op.index = -1
            else:
                row = self.layout.row()
                
                op = row.operator(Ren_RIG_OT_actions.bl_idname, text="", icon="TRIA_LEFT_BAR")
                op.action = "PARAM_TO_MIN"
                op.params = json.dumps({
                    "target": target.name,
                    "param": param,
                    "index": -1 
                })

                op = row.operator(Ren_RIG_OT_actions.bl_idname, text="", icon="TRIA_RIGHT_BAR")
                op.action = "PARAM_TO_MAX"
                op.params = json.dumps({
                    "target": target.name,
                    "param": param,
                    "index": -1
                })

                row.prop(target, f'["{param}"]', text=param_names[i], slider=True)

                # op = row.operator(K_RIG_OT_actions.bl_idname, text="", icon="KEY_HLT")
                # op.action = "KEY_PARAM"

    def draw_rigged(self, context):
        active_obj = context.active_object
        layout = self.layout
        settings = context.scene.ren_rig_settings
        prop = active_obj.data.ren_rig_props

        if self.draw_group_header(settings, "show_layer", "Layers", "OUTLINER_COLLECTION"):
            layout.label(text=f"Armature: {active_obj.name}")

            col = layout.column()
            col.prop(prop, "toggle_torso", toggle=True)
            layout.split()
            row = layout.row()
            row.prop(prop, "toggle_arm_R", toggle=True)
            row.prop(prop, "toggle_arm_L", toggle=True)

            if prop.has_fingers:
                row = layout.row()
                row.prop(prop, "toggle_finger", toggle=True)

            layout.split()
            row = layout.row()
            row.prop(prop, "toggle_leg_R", toggle=True)
            row.prop(prop, "toggle_leg_L", toggle=True)

            if prop.has_toes:
                row = layout.row()
                row.prop(prop, "toggle_toes", toggle=True)

            layout.split()
            layout.prop(prop, "toggle_root", toggle=True)

            layout.split()
            layout.prop(prop, "toggle_deform", toggle=True)

        layout.separator(type="LINE")

        if context.active_object.mode != "POSE":
            return

        active_bone = active_obj.data.bones.active
        if active_bone is None:
            return

        active_bone_name = active_bone.name
        active_pose_bone = active_obj.pose.bones[active_bone_name]

        if self.draw_group_header(settings, "show_property", "Parameters", "PROPERTIES"):
            row = layout.row()
            row.label(text=f"{active_bone_name}")

            pb = active_obj.pose.bones

            rigged_target = active_pose_bone.ren_rig_tags.target
            rigged_param = active_pose_bone.ren_rig_tags.param
            rigged_param_name = active_pose_bone.ren_rig_tags.text

            if rigged_target == "NONE":
                return

            side = ""
            if active_bone_name.endswith(".R"):
                side = ".R"
            elif active_bone_name.endswith(".L"):
                side = ".L"

            # Match FK/IK
            match_group = active_pose_bone.ren_rig_tags.match_group
            if match_group != "NONE":
                row = layout.row()
    
                icon_row = row.row(align=True)
                icon_row.separator(factor=0.5)
                icon_row.scale_x = 1.48
                icon_row.operator(Ren_RIG_OT_actions.bl_idname, text="", icon="KEY_HLT").action = "KEY_MATCH_IKFK"
                
                # 长按钮
                row.operator(
                    Ren_RIG_OT_actions.bl_idname,
                    text=f"Match FK/IK for: {match_group + side}",
                    icon="SNAP_ON",
                ).action = "MATCH_IKFK"
                

            targets = rigged_target.split("|")
            targets = [f"{t.strip()}{side}" for t in targets]

            params = rigged_param.split("|")
            params = [p.strip() for p in params]
            params = [[s.strip() for s in p.split(",")] for p in params]

            param_names = rigged_param_name.split("|")
            param_names = [p.strip() for p in param_names]
            param_names = [[s.strip() for s in p.split(",")] for p in param_names]

            for i, target_name in enumerate(targets):
                self.draw_param(pb[target_name], params[i], param_names[i])

            layout.split()

            # Hand Parent
            side = "L"
            if active_bone_name == "IK.Arm.L" or active_bone_name == "IK.Arm.R":
                if active_bone_name.endswith(".R"):
                    side = "R"
                row = layout.row()
                row.operator(Ren_RIG_OT_actions.bl_idname, text="", icon="KEY_HLT").action = "KEY_PARENT"
                self.draw_enum(prop, f"hand_parent_{side}", "Hand Parent:", parent=row)

            # Knee Lock
            if active_bone_name == "Waist":
                box = layout.box()
                box.label(text="Knee Locking (Experimental)", icon="EXPERIMENTAL")
                row = box.row()
                row.operator(
                    Ren_RIG_OT_actions.bl_idname, text="Unlock", icon="UNLOCKED"
                ).action = "UNLOCK_KNEE"
                row.prop(pb["Waist"], '["knee_lock"]', text="Knee Lock", slider=True)
                row.operator(
                    Ren_RIG_OT_actions.bl_idname, text="Lock", icon="LOCKED"
                ).action = "LOCK_KNEE"
                row.operator(
                    Ren_RIG_OT_actions.bl_idname, text="", icon="KEY_HLT"
                ).action = "KEY_KNEE_LOCK"

    def draw(self, context):
        # settings = context.scene.ren_rig_settings
        # if settings.show_setting:
        #     self.draw_setting(context)

        active_obj = context.active_object
        tag = active_obj.data.ren_rig_props.tag
        if tag == "Ren Rig":
            self.draw_rigged(context)
        else:
            self.draw_builder(context)

class OBJECT_MT_ren_meta_rigs(bpy.types.Menu):
    bl_label = "Ren meta-Rigs"
    bl_idname = "OBJECT_MT_ren_meta_rigs"

    def draw(self, context):
        layout = self.layout
        layout.operator(Ren_RIG_OT_actions.bl_idname, icon="OUTLINER_OB_ARMATURE", text="Female").action = "ADD_FEMALE"
        layout.operator(Ren_RIG_OT_actions.bl_idname, icon="OUTLINER_OB_ARMATURE", text="Ren(Rig Example)").action = "ADD_REN"

def menu_func(self, context):
    self.layout.separator()
    self.layout.menu(OBJECT_MT_ren_meta_rigs.bl_idname, text="Ren Rig")

cls = [
    RenRigProperties,
    Ren_RIG_OT_actions,
    Ren_Rig_PT_panel,
    RiggingSettingProperties,
    OBJECT_MT_ren_meta_rigs,
]

mds = [event, driver, timer, rig, smart]

def register():
    for md in mds:
        md.register()

    for c in cls:
        bpy.utils.register_class(c)

    bpy.types.VIEW3D_MT_armature_add.append(menu_func)
    bpy.types.Scene.ren_rig_settings = bpy.props.PointerProperty(type=RiggingSettingProperties)
    bpy.types.Armature.ren_rig_props = bpy.props.PointerProperty(type=RenRigProperties)

def unregister():
    for md in mds:
        md.unregister()

    for c in cls:
        bpy.utils.unregister_class(c)

    bpy.types.VIEW3D_MT_armature_add.remove(menu_func)
    del bpy.types.Scene.ren_rig_settings
    del bpy.types.Armature.ren_rig_props
