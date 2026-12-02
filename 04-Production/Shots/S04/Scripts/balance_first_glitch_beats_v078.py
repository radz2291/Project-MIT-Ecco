"""Match the second cement-hit flash to the first using opacity only."""
import json
import os
from pathlib import Path
from time import perf_counter

import bpy

baseline = Path(bpy.data.filepath)
assert baseline.name == "S04_original_first_glitch_v077.blend"
shot = baseline.parent.parent
target = baseline.with_name("S04_balanced_first_glitch_beats_v078.blend")
cache = shot / "Cache/Balanced_first_glitch_beats_v078"
old_cache = shot / "Cache/Original_first_glitch_v077"
assert not target.exists()
cache.mkdir(exist_ok=True)

# The dip holds through frame 86. The second flash comes in at 87 and
# returns to the original gain before the remainder of the decay.
profile = {1: 2.55, 86: 2.55, 87: 10.25, 88: 10.60, 89: 10.70,
           90: 7.20, 91: 4.60, 92: 2.55}
prefix = "STEEL-BOUND acquisition segment ("


def first_tiles(scene):
    return [obj for obj in scene.objects
            if obj.name.startswith(prefix) and not obj.name.endswith(".001")]


def gain_node(obj):
    tree = obj.active_material.node_tree
    link, = tree.nodes["Mix Shader"].inputs[0].links
    gain = link.from_node
    assert gain.operation == "MULTIPLY" and gain.use_clamp
    return gain


def sample(scene, tiles, frames):
    rows = {}
    for frame in frames:
        scene.frame_set(frame)
        active = []
        for obj in tiles:
            if obj.hide_render:
                continue
            gain = gain_node(obj)
            raw = gain.inputs[0].links[0].from_socket.default_value
            factor = gain.inputs[1]
            amount = (factor.links[0].from_node.node_tree.nodes["Tile opacity gain"]
                      .outputs[0].default_value if factor.is_linked else factor.default_value)
            active.append((obj.name, round(min(1.0, raw * amount), 6)))
        rows[frame] = active
    return rows


scene = bpy.context.scene
tiles = first_tiles(scene)
assert len(tiles) == 96
proof_frames = range(80, 106)
old_samples = sample(scene, tiles, proof_frames)

controller = bpy.data.node_groups.new("Cement glitch | second-flash opacity v078", "ShaderNodeTree")
controller.interface.new_socket(name="Gain", in_out="OUTPUT", socket_type="NodeSocketFloat")
output = controller.nodes.new("NodeGroupOutput")
value = controller.nodes.new("ShaderNodeValue")
value.name = "Tile opacity gain"
value.label = "Cement hit tile opacity"
value.location.x = -200
controller.links.new(value.outputs[0], output.inputs["Gain"])
for frame, amount in profile.items():
    value.outputs[0].default_value = amount
    value.outputs[0].keyframe_insert("default_value", frame=frame)
ad = controller.animation_data
for curve in ad.action.layers[0].strips[0].channelbag(ad.action_slot).fcurves:
    for point in curve.keyframe_points:
        point.interpolation = "LINEAR"

for tile in tiles:
    gain = gain_node(tile)
    socket = gain.inputs[1]
    assert not socket.is_linked and abs(socket.default_value - 2.55) < 1e-5
    tree = tile.active_material.node_tree
    node = tree.nodes.new("ShaderNodeGroup")
    node.node_tree = controller
    node.location = (gain.location.x - 220, gain.location.y - 160)
    tree.links.new(node.outputs["Gain"], socket)

scene.render.filepath = "//../Cache/Balanced_first_glitch_beats_v078/f"
scene.frame_set(87)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
bpy.ops.wm.open_mainfile(filepath=str(target), use_scripts=False)
scene = bpy.context.scene
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
new_samples = sample(scene, first_tiles(scene), proof_frames)
changed = set(range(87, 92))
for frame in proof_frames:
    assert [name for name, _ in old_samples[frame]] == [name for name, _ in new_samples[frame]]
    assert (old_samples[frame] != new_samples[frame]) == (frame in changed)


def mean(rows):
    return sum(value for _, value in rows) / len(rows)


first = mean(new_samples[82])
before = mean(old_samples[87])
second = mean(new_samples[87])
assert 0.88 <= second / first <= 1.0 and second > before
assert mean(new_samples[86]) < second * .35
assert "Internal fluid visibility volume" not in scene.objects
assert "Stationary organic fluid-filled channel volume" in scene.objects

scene.frame_set(87)
bpy.ops.render.render()
times = {}
for frame in (87, 91, 88, 89, 90):
    scene.frame_set(frame)
    scene.render.filepath = str(cache / f"f{frame:04}.png")
    for _ in range(2):
        started = perf_counter()
        bpy.ops.render.render(write_still=True)
        elapsed = perf_counter() - started
        if elapsed < 5:
            break
    assert elapsed < 5, (frame, elapsed)
    times[frame] = elapsed

for frame in set(range(1, 433)) - changed:
    name = f"f{frame:04}.png"
    destination = cache / name
    if not destination.exists():
        os.link(old_cache / name, destination)
(cache / "render-times.json").write_text(json.dumps({
    "changed_frames": sorted(changed), "mean_active_tile_opacity": {
        "first_peak": first, "second_peak_previous": before, "second_peak": second,
    }, "render_seconds": times,
}, indent=2))
