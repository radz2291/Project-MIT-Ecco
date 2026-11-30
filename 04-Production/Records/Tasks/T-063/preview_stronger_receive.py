from pathlib import Path
import bpy, sys, time, json

root=Path(__file__).resolve().parents[3]
source=Path(bpy.data.filepath)
out=source.parent/"Stronger"
fixture=out/"SensorFace_send_receive_stronger.blend"
if fixture.exists(): raise FileExistsError(fixture)
out.mkdir(exist_ok=True)
sys.path.insert(0,str(root/"Shared/Assets/Effects/Waveform/Scripts"))
from pulse_asset_api import get_input,set_input
def modifier():
    return bpy.context.scene.objects["Sensor face | review"].modifiers["Echo received | pressure response"]
def displacement(frame):
    bpy.context.scene.frame_set(frame)
    return bpy.context.scene.objects["Sensor face | review"].evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices[0].co.z
arrival=int(get_input(modifier(),"Echo arrival frame"))
before={f:displacement(f) for f in (18,arrival,arrival+2,arrival+6,75)}
old=get_input(modifier(),"Receive depth mm")
set_input(modifier(),"Receive depth mm",2.65)
frames=out/"frames";frames.mkdir(exist_ok=True)
s=bpy.context.scene;s.frame_set(1);s.render.filepath=str(frames/"f")
bpy.ops.wm.save_as_mainfile(filepath=str(fixture),relative_remap=True)
bpy.ops.wm.open_mainfile(filepath=str(fixture))
s=bpy.context.scene
for f,z in before.items():
    expected=z*2.65/old if f>arrival else z
    assert abs(displacement(f)-expected)<1e-7
s.render.resolution_percentage=1;bpy.ops.render.render();s.render.resolution_percentage=100
times={}
for f in [arrival+2,18,48]+[i for i in range(1,76) if i not in (arrival+2,18,48)]:
    s.frame_set(f);s.render.filepath=str(frames/f"f{f:04d}.png")
    start=time.perf_counter();bpy.ops.render.render(write_still=True);times[f]=time.perf_counter()-start
    assert times[f]<5,(f,times[f])
(out/"verification.json").write_text(json.dumps(dict(old_depth_mm=old,new_depth_mm=2.65,arrival_frame=arrival,peak_seconds=max(times.values())),indent=2))
