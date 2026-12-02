"""Restore the native v067 cement-hit visibility gates and opacity timing on v076."""
import json
import os
import sys
from pathlib import Path
from time import perf_counter

import bpy

baseline = Path(bpy.data.filepath)
assert baseline.name == "S04_clear_gap_first_glitch_v076.blend"
shot = baseline.parent.parent
reference = baseline.with_name("S04_original_glitch_style_v067.blend")
target = baseline.with_name("S04_original_first_glitch_v077.blend")
cache = shot / "Cache/Original_first_glitch_v077"
old_cache = shot / "Cache/P03_continuity_v076"
assert not target.exists() or "--refresh-working-preview" in sys.argv
cache.mkdir(exist_ok=True)

prefixes = ("STEEL-BOUND acquisition segment (", "STEEL-ATTACHED resonance band ",
            "STEEL THICKNESS response ")
gates = ("hide_render", "hide_viewport")


def open_scene(path):
    bpy.ops.wm.open_mainfile(filepath=str(path), use_scripts=False)
    return bpy.context.scene


def first_hit(scene):
    return {o.name: o for o in scene.objects
            if o.name.startswith(prefixes) and not o.name.endswith(".001")}


def action_curves(owner):
    data = owner.animation_data
    return data.action.layers[0].strips[0].channelbag(data.action_slot).fcurves


def opacity(obj):
    return obj.active_material.node_tree.nodes["Mix Shader"].inputs[0]


def effective_opacity(obj):
    if obj.hide_render:
        return 0.0
    socket = opacity(obj)
    if not socket.is_linked:
        return socket.default_value
    link = socket.links[0]
    if link.from_node.type == "MATH":
        # Read the original envelope before the established tile contrast gain.
        return link.from_node.inputs[0].links[0].from_socket.default_value
    return link.from_socket.default_value


def snapshot(scene, objects):
    samples = {}
    for frame in range(scene.frame_start, scene.frame_end + 1):
        scene.frame_set(frame)
        samples[frame] = [round(effective_opacity(obj), 6) for obj in objects]
    return samples


scene = bpy.context.scene
objects = first_hit(scene)
names = tuple(objects)
baseline_samples = snapshot(scene, objects.values())
scene = open_scene(reference)
original = first_hit(scene)
assert set(original) == set(names) and len(original) == 144
reference_samples = snapshot(scene, [original[n] for n in names])
gate_keys = {}
for name, obj in original.items():
    gate_keys[name] = {}
    for curve in action_curves(obj):
        if curve.data_path in gates:
            assert all(p.interpolation == "CONSTANT" for p in curve.keyframe_points)
            gate_keys[name][curve.data_path] = [tuple(p.co) for p in curve.keyframe_points]
    assert set(gate_keys[name]) == set(gates)

scene = open_scene(baseline)
objects = first_hit(scene)
restored_trees = set()
for name, obj in objects.items():
    for curve in action_curves(obj):
        if curve.data_path not in gates:
            continue
        coords = gate_keys[name][curve.data_path]
        curve.keyframe_points.clear()
        curve.keyframe_points.add(len(coords))
        for point, coord in zip(curve.keyframe_points, coords):
            point.co = coord
            point.interpolation = "CONSTANT"
        curve.update()
    tree = obj.active_material.node_tree
    if tree in restored_trees:
        continue
    restored_trees.add(tree)
    socket = opacity(obj)
    destination = socket.path_from_id("default_value")
    if not any(c.data_path == destination for c in tree.animation_data.drivers):
        original_input, = (n for n in tree.nodes if n.label == "Original tile timing")
        original_path = original_input.outputs[0].path_from_id("default_value")
        driver, = (c for c in tree.animation_data.drivers if c.data_path == original_path)
        driver.data_path = destination
    if socket.is_linked:
        link = socket.links[0]
        node = link.from_node
        assert node.label == "First hit | v067 recorded pattern"
        action = action_curves(tree)
        control = node.outputs[0].path_from_id("default_value")
        for curve in list(action):
            if curve.data_path == control:
                action.remove(curve)
        tree.nodes.remove(node)

# Compare every rendered-frame opacity sample, including any later legacy visibility keys.
restored = snapshot(scene, objects.values())
assert restored == reference_samples
changed = [frame for frame in restored if restored[frame] != baseline_samples[frame]]
assert changed and min(changed) >= 80 and max(changed) <= 105, changed
# Reconnect the existing v070 tile gain without changing any original key times.
for obj in objects.values():
    if not obj.name.startswith(prefixes[0]):
        continue
    tree = obj.active_material.node_tree
    socket = opacity(obj)
    envelope, = (n for n in tree.nodes if n.label == "Original tile timing")
    gain, = (link.to_node for link in envelope.outputs[0].links
             if link.to_node.type == "MATH" and link.to_node.operation == "MULTIPLY")
    assert gain.use_clamp and abs(gain.inputs[1].default_value - 2.55) < 1e-5
    driver, = (c for c in tree.animation_data.drivers
               if c.data_path == socket.path_from_id("default_value"))
    driver.data_path = envelope.outputs[0].path_from_id("default_value")
    tree.links.new(gain.outputs[0], socket)

scene.frame_set(82)
scene.render.filepath = "//../Cache/Original_first_glitch_v077/f"
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
scene = open_scene(target)
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
assert "Internal fluid visibility volume" not in scene.objects
assert "Stationary organic fluid-filled channel volume" in scene.objects
assert snapshot(scene, first_hit(scene).values()) == reference_samples

scene.frame_set(82)
bpy.ops.render.render()
times = {}
# Render through the cut boundaries so the entire response is visually reviewable.
window = range(80, 106)
for frame in dict.fromkeys((82, 85, 87, 99, *window)):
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
for frame in set(range(1, 433)) - set(window):
    name = f"f{frame:04}.png"
    if not (cache / name).exists():
        os.link(old_cache / name, cache / name)
(cache / "render-times.json").write_text(json.dumps({
    "reference": reference.name, "changed_visibility_weighted_opacity_frames": changed,
    "matched_native_samples": 432 * len(objects), "render_seconds": times,
}, indent=2))
