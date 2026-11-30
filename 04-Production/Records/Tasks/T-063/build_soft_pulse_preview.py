"""Author an isolated softer one-excitation preset of the linked V005 fixture."""
import json
import sys
import time
from pathlib import Path
import bpy

source = Path(bpy.data.filepath)
stronger = "--stronger" in sys.argv
lift_mm = 1.45 if stronger else .85
out = source.parent / ("Soft-pulse-stronger" if stronger else "Soft-pulse")
out.mkdir(exist_ok=True)
fixture = out / "SensorFace_soft_pulse.blend"
if fixture.exists():
    raise FileExistsError(fixture)
root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root / "Shared/Assets/Effects/Waveform/Scripts"))
from pulse_asset_api import set_input, arrival_readouts
scene = bpy.context.scene
cap = scene.objects["Sensor face | review"]
for key,value in {"Flex start frame":10., "Duration frames":41., "Visual frequency Hz":2.8,
                  "Ripple width mm":9., "Ring spacing mm":11., "Rebound strength":.32,
                  "Lift mm":lift_mm}.items():
    set_input(cap.modifiers[0],key,value)
event = scene.objects["Linked exchange"]
set_input(event.modifiers[0],"Start frame",8.)
patch = next(obj for obj in scene.objects if obj.name.startswith("Local sector"))
for curve in patch.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
    for key in curve.keyframe_points:
        key.co.x -= 11
    curve.update()
scene.frame_set(1)
scene.render.filepath=str(out/"frames/f")
bpy.ops.wm.save_as_mainfile(filepath=str(fixture),relative_remap=True)
bpy.ops.wm.open_mainfile(filepath=str(fixture))
scene=bpy.context.scene
scene.frame_set(15)
cap=scene.objects["Sensor face | review"].evaluated_get(bpy.context.evaluated_depsgraph_get())
assert max(abs(v.co.z) for v in cap.data.vertices)>.0001
print("Waveform timing:",arrival_readouts(scene.objects["Linked exchange"]))
scene.render.resolution_percentage=1
bpy.ops.render.render()
scene.render.resolution_percentage=100
frames=out/"frames"
frames.mkdir(exist_ok=True)
times={}
for f in [15,24,40]+[i for i in range(1,76) if i not in (15,24,40)]:
    scene.frame_set(f)
    scene.render.filepath=str(frames/f"f{f:04d}.png")
    start=time.perf_counter()
    bpy.ops.render.render(write_still=True)
    times[f]=time.perf_counter()-start
    assert times[f]<5,(f,times[f])
(out/"timings.json").write_text(json.dumps(times,indent=2))

