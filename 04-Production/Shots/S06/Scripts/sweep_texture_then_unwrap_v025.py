"""Sweep the reconstruction texture over the closed cylinder before opening it."""

from hashlib import sha256
import json
from pathlib import Path

import bpy


START = 49
GRID_COMPLETE = 89
SWEEP_START = 91
SWEEP_COMPLETE = 114
UNWRAP_START = 117
REJOIN = 192
SOFT_EDGE = .24
WALL = "A | reconstructed wall beginning to open"
DOTS = "A | indexed reconstruction samples"
CASING = "Scene 6 | Cutaway steel casing"


def curves(block):
    animation = block.animation_data
    return animation.action.layers[0].strips[0].channelbag(animation.action_slot).fcurves


def socket_curve(socket):
    return curves(socket.id_data).find(socket.path_from_id("default_value"))


def key_socket(socket, stops):
    old = socket_curve(socket)
    if old:
        old.keyframe_points.clear()
    for frame, value in stops:
        socket.default_value = value
        socket.keyframe_insert("default_value", frame=frame)


def ease(t):
    return t * t * (3 - 2 * t)


def move_grid_keys(curve):
    for key in curve.keyframe_points:
        if START < key.co.x <= 98:
            key.co.x = START + (key.co.x - START) * (GRID_COMPLETE - START) / (98 - START)
    curve.update()


def sweep_texture(obj):
    mesh = obj.data
    depth = mesh.attributes.new("s06_closed_wrap_depth", "FLOAT", "POINT")
    depth.data.foreach_set("value", [min(1, max(0, (vertex.co.z + 1.2) / 2.4)) for vertex in mesh.vertices])
    tree = obj.material_slots[0].material.node_tree
    fade = next(node for node in tree.nodes if node.label == "Opening measurement fade")
    socket = fade.inputs[0]
    curves(tree).remove(socket_curve(socket))
    fade.label = "Bottom-up texture sweep"
    position = fade.location.copy()
    attr = tree.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = depth.name
    attr.location = (position.x - 620, position.y - 190)
    head = tree.nodes.new("ShaderNodeValue")
    head.name = "Texture reveal height"
    head.location = (position.x - 620, position.y + 95)
    delta = tree.nodes.new("ShaderNodeMath")
    delta.operation = "SUBTRACT"
    delta.location = (position.x - 410, position.y + 70)
    feather = tree.nodes.new("ShaderNodeMapRange")
    feather.interpolation_type = "SMOOTHERSTEP"
    feather.clamp = True
    feather.inputs["From Max"].default_value = SOFT_EDGE
    feather.location = (position.x - 220, position.y + 70)
    tree.links.new(head.outputs[0], delta.inputs[0])
    tree.links.new(attr.outputs["Fac"], delta.inputs[1])
    tree.links.new(delta.outputs[0], feather.inputs["Value"])
    tree.links.new(feather.outputs["Result"], socket)
    key_socket(head.outputs[0], ((SWEEP_START, 0), (SWEEP_COMPLETE, 1 + SOFT_EDGE)))


def opening_source_frame(frame):
    if frame <= UNWRAP_START:
        return 72.0
    t = (frame - UNWRAP_START) / (REJOIN - UNWRAP_START)
    return frame - (UNWRAP_START - 72) * (1 - ease(t))


def retime_curve(curve):
    frames = range(72, REJOIN)
    values = [curve.evaluate(opening_source_frame(frame)) for frame in frames]
    for key in reversed(curve.keyframe_points):
        if 72 <= key.co.x < REJOIN:
            curve.keyframe_points.remove(key, fast=True)
    for frame, value in zip(frames, values):
        key = curve.keyframe_points.insert(frame, value, options={"FAST"})
        key.interpolation = "LINEAR"
    curve.update()


