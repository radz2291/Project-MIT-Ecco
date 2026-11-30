"""Match only the six S02 line-radius multipliers to the current S04 fields."""
from pathlib import Path
import sys
import bpy

root = Path.cwd() / "04-Production"
sys.path.insert(0, str(root / "Shared/Assets/Effects/Waveform/Scripts"))
from pulse_asset_api import get_input, set_input

source = Path(bpy.data.filepath)
assert source.name == "S01-S02_sensor-exchange_v032.blend"
target = source.with_name("S01-S02_wave-thickness_v034.blend")
assert not target.exists()
reference = root / "Shots/S04/Scenes/S04_stronger-sensor_v052.blend"
bpy.ops.wm.open_mainfile(filepath=str(reference))
radius = "Radius multiplier"
values = [get_input(o.modifiers[0], radius) for o in bpy.context.scene.objects if "shared v021 waveform" in o.name]
assert len(values) == 2 and abs(values[0]-values[1]) < 1e-6
bpy.ops.wm.open_mainfile(filepath=str(source))
scene = bpy.context.scene
camera = scene.camera.name
names = [f"WF sequence event {n}" for n in range(1,7)]
def angles(mod):
    return tuple(tuple(get_input(mod,k)) for k in ("Route axis","Transverse axis","Up axis"))
original = {}
for name in names:
    mod = scene.objects[name].modifiers[0]
    original[name] = angles(mod)
    assert abs(get_input(mod,radius)-1.) < 1e-6
    set_input(mod,radius,values[0])
scene.render.filepath = "//../Cache/v034/S02_"
bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
bpy.ops.wm.open_mainfile(filepath=str(target))
assert bpy.context.scene.camera.name == camera
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
for name in names:
    mod = bpy.context.scene.objects[name].modifiers[0]
    assert angles(mod) == original[name] and get_input(mod,radius) == values[0]
print("VERIFIED",camera,values,flush=True)
