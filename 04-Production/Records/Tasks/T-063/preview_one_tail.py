from pathlib import Path
import bpy
import sys
import time
import json

source = Path(bpy.data.filepath)
out = source.parent / "One-tail"
out.mkdir(exist_ok=True)
fixture = out / "SensorFace_one_tail.blend"
if fixture.exists():
    raise FileExistsError(fixture)
root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root / "Shared/Assets/Effects/Waveform/Scripts"))
from pulse_asset_api import set_input, get_input

def modifier():
    return bpy.context.scene.objects["Sensor face | review"].modifiers[0]

assert get_input(modifier(), "Tail cycles") == 2
set_input(modifier(), "Tail cycles", 1.)
s = bpy.context.scene
s.frame_set(1)
s.render.filepath = str(out / "frames/f")
bpy.ops.wm.save_as_mainfile(filepath=str(fixture), relative_remap=True)
bpy.ops.wm.open_mainfile(filepath=str(fixture))
s = bpy.context.scene
assert get_input(modifier(), "Tail cycles") == 1
assert abs(get_input(modifier(), "Peak scale m")-.00175)<1e-7
frames = out/"frames"
frames.mkdir(exist_ok=True)
s.render.resolution_percentage=1
bpy.ops.render.render()
s.render.resolution_percentage=100
times={}
for f in [18,29,35]+[f for f in range(1,76) if f not in (18,29,35)]:
    s.frame_set(f)
    s.render.filepath=str(frames/f"f{f:04d}.png")
    start=time.perf_counter()
    bpy.ops.render.render(write_still=True)
    times[f]=time.perf_counter()-start
    assert times[f]<5,(f,times[f])
(out/"timings.json").write_text(json.dumps(times, indent=2))
