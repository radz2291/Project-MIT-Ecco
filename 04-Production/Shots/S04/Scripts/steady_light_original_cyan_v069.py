"""Restore the authored cyan and keep the first grazing softbox continuously on."""
from pathlib import Path
from time import perf_counter
import json

import bpy

source = Path(bpy.data.filepath)
shot = source.parent.parent
cache = shot / "Cache/P01-P04_glitch_v069"
target = shot / "Scenes/S04_steady_light_original_cyan_v069.blend"
cache.mkdir(exist_ok=True)
scene = bpy.context.scene
lamp_name = "Cement hit - matched grazing softbox"
if source != target:
    assert source.name == "S04_glitch_visibility_v068.blend" and not target.exists()
    light = scene.objects[lamp_name]
    light.data.animation_data_clear()
    light.data.energy = 1.3
    tiles = [o for o in scene.objects if o.name.startswith("STEEL-BOUND acquisition segment (")]
    assert len(tiles) == 192
    for tile in tiles:
        tree = tile.active_material.node_tree
        color = tree.nodes["Emission"].inputs["Color"]
        override = color.links[0].from_node
        assert override.type == "RGB"
        tree.nodes.remove(override)
        assert not color.is_linked
    scene.render.filepath = "//../Cache/P01-P04_glitch_v069/f"
    bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target))
    scene = bpy.context.scene
lamp = scene.objects[lamp_name]
assert not lamp.animation_data and not lamp.data.animation_data
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
scene.frame_set(82)
bpy.ops.render.render()
times = {}
for f in dict.fromkeys((82, 201, 313, *range(1, 433))):
    scene.frame_set(f)
    assert abs(lamp.data.energy - 1.3) < 1e-6 and not lamp.hide_render
    scene.render.filepath = str(cache / f"f{f:04}.png")
    for attempt in range(2):
        start = perf_counter()
        bpy.ops.render.render(write_still=True)
        seconds = perf_counter() - start
        if seconds < 5:
            break
    assert seconds < 5, (f, seconds)
    times[f] = seconds
(cache / "render-times.json").write_text(json.dumps(times))
