"""Restore the v032 base line radius while retaining the v037 bend treatment."""
from pathlib import Path
import sys
import bpy

source = Path(bpy.data.filepath)
assert source.name == "S01-S02_soft-bend_v037.blend"
target = source.with_name("S01-S02_original-thickness_v038.blend")
assert not target.exists()
sys.path.insert(0, str(source.parents[3] / "Shared/Assets/Effects/Waveform/Scripts"))
from pulse_asset_api import get_input, set_input

names = [f"WF sequence event {index}" for index in range(1, 7)]
radius = "Radius multiplier"
axis_keys = ("Route axis", "Up axis", "Transverse axis")
bpy.ops.wm.open_mainfile(filepath=str(source.with_name("S01-S02_sensor-exchange_v032.blend")))
original_radii = {
    name: get_input(bpy.context.scene.objects[name].modifiers[0], radius)
    for name in names
}
bpy.ops.wm.open_mainfile(filepath=str(source))
scene = bpy.context.scene
axes = {}
for name in names:
    pulse, bend = scene.objects[name].modifiers
    axes[name] = tuple(tuple(get_input(pulse, key)) for key in axis_keys)
    set_input(pulse, radius, original_radii[name])

scene.render.filepath = "//../Cache/v038-original-thickness/S02_"
bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
bpy.ops.wm.open_mainfile(filepath=str(target))
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
for name in names:
    pulse, bend = bpy.context.scene.objects[name].modifiers
    assert get_input(pulse, radius) == original_radii[name] == 1.0
    assert abs(get_input(bend, "Bend radius scale") - 1.3) < 1e-6
    assert tuple(tuple(get_input(pulse, key)) for key in axis_keys) == axes[name]
print("Verified all six exchanges", flush=True)