def verify_state(scene):
    texture = scene.objects[WALL]
    opening = texture.data.shape_keys.key_blocks
    for frame in (90, 100, SWEEP_COMPLETE, UNWRAP_START):
        scene.frame_set(frame)
        assert not any(key.value > 1e-6 for key in list(opening)[1:49])
        assert scene.objects[CASING].hide_render is False
    scene.frame_set(102)
    for name in (DOTS, WALL):
        tree = scene.objects[name].material_slots[0].material.node_tree
        height = tree.nodes["Texture reveal height"].outputs[0].default_value
        assert .24 < height < 1
    scene.frame_set(UNWRAP_START + 11)
    assert any(key.value > .01 for key in list(opening)[1:49])
    scene.frame_set(SWEEP_COMPLETE)
    for name in ("S06 shared satin | housing and closures", "S06 shared satin | imaging caps"):
        assert bpy.data.materials[name].node_tree.nodes["SHOT_VISIBILITY"].inputs[0].default_value > .98


source = Path(bpy.data.filepath)
assert source.name == "S06_eased_measurement_wrap_v024.blend"
shot = source.parents[1]
target = source.with_name("S06_bottom_up_texture_wrap_v025.blend")
assert not target.exists()
source_sha = sha256(source.read_bytes()).hexdigest()
assert source_sha == json.loads((shot / "Notes/v024-measurement-wrap.json").read_text())["native_sha256"]
scene = bpy.context.scene
assert (scene.frame_start, scene.frame_end, scene.render.fps) == (1, 288, 24)

for material in bpy.data.materials:
    if not material.name.startswith("S06 reveal | "):
        continue
    tree = material.node_tree
    opacity = next(node.inputs[0] for node in tree.nodes if node.label == "Opening measurement fade")
    axial = next((node.inputs["Height"] for node in tree.nodes if node.type == "GROUP" and node.node_tree
                 and "Height" in node.inputs), None)
    move_grid_keys(socket_curve(opacity))
    if axial is not None:
        move_grid_keys(socket_curve(axial))

for name in (WALL, DOTS):
    sweep_texture(scene.objects[name])

shapes = {obj.data.shape_keys for obj in scene.objects
          if getattr(obj.data, "shape_keys", None) and "Opening 01" in obj.data.shape_keys.key_blocks}
for shape in shapes:
    for curve in curves(shape):
        if curve.data_path.startswith('key_blocks["Opening '):
            retime_curve(curve)
parent = scene.objects["Amplitude following opening edge"]
retime_curve(curves(parent).find("location", index=0))

fade_times = {
    "S06 local visibility | shared digital earth": (108, 138),
    "S06 shared satin | housing and closures": (113, 144),
    "S06 shared satin | imaging caps": (113, 144),
}
for name, (first, last) in fade_times.items():
    socket = bpy.data.materials[name].node_tree.nodes["SHOT_VISIBILITY"].inputs[0]
    key_socket(socket, ((1, 1), (first, 1), (last, 0), (288, 0)))
steel_material = scene.objects[CASING].material_slots[0].material
steel = next(node.inputs[0] for node in steel_material.node_tree.nodes if node.label == "Release with physical context")
key_socket(steel, ((1, 1), (107, 1), (144, 0)))
for field in ("hide_render", "hide_viewport"):
    curve = curves(scene.objects[CASING]).find(field)
    curve.keyframe_points[-1].co.x = 145
    curve.update()

verify_state(scene)
scene.frame_set(25)
scene.render.filepath = "//../Cache/v025/wrap-preview/S06_"
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(target), relative_remap=False, compress=True)
bpy.ops.wm.open_mainfile(filepath=str(target), use_scripts=False)
scene = bpy.context.scene
verify_state(scene)
libraries = [library.filepath for library in bpy.data.libraries]
assert all(path.startswith("//") and Path(bpy.path.abspath(path)).is_file() for path in libraries)

(shot / "Notes/v025-texture-sweep.json").write_text(json.dumps({
    "source": source.name, "source_sha256": source_sha,
    "native": target.name, "native_sha256": sha256(target.read_bytes()).hexdigest(),
    "edit_in": 25, "grid_complete_by": GRID_COMPLETE,
    "texture_sweep": [SWEEP_START, SWEEP_COMPLETE], "held_closed_through": UNWRAP_START,
    "unwrap_rejoins_original_at": REJOIN, "retimed_shape_sets": len(shapes),
    "context_fades": fade_times | {CASING: [107, 144]},
    "relative_libraries": libraries,
}, indent=2) + "\n")
