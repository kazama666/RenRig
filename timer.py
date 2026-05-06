# not used in current version

import bpy
from .event import EventMan as evt
import time
from bpy.app.handlers import persistent
 
_timer_registered = False
_last_time = 0.0

def _timer_callback():
    global _last_time
    context = bpy.context
    
    # If the timer was disabled or scene is no longer valid, stop the timer
    if not hasattr(context, "scene") or not hasattr(context.scene, "ren_rig_timer") or not context.scene.ren_rig_timer.enabled:
        global _timer_registered
        _timer_registered = False
        return None 
        
    fps = context.scene.ren_rig_timer.fps
    interval = 1.0 / fps

    now = time.perf_counter()
    delta_time = now - _last_time
    if delta_time >= interval:
        evt.trigger('ontimer', {'context': context, 'delta_time': delta_time})
        _last_time = now
        
    # Check again very frequently to maintain accuracy, or just return interval
    # Returning a small value like 0.01 makes the checking frequent, but returning interval lets blender handle it
    return interval 
 
def timer_switch(self, context):
    global _timer_registered, _last_time
    is_enable = self.enabled
    
    if is_enable and not _timer_registered:
        evt.trigger('timer_start', context)
        _last_time = time.perf_counter()
        bpy.app.timers.register(_timer_callback)
        _timer_registered = True
        print("timer on")
    elif not is_enable and _timer_registered:
        evt.trigger('timer_stop', context)
        if bpy.app.timers.is_registered(_timer_callback):
            bpy.app.timers.unregister(_timer_callback)
        _timer_registered = False
        print("timer off")
 
class TimerProperties(bpy.types.PropertyGroup):
    fps: bpy.props.IntProperty(name="FPS", default=30, min=1, max=60) # type: ignore
    enabled: bpy.props.BoolProperty(name="Enable Timer", default=False, update=timer_switch) # type: ignore
 
@persistent  
def on_file_loaded(scene):
    global _timer_registered
    
    if hasattr(bpy.context, "scene") and hasattr(bpy.context.scene, "ren_rig_timer"):
        if bpy.context.scene.ren_rig_timer.enabled:
            if not _timer_registered:
                evt.trigger('timer_start', bpy.context)
                global _last_time
                _last_time = time.perf_counter()
                bpy.app.timers.register(_timer_callback)
                _timer_registered = True
        else:
            if _timer_registered and bpy.app.timers.is_registered(_timer_callback):
                bpy.app.timers.unregister(_timer_callback)
            _timer_registered = False
    
def register():
    bpy.utils.register_class(TimerProperties)
    bpy.app.handlers.load_post.append(on_file_loaded)
    bpy.types.Scene.ren_rig_timer = bpy.props.PointerProperty(type=TimerProperties)
 
def unregister():
    global _timer_registered
 
    if _timer_registered and bpy.app.timers.is_registered(_timer_callback):
        bpy.app.timers.unregister(_timer_callback)
    _timer_registered = False
    
    bpy.utils.unregister_class(TimerProperties)
    
    if on_file_loaded in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(on_file_loaded)
 
    del bpy.types.Scene.ren_rig_timer