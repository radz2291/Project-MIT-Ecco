"""Render and verify a shot-local lift override on the V001 or V005 fixture."""
import bpy
import json
import sys
import time
from pathlib import Path

source = Path(bpy.data.filepath)
soft_v1 = source.name == "SensorFace_exchange_v001.blend"
half_lift = "--half-lift" in sys.argv
control, baseline, ratio = ("Peak scale m", .0035, .50 if half_lift else .60) if soft_v1 else ("Lift mm", .72, 2.)
out = source.parent / (f"Soft-{ratio:.0%}".replace("%", "pct") if soft_v1 else "Lift-2x")
out.mkdir(exist_ok=True)
fixture = out / ("SensorFace_soft_v001.blend" if soft_v1 else "SensorFace_lift_1p44mm.blend")
if fixture.exists():
    raise FileExistsError(fixture)
root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root / "Shared/Assets/Effects/Waveform/Scripts"))
from pulse_asset_api import get_input, set_input

def face():
    return bpy.data.objects["Sensor face | review"]

def profile(frame):
    bpy.context.scene.frame_set(frame)
    obj = face().evaluated_get(bpy.context.evaluated_depsgraph_get())
    return [obj.data.vertices[i].co.z for i in range(1, len(obj.data.vertices), 96 if soft_v1 else 144)]

samples = {f: profile(f) for f in (13,18,24,28,35)}
master = Path(bpy.path.abspath(face().modifiers[0].node_group.library.filepath))
assert master.name == ("SensorFace_shared_v001.blend" if soft_v1 else "SensorFace_shared_v005.blend")
assert abs(get_input(face().modifiers[0], control) - baseline) < .00001
set_input(face().modifiers[0], control, baseline * ratio)
scene = bpy.context.scene
scene.frame_set(1)
scene.render.filepath = str(out / "frames/f")
bpy.ops.wm.save_as_mainfile(filepath=str(fixture), relative_remap=True)
bpy.ops.wm.open_mainfile(filepath=str(fixture))
assert Path(bpy.path.abspath(face().modifiers[0].node_group.library.filepath)).resolve() == master.resolve()
for f, original in samples.items():
    assert max(abs(y-ratio*x) for x,y in zip(original,profile(f))) < 1e-7
scene = bpy.context.scene
scene.render.resolution_percentage = 1
bpy.ops.render.render()
scene.render.resolution_percentage = 100
frames = out / "frames"
frames.mkdir(exist_ok=True)
times = {}
for f in [18,28,35]+[i for i in range(1,76) if i not in (18,28,35)]:
    scene.frame_set(f)
    scene.render.filepath = str(frames / f"f{f:04d}.png")
    start = time.perf_counter()
    bpy.ops.render.render(write_still=True)
    times[f] = time.perf_counter()-start
    assert times[f]<5,(f,times[f])
(out/"lift-verification.json").write_text(json.dumps(dict(master=master.name, lift_mm=baseline*ratio*(1000 if soft_v1 else 1), baseline_mm=baseline*(1000 if soft_v1 else 1), verified_frames=list(samples), max_seconds=max(times.values())),indent=2))


