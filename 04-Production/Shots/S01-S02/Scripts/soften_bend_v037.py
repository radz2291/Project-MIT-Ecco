"""Restore each v034 basis and gently reduce the bend-specific line radius."""
import bpy
import sys
from pathlib import Path

source=Path(bpy.data.filepath)
assert source.name=="S01-S02_bend-weight_v036.blend"
target=source.with_name("S01-S02_soft-bend_v037.blend")
assert not target.exists()
shot=source.parent.parent
sys.path.insert(0,str(shot.parents[1]/"Shared/Assets/Effects/Waveform/Scripts"))
from pulse_asset_api import get_input,set_input

names=[f"WF sequence event {i}" for i in range(1,7)]
keys=("Route axis","Up axis","Transverse axis")
bpy.ops.wm.open_mainfile(filepath=str(source.with_name("S01-S02_wave-thickness_v034.blend")))
camera=bpy.context.scene.camera.name
axes={n:{k:tuple(get_input(bpy.context.scene.objects[n].modifiers[0],k)) for k in keys} for n in names}
bpy.ops.wm.open_mainfile(filepath=str(source))
for n in names:
    pulse,bend=bpy.context.scene.objects[n].modifiers
    assert abs(get_input(bend,"Bend radius scale")-1.6)<1e-6
    assert tuple(get_input(pulse,"Route axis"))==axes[n]["Route axis"]
    for k in ("Up axis","Transverse axis"):
        set_input(pulse,k,axes[n][k])
    set_input(bend,"Amplitude direction",axes[n]["Up axis"])
    set_input(bend,"Bend radius scale",1.3)
bpy.context.scene.render.filepath="//../Cache/v037-soft-bend/S02_"
bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
bpy.ops.wm.open_mainfile(filepath=str(target))
assert all(Path(bpy.path.abspath(l.filepath)).is_file() for l in bpy.data.libraries)
assert bpy.context.scene.camera.name==camera
for n in names:
    pulse,bend=bpy.context.scene.objects[n].modifiers
    assert all(tuple(get_input(pulse,k))==axes[n][k] for k in keys)
    assert tuple(get_input(bend,"Travel direction"))==axes[n]["Route axis"]
    assert tuple(get_input(bend,"Amplitude direction"))==axes[n]["Up axis"]
    assert abs(get_input(bend,"Bend radius scale")-1.3)<1e-6
    assert abs(get_input(pulse,"Radius multiplier")-1.45)<1e-6
print("VERIFIED six exchanges",flush=True)
