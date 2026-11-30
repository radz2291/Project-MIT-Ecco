"""Roll the S02 waveform about its existing propagation axis, using v034 as the baseline."""
import math
import sys
from pathlib import Path
import bpy
from mathutils import Quaternion, Vector

source = Path(bpy.data.filepath)
assert source.name == "S01-S02_wave-thickness_v034.blend"
target = source.with_name("S01-S02_wave-roll-study_v035.blend")
assert not target.exists()
sys.path.insert(0,str(source.parents[3]/"Shared/Assets/Effects/Waveform/Scripts"))
from pulse_asset_api import get_input,set_input

scene = bpy.context.scene
camera = scene.camera.name
original = {}
for index in range(1,7):
    obj = scene.objects[f"WF sequence event {index}"]
    mod = obj.modifiers[0]
    axis = Vector(get_input(mod,"Route axis")).normalized()
    rot = Quaternion(axis,math.radians(8))
    original[obj.name] = {key:tuple(get_input(mod,key)) for key in ("Route axis","Transverse axis","Up axis")}
    for key in ("Transverse axis","Up axis"):
        set_input(mod,key,tuple(rot @ Vector(original[obj.name][key])))
scene.render.filepath="//../Cache/v035-wave-roll/S02_"
bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
bpy.ops.wm.open_mainfile(filepath=str(target))
assert bpy.context.scene.camera.name == camera
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
for name, axes in original.items():
    mod = bpy.context.scene.objects[name].modifiers[0]
    assert tuple(get_input(mod,"Route axis")) == axes["Route axis"]
    assert abs(get_input(mod,"Radius multiplier") - 1.45) < 1e-6
    for key in ("Transverse axis","Up axis"):
        assert abs(math.degrees(Vector(axes[key]).angle(Vector(get_input(mod,key))))-8)<.001
print("VERIFIED",target,flush=True)
