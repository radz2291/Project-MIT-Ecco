"""Restore the v045 crest plane and remove the opening camera-shift discontinuity."""
import bpy
import json
import sys
from pathlib import Path
from mathutils import Vector

shot = Path(bpy.data.filepath).parent.parent
source = shot/"Scenes/S04_sensor-exchange_v050.blend"
assert Path(bpy.data.filepath) == source
target = shot/"Scenes/S04_wave-and-camera_v051.blend"
assert not target.exists()
sys.path.insert(0,str(shot.parents[1]/"Shared/Assets/Effects/Waveform/Scripts"))
from pulse_asset_api import get_input, set_input
fields = ["Supported | shared v021 waveform", "Reduced support | shared v021 waveform"]
frames = [73,82,98,103,185,194,210,220,232]
def wave_geometry():
    result = {}
    scene = bpy.context.scene
    for frame in frames:
        scene.frame_set(frame)
        for name in fields:
            obj = scene.objects[name].evaluated_get(bpy.context.evaluated_depsgraph_get())
            result[name,frame] = [v.co.copy() for v in obj.data.vertices]
    return result

bpy.ops.wm.open_mainfile(filepath=str(shot/"Scenes/S04_connected-decay_v045.blend"))
axes = {name:{key:tuple(get_input(bpy.context.scene.objects[name].modifiers[0],key))
              for key in ("Transverse axis","Up axis")} for name in fields}
approved_geometry = wave_geometry()
bpy.ops.wm.open_mainfile(filepath=str(source))
scene = bpy.context.scene
start_frame = scene.frame_current
for name in fields:
    for key,value in axes[name].items():
        set_input(scene.objects[name].modifiers[0],key,value)
lens = scene.camera.data
shifts = {}
for f in range(38,63):
    scene.frame_set(f)
    shifts[f] = lens.shift_y
for f in range(38,63):
    t = (f-38)/24
    w = 1-t*t*t*(10+t*(-15+6*t))
    lens.shift_y = shifts[min(f,52)] * w
    lens.keyframe_insert("shift_y",frame=f)
scene.frame_set(start_frame)
scene.render.filepath = "//../Cache/v051/S04_"
bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
bpy.ops.wm.open_mainfile(filepath=str(target))
assert all(Path(bpy.path.abspath(l.filepath)).is_file() for l in bpy.data.libraries)
geometry = wave_geometry()
errors = []
for k,vertices in geometry.items():
    assert len(vertices)==len(approved_geometry[k])
    errors.extend((a-b).length for a,b in zip(vertices,approved_geometry[k]))
assert max(errors)<1e-5,max(errors)
scene=bpy.context.scene
series=[]
for f in range(38,64):
    scene.frame_set(f)
    series.append(scene.camera.data.shift_y)
assert max(abs(a-b) for a,b in zip(series,series[1:]))<.004
assert len(bpy.data.objects["Active sensor diaphragm | port 3"].modifiers)==4
(shot/"Notes/v051-wave-camera-checks.json").write_text(json.dumps(dict(
    sampled_wave_frames=frames,max_local_vertex_difference_m=max(errors),
    original_shift_f52=shifts[52],original_shift_f53=shifts[53],
    new_shift_f38_to_f63=series),indent=2))
print("VERIFIED",max(errors),flush=True)
