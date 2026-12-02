"""Restore the v068 push-in and hold its established light through the transition."""
from pathlib import Path
import os
import bpy

source = Path(bpy.data.filepath)
shot = source.parent.parent
assert source.name == "S04_steady_light_original_cyan_v069.blend"
native = shot / "Scenes/S04_intro_light_hold_v070.blend"
cache = shot / "Cache/P01-P04_glitch_v070"
assert not native.exists()
cache.mkdir(exist_ok=True)
scene = bpy.context.scene
name = "Cement hit - matched grazing softbox"
light = scene.objects[name].data
for frame, power in [(1, 0), (38, 0), (62, 1.3)]:
    light.energy = power
    light.keyframe_insert("energy", frame=frame)
scene.frame_set(82)
scene.render.filepath = "//../Cache/P01-P04_glitch_v070/f"
bpy.ops.wm.save_as_mainfile(filepath=str(native), compress=True)
bpy.ops.wm.open_mainfile(filepath=str(native))
scene = bpy.context.scene
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
tiles = [o for o in scene.objects if o.name.startswith("STEEL-BOUND acquisition segment (")]
assert len(tiles) == 192
levels = []
for f in range(1, 433):
    scene.frame_set(f)
    value = scene.objects[name].data.energy
    if f < 62:
        levels.append(value)
        # v068 and v069 differ in tile hue only when the tiles are visible.
        for tile in tiles:
            if not tile.hide_render:
                nodes = tile.active_material.node_tree.nodes
                envelope = next(n for n in nodes if n.label == "Original tile timing")
                assert envelope.outputs[0].default_value == 0, (tile.name, f)
    else:
        assert abs(value - 1.3) < 1e-6 and not scene.objects[name].hide_render
bpy.ops.wm.open_mainfile(filepath=str(shot / "Scenes/S04_glitch_visibility_v068.blend"))
scene = bpy.context.scene
for f, level in enumerate(levels, 1):
    scene.frame_set(f)
    assert abs(scene.objects[name].data.energy - level) < 1e-6, f
for f in range(1, 433):
    previous = "v068" if f < 62 else "v069"
    filename = f"f{f:04}.png"
    os.link(shot / "Cache" / f"P01-P04_glitch_{previous}" / filename, cache / filename)
print("Verified original opening light and steady 1.3 W through frame 432.")
