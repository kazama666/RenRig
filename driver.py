from mathutils import Vector, Matrix
import bpy
from bpy.app.handlers import persistent
import math

def soft_limit(t:float, soft:float)->float:
    split = 1.0 - soft
    soft_fade = split + soft * (1.0 - math.exp(-(t - split)/soft))
    return soft_fade if t > split else t

def soft_ik(soft:float, dist:float, reset_length:float)->float:
    t = dist / reset_length
    return soft_limit(t, soft)*reset_length if soft > 0 else dist

def auto_pole_arm(auto:float, is_right_side:bool, dist:float, reset_length:float, ik_vec:Matrix, side_vec:Matrix, back_vec:Matrix, up_vec:Matrix, reset_vec:Matrix)->float:
    d = dist/reset_length
    cd = min(1.0, d)

    side_factor = dot(ik_vec, side_vec, False) 
    cross_factor = max(0, -side_factor)
    side_factor = max(0, side_factor)

    back_factor = dot(ik_vec, back_vec, False)
    front_factor = max(0,- back_factor)
    back_factor = max(0, back_factor)

    up_factor = dot(ik_vec, up_vec, False)
    down_factor = max(0, -up_factor)
    up_factor = max(0, up_factor)
    
    side_d = 0.35*smoother(math.sqrt(maprange(d, 0.65, 1.1, 1.0, 0)))
    cross_d = maprange(cd, 0.0, 1.0, 0.5, 0.75)
    front_d = maprange(cd, 0.0, 1.0, 0.0, 0.25)
    back_d = 0.35
    up_d = maprange(cd, 0.2, 1.0, 0.5, 0.25)
    down_d = 0.4*math.sqrt(maprange(cd, 0.6, 1.0, 1.0, 0))-0.05

    reset_factor = maprange(dot(ik_vec, reset_vec), 0.9, 1, 1, 0)

    f = -math.pi
    if is_right_side:
        f = -f

    return auto*f*reset_factor*(side_d*side_factor - front_d*front_factor - cross_d*cross_factor + up_d*up_factor - back_d*back_factor - down_d*down_factor)

def maprange01(val:float, in_min:float, in_max:float, clamp:bool = True)->float:
    if clamp:
        val = max(min(val, in_max), in_min)
    return (val - in_min) / (in_max - in_min)

def maprange(val:float, in_min:float, in_max:float, out_min:float, out_max:float, clamp:bool = True)->float:
    if clamp:
        val = max(min(val, in_max), in_min)

    return out_min + (val - in_min) * (out_max - out_min) / (in_max - in_min)

def smooth(x:float)->float:
    x2 = x * x
    return x2 * (3 - 2 * x)

def smoother(x:float)->float:
    x2 = x * x
    x3 = x * x2
    return 6*x2*x3 - 15*x2*x2 + 10*x3

def point_on_curve(reset_length:float, d1:float, d2:float, d3:float, d4:float, segment:int)->float:
    """
    计算某一点在曲线某一段上的 influence 值。
    
    参数:
        reset_length: 从曲线起点到该点的累积长度
        d1, d2, d3, d4: 曲线各段的长度
        segment: 要计算 influence 的段索引 (0, 1, 2, 3)
    返回:
        0.0 - 1.0 之间的值，表示该段的 influence
    """
    distances = [d1, d2, d3, d4]
    
    if segment < 0 or segment >= len(distances) or distances[segment] == 0:
        return 0.0
    
    # 计算该段的起始和结束位置
    start = sum(distances[:segment])
    end = start + distances[segment]
    
    if reset_length <= start:
        return 0.0
    elif reset_length >= end:
        return 1.0
    else:
        return (reset_length - start) / distances[segment]

def dot(mat1:Matrix, mat2:Matrix, clamp:bool = True)->float:
    v1 = mat1 @ Vector((0,1,0,0))
    v2 = mat2 @ Vector((0,1,0,0))

    if v1.length == 0 or v2.length == 0:
        return 0.0

    v1 = v1.normalized()
    v2 = v2.normalized()

    d = v1.dot(v2)
    if clamp:
        d = max(0.0, d)

    return d

def dot_mix(vx:float, vy:float, vz:float, mat:Matrix, clamp:bool = True)->float:
    v1 = Vector((vx, vy, vz))
    v2 = mat @ Vector((0,1,0,0))

    if v1.length == 0 or v2.length == 0:
        return 0.0

    v1 = v1.normalized()
    v2 = v2.normalized()

    d = v1.dot(v2)
    if clamp:
        d = max(0.0, d)

    return d

fun = {
    "smooth": smooth,
    "smoother": smoother,
    "dot": dot,
    "dot_mix": dot_mix,
    "soft_limit": soft_limit,
    "soft_ik": soft_ik,
    "auto_pole_arm": auto_pole_arm,
    "maprange": maprange,
    "maprange01": maprange01,
    "point_on_curve": point_on_curve
}

@persistent
def register_driver_funcs(dummy):
    for func_name, func in fun.items():
        bpy.app.driver_namespace[func_name] = func

def register():
    bpy.app.handlers.load_post.append(register_driver_funcs)
    register_driver_funcs(None)

def unregister():
    bpy.app.handlers.load_post.remove(register_driver_funcs)
    for func_name in fun:
        bpy.app.driver_namespace.pop(func_name, None)
