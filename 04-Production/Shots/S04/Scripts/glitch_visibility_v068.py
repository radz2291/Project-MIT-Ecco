"""Match shot lighting and improve tile separation for both casing acquisitions."""
import json
import os
from pathlib import Path
from time import perf_counter

import bpy

scene = bpy.context.scene
source = Path(bpy.data.filepath)
shot = source.parent.parent
target = shot / "Scenes/S04_glitch_visibility_v068.blend"
cache = shot / "Cache/P01-P04_glitch_v068"
cache.mkdir(exist_ok=True)
if source != target:
    assert source.name == "S04_original_glitch_style_v067.blend" and not target.exists()
    scene.frame_set(82)
    grazing = scene.objects["Wear grazing softbox"]
    light = grazing.copy()
    light.data = grazing.data.copy()
    light.name = "Cement hit - matched grazing softbox"
    grazing.users_collection[0].objects.link(light)
    light.animation_data_clear()
    light.data.animation_data_clear()
    light.location.x += 1.18
    for frame, power in [(1, 0), (38, 0), (62, 1.3), (106, 1.3), (130, 0)]:
        light.data.energy = power
        light.data.keyframe_insert("energy", frame=frame)
    tiles = [o for o in scene.objects if o.name.startswith("STEEL-BOUND acquisition segment (")]
    assert len(tiles) == 192
    for obj in tiles:
        tree = obj.active_material.node_tree
        mix = tree.nodes["Mix Shader"]
        # Keep the authored, animated opacity socket as the envelope source.
        # Move its animation to a value node and let a clamped gain set the crest.
        opacity = mix.inputs[0]
        envelope = tree.nodes.new("ShaderNodeValue")
        envelope.label = "Original tile timing"
        envelope.outputs[0].default_value = opacity.default_value
        action = tree.animation_data.action
        curves = list(tree.animation_data.drivers)
        if action:
            curves.extend(action.layers[0].strips[0].channelbag(tree.animation_data.action_slot).fcurves)
        for curve in curves:
            if curve.data_path == opacity.path_from_id("default_value"):
                curve.data_path = envelope.outputs[0].path_from_id("default_value")
        gain = tree.nodes.new("ShaderNodeMath")
        gain.operation = "MULTIPLY"
        gain.use_clamp = True
        gain.inputs[1].default_value = 2.55
        tree.links.new(envelope.outputs[0], gain.inputs[0])
        tree.links.new(gain.outputs[0], opacity)
        # Tint the existing emission in both hits with the same saturated blue-cyan.
        # This retains colour separation even where the steel reads pale silver.
        tint = tree.nodes.new("ShaderNodeRGB")
        tint.outputs[0].default_value = (0.009, 0.49, 1.16, 1)
        tree.links.new(tint.outputs[0], tree.nodes["Emission"].inputs["Color"])
    scene.frame_set(82)
    scene.render.filepath = "//../Cache/P01-P04_glitch_v068/f"
    bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target))
    scene = bpy.context.scene
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
def render(frame):
    scene.frame_set(frame)
    scene.render.filepath = str(cache / f"f{frame:04}.png")
    start = perf_counter()
    bpy.ops.render.render(write_still=True)
    return perf_counter() - start
scene.frame_set(201)
bpy.ops.render.render()
changed = set(range(39, 130)) | set(range(193, 253))
times = {}
for f in dict.fromkeys((82, 201, 215, *sorted(changed))):
    elapsed = render(f)
    if elapsed >= 5:
        elapsed = render(f)
    assert elapsed < 5, (f, elapsed)
    times[f] = elapsed
for f in set(range(1, 433)) - changed:
    name = f"f{f:04}.png"
    if not (cache / name).exists():
        os.link(shot / "Cache/P01-P04_glitch_v067" / name, cache / name)
(cache / "render-times.json").write_text(json.dumps(times))

