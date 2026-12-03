"""Stage the opening measurement grid and texture in the Scene 6 shot."""

from hashlib import sha256
import json
from math import atan2, degrees
from pathlib import Path

import bpy


START = 49
GRID_COMPLETE = 98
TEXTURE_START = 101
TEXTURE_COMPLETE = 129
GUIDE = "A guide color"
SEAM = "A seam"
RAIL = "S06 | Visible longitudinal contours"
TEXTURES = ("A | indexed reconstruction samples", "A | reconstructed wall beginning to open")


def curve_for(block, path):
    animation = block.animation_data
    if animation and animation.action:
        strip = animation.action.layers[0].strips[0]
        return strip.channelbag(animation.action_slot).fcurves.find(path)
    return None


def key_socket(socket, stops):
    tree = socket.id_data
    old_curve = curve_for(tree, socket.path_from_id("default_value"))
    if old_curve:
        old_curve.keyframe_points.clear()
    for frame, value in stops:
        socket.default_value = value
        socket.keyframe_insert("default_value", frame=frame)


def add_fade(material):
    tree = material.node_tree
    output = next(node for node in tree.nodes if node.type == "OUTPUT_MATERIAL" and node.is_active_output)
    surface = output.inputs["Surface"]
    previous = surface.links[0].from_socket
    fade = tree.nodes.new("ShaderNodeMixShader")
    fade.label = "Opening measurement fade"
    fade.location = output.location.copy()
    output.location.x += 230
    clear = tree.nodes.new("ShaderNodeBsdfTransparent")
    clear.location = (fade.location.x - 210, fade.location.y + 120)
    tree.links.new(clear.outputs[0], fade.inputs[1])
    tree.links.new(previous, fade.inputs[2])
    tree.links.new(fade.outputs[0], surface)
    return fade.inputs[0]


def open_visibility(obj, end=None):
    for name in ("hide_render", "hide_viewport"):
        curve = curve_for(obj, name)
        for key in reversed(curve.keyframe_points):
            if key.co.y == 0 or (end is not None and key.co.x > START):
                curve.keyframe_points.remove(key, fast=True)
        setattr(obj, name, False)
        obj.keyframe_insert(name, frame=START - 1)
        if end is not None:
            setattr(obj, name, True)
            obj.keyframe_insert(name, frame=end)
        curve.update()


def opacity(obj, stops):
    slot = obj.material_slots[0]
    material = slot.material.copy()
    material.name = f"S06 reveal | {obj.name}"
    animation = material.node_tree.animation_data
    animation.action = animation.action.copy()
    slot.link = "OBJECT"
    slot.material = material
    for modifier in obj.modifiers:
        if modifier.type == "NODES":
            material_node = next(node for node in modifier.node_group.nodes
                                 if node.bl_idname == "GeometryNodeSetMaterial")
            modifier.node_group = modifier.node_group.copy()
            modifier.node_group.nodes[material_node.name].inputs["Material"].default_value = material
    key_socket(add_fade(material), stops)


def fade_value(obj):
    tree = obj.material_slots[0].material.node_tree
    return next(node.inputs[0].default_value for node in tree.nodes
                if node.label == "Opening measurement fade")


def camera_state(scene):
    states = []
    for frame in range(scene.frame_start, scene.frame_end + 1):
        scene.frame_set(frame)
        camera = scene.camera.evaluated_get(bpy.context.evaluated_depsgraph_get())
        optics = camera.data
        states.append((tuple(tuple(row) for row in camera.matrix_world),
                       optics.lens, optics.shift_x, optics.shift_y))
    return states


source = Path(bpy.data.filepath)
assert source.name == "S06_clean_ground_edge_v023.blend"
shot = source.parents[1]
target = source.with_name("S06_eased_measurement_wrap_v024.blend")
assert not target.exists()
source_hash = sha256(source.read_bytes()).hexdigest()
assert source_hash == json.loads((shot / "Notes/v023-clean-ground-edge.json").read_text())["native_sha256"]
scene = bpy.context.scene
camera_before = camera_state(scene)
assert (scene.frame_start, scene.frame_end, scene.render.fps) == (1, 288, 24)

