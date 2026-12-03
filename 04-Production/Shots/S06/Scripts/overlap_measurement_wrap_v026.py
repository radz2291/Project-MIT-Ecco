"""Ease the longitudinal guides and overlap their build with the texture sweep."""

from hashlib import sha256
import json
from pathlib import Path

import bpy


TEXTURES = ("A | indexed reconstruction samples", "A | reconstructed wall beginning to open")
SWEEP_START, SWEEP_END = 72, 111
FEATHER = .32
LINE_FADE = 23


def socket_curve(socket):
    animation = socket.id_data.animation_data
    return animation.action.layers[0].strips[0].channelbag(animation.action_slot).fcurves.find(
        socket.path_from_id("default_value")
    )


def eased_transition(socket, start, end, final):
    """Use horizontal tangents and constant holds on each side of the fade."""
    curve = socket_curve(socket)
    assert len(curve.keyframe_points) == 2
    duration = end - start
    for key, frame, value in zip(curve.keyframe_points, (start, end), (0, final)):
        key.co = frame, value
        key.interpolation = "BEZIER"
        key.handle_left_type = "FREE"
        key.handle_right_type = "FREE"
        key.handle_left = frame - duration / 3, value
        key.handle_right = frame + duration / 3, value
    curve.extrapolation = "CONSTANT"
    curve.update()
    assert abs(curve.evaluate((start + end) / 2) - final / 2) < 1e-5
    return curve


def fade_socket(obj):
    tree = obj.material_slots[0].material.node_tree
    return next(node.inputs[0] for node in tree.nodes if node.label == "Opening measurement fade")


source = Path(bpy.data.filepath)
assert source.name == "S06_bottom_up_texture_wrap_v025.blend"
shot = source.parents[1]
target = source.with_name("S06_overlapping_measurement_wrap_v026.blend")
assert not target.exists()
previous = json.loads((shot / "Notes/v025-texture-sweep.json").read_text())
source_hash = sha256(source.read_bytes()).hexdigest()
assert source_hash == previous["native_sha256"]
original = json.loads((shot / "Notes/v024-measurement-wrap.json").read_text())
scene = bpy.context.scene

ring_samples = (52, 63, 75, 89, 105, 115)


def ring_state(scene):
    return {name: [socket_curve(fade_socket(scene.objects[name])).evaluate(frame) for frame in ring_samples]
            for name in original["ring_fades"]}


rings_before = ring_state(scene)
line_times = {}
line_curves = []
for name, (old_start, _) in original["line_fades"].items():
    # Preserve the existing circumferential order and let neighboring fades overlap.
    start = 54 + round((old_start - 55) * 26 / 24)
    end = start + LINE_FADE
    line_times[name] = [start, end]
    line_curves.append(eased_transition(fade_socket(scene.objects[name]), start, end, 1))

for name in TEXTURES:
    tree = scene.objects[name].material_slots[0].material.node_tree
    height = tree.nodes["Texture reveal height"].outputs[0]
    fade = next(node for node in tree.nodes if node.label == "Bottom-up texture sweep")
    feather = fade.inputs[0].links[0].from_node
    assert feather.type == "MAP_RANGE"
    feather.inputs["From Max"].default_value = FEATHER
    eased_transition(height, SWEEP_START, SWEEP_END, 1 + FEATHER)

line_mean_at_78 = sum(curve.evaluate(78) for curve in line_curves) / len(line_curves)
assert .4 < line_mean_at_78 < .75
assert max(end for _, end in line_times.values()) < SWEEP_END < previous["held_closed_through"]
assert ring_state(scene) == rings_before
scene.frame_set(25)
scene.render.filepath = "//../Cache/v026/wrap-preview/S06_"
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(target), relative_remap=False, compress=True)
bpy.ops.wm.open_mainfile(filepath=str(target), use_scripts=False)
scene = bpy.context.scene
assert ring_state(scene) == rings_before
for name, (start, end) in line_times.items():
    curve = socket_curve(fade_socket(scene.objects[name]))
    assert curve.evaluate(start) == 0 and curve.evaluate(end) == 1
for frame, complete in ((71, False), (78, False), (111, True), (117, True)):
    scene.frame_set(frame)
    wall = scene.objects[TEXTURES[1]]
    assert not any(key.value > 1e-6 for key in list(wall.data.shape_keys.key_blocks)[1:49])
    for name in TEXTURES:
        tree = scene.objects[name].material_slots[0].material.node_tree
        height = tree.nodes["Texture reveal height"].outputs[0].default_value
        if complete:
            assert abs(height - (1 + FEATHER)) < 1e-6
        elif frame == 71:
            assert height == 0
        else:
            assert 0 < height < FEATHER
libraries = [library.filepath for library in bpy.data.libraries]
assert all(path.startswith("//") and Path(bpy.path.abspath(path)).is_file() for path in libraries)

(shot / "Notes/v026-overlapping-wrap.json").write_text(json.dumps({
    "source": source.name, "source_sha256": source_hash,
    "native": target.name, "native_sha256": sha256(target.read_bytes()).hexdigest(),
    "ring_curves_preserved": len(rings_before), "line_fades": line_times,
    "average_line_opacity_at_78": line_mean_at_78, "texture_sweep": [SWEEP_START, SWEEP_END],
    "texture_feather_fraction": FEATHER, "unwrap_held_closed_through": previous["held_closed_through"],
    "relative_libraries": libraries,
}, indent=2) + "\n")