guide_materials = [bpy.data.materials[name] for name in (GUIDE, SEAM, RAIL)]
for material in guide_materials:
    assert material.library is None
    tree = material.node_tree
    axial = next(node for node in tree.nodes if node.type == "GROUP" and node.node_tree
                 and node.node_tree.name == "S06 | Axial measurement reveal")
    key_socket(axial.inputs["Height"], ((1, -1.25), (START, -1.25), (58, -1.02),
                                      (75, -.08), (91, 1.31), (GRID_COMPLETE, 1.43),
                                      (134, 1.43), (135, 100)))
    if material.name == RAIL:
        handoff = next(node for node in tree.nodes if node.label == "Hand off to existing unwrap contours")
        key_socket(handoff.inputs[0], ((1, 1), (104, 1), (122, 0)))

rings = {}
lines = {}
for obj in scene.objects:
    if obj.name.startswith(("A depth contour", "A visible end contour")):
        z = obj.data.splines[0].points[0].co.z
        arrival = START + round(30 * (z + 1.2) / 2.4)
        rings[obj.name] = (arrival, arrival + 18)
        open_visibility(obj)
        opacity(obj, ((arrival, 0), (arrival + 18, 1)))
    elif obj.name.startswith(("A length contour", "A opening edge", "A | upper-side", "A | lower-side")):
        rail = obj.name.startswith(("A | upper-side", "A | lower-side"))
        point = obj.data.splines[0].points[0].co
        angle = degrees(atan2(point.y, point.x))
        # The lower screen edge of the wrap leads; stagger the contours around the bore.
        angle_from_start = (-16 - angle) % 360
        arrival = 55 + round(27 * angle_from_start / 360)
        lines[obj.name] = (arrival, arrival + 15)
        open_visibility(obj, end=123 if rail else None)
        opacity(obj, ((arrival, 0), (arrival + 15, 1)))

for name in TEXTURES:
    obj = scene.objects[name]
    material = obj.data.materials[0]
    assert material.library is None
    open_visibility(obj)
    fade = add_fade(material)
    key_socket(fade, ((TEXTURE_START, 0), (TEXTURE_COMPLETE, 1)))

assert len(rings) == 26 and len(lines) == 13
assert max(end for _, end in (*rings.values(), *lines.values())) < TEXTURE_START
scene.frame_set(25)
scene.render.filepath = "//../Cache/v024/wrap-preview/S06_"
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(target), relative_remap=False, compress=True)
bpy.ops.wm.open_mainfile(filepath=str(target), use_scripts=False)
scene = bpy.context.scene
assert camera_state(scene) == camera_before
libraries = [library.filepath for library in bpy.data.libraries]
assert all(path.startswith("//") and Path(bpy.path.abspath(path)).is_file() for path in libraries)
for frame in (25, START, 60, 72, 85, GRID_COMPLETE, TEXTURE_START, 112, TEXTURE_COMPLETE):
    scene.frame_set(frame)
    for name, (start, end) in {**rings, **lines}.items():
        alpha = fade_value(scene.objects[name])
        assert alpha == 0 if frame <= start else alpha == 1 if frame >= end else 0 < alpha < 1
    for name in TEXTURES:
        alpha = fade_value(scene.objects[name])
        assert alpha == 0 if frame <= TEXTURE_START else alpha == 1 if frame >= TEXTURE_COMPLETE else 0 < alpha < 1

record = {
    "source": source.name, "source_sha256": source_hash,
    "native": target.name, "native_sha256": sha256(target.read_bytes()).hexdigest(),
    "edit_in": 25, "reveal_start": START, "grid_complete": GRID_COMPLETE,
    "texture_fade": [TEXTURE_START, TEXTURE_COMPLETE],
    "ring_fades": rings, "line_fades": lines, "camera_frames_matched": len(camera_before),
    "relative_libraries": libraries,
}
(shot / "Notes/v024-measurement-wrap.json").write_text(json.dumps(record, indent=2) + "\n")
