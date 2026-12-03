"""Map the report images onto the existing cylinder and its laptop landing."""

from hashlib import sha256
import json
from pathlib import Path

import bpy
import numpy as np


WALL = "A | reconstructed wall beginning to open"
AMP = "B | independent amplitude"
PAPER = "Screen paper"
ROWS, COLUMNS = 192, 97
source = Path(bpy.data.filepath)
assert source.name == "S06_continuous_unwrap_camera_v027.blend"
shot = source.parents[1]
cache = shot / "Cache/t2-report-integration"
target = source.with_name("S06_T2_report_handoff_v028.blend")
assert not target.exists()
registration = json.loads((cache / "registration.json").read_text())
scene = bpy.context.scene
scene.frame_set(276)
paper = scene.objects[PAPER]
paper.material_slots[0].material.surface_render_method = "BLENDED"
wall = scene.objects[WALL]
amplitude = scene.objects[AMP]


def load_image(name):
    image = bpy.data.images.load(str(cache / f"{name}.png"))
    image.pack()
    image.filepath = f"//../Cache/t2-report-integration/{name}.png"
    return image


def use_image(obj, image, coords):
    mesh = obj.data
    uv = mesh.uv_layers.new(name="Report coordinates")
    indices = np.empty(len(mesh.loops), dtype=np.int32)
    mesh.loops.foreach_get("vertex_index", indices)
    uv.data.foreach_set("uv", coords[indices].astype(np.float32).ravel())
    tree = obj.material_slots[0].material.node_tree
    emission = tree.nodes["Emission"]
    coordinates = tree.nodes.new("ShaderNodeUVMap")
    coordinates.uv_map = uv.name
    coordinates.location = (emission.location.x - 550, emission.location.y)
    texture = tree.nodes.new("ShaderNodeTexImage")
    texture.image = image
    texture.extension = "EXTEND"
    texture.location = (emission.location.x - 300, emission.location.y)
    tree.links.new(coordinates.outputs["UV"], texture.inputs["Vector"])
    tree.links.new(texture.outputs["Color"], emission.inputs["Color"])
    return texture


def animate_value(socket, stops):
    for frame, value in stops:
        socket.default_value = value
        socket.keyframe_insert("default_value", frame=frame)


def restore_full_page(paper, masked, original_image):
    tree = paper.material_slots[0].material.node_tree
    full = tree.nodes.new("ShaderNodeTexImage")
    full.image = original_image
    full.extension = "EXTEND"
    full.location = (masked.location.x, masked.location.y - 330)
    tree.links.new(masked.inputs["Vector"].links[0].from_socket, full.inputs["Vector"])
    mix = tree.nodes.new("ShaderNodeMixRGB")
    mix.label = "Reveal the complete original report"
    mix.location = (masked.location.x + 260, masked.location.y)
    tree.links.new(masked.outputs["Color"], mix.inputs[1])
    tree.links.new(full.outputs["Color"], mix.inputs[2])
    tree.links.new(mix.outputs[0], tree.nodes["Emission"].inputs["Color"])
    animate_value(mix.inputs[0], ((235, 0), (237, 1)))


def settle_into_page(obj):
    tree = obj.material_slots[0].material.node_tree
    surface = tree.nodes["Material Output"].inputs["Surface"]
    last = surface.links[0].from_socket
    mix = tree.nodes.new("ShaderNodeMixShader")
    mix.label = "Hand off to the matching report pixels"
    clear = tree.nodes.new("ShaderNodeBsdfTransparent")
    out = surface.node
    mix.location = out.location.copy()
    clear.location = (mix.location.x - 180, mix.location.y - 150)
    out.location.x += 220
    tree.links.new(clear.outputs[0], mix.inputs[1])
    tree.links.new(last, mix.inputs[2])
    tree.links.new(mix.outputs[0], surface)
    animate_value(mix.inputs[0], ((237, 1), (242, 0)))


def paper_space(uv, front=0):
    return np.column_stack((2.98 * uv[:, 0] - 1.49,
                            np.full(len(uv), -.025 - front),
                            1.68 * uv[:, 1], np.ones(len(uv))))


def landing(obj, key_name, box, coords):
    left, top, right, bottom = box
    absolute = np.column_stack((left + coords[:, 0] * (right - left),
                                1 - bottom + coords[:, 1] * (bottom - top)))
    matrix = np.array(obj.matrix_world.inverted() @ paper.matrix_world)
    destination = (paper_space(absolute, .002) @ matrix.T)[:, :3].astype(np.float32)
    key = obj.data.shape_keys.key_blocks[key_name]
    key.data.foreach_set("co", destination.ravel())
    return destination


def color_samples(obj, image, point_uv):
    width, height = image.size
    image.colorspace_settings.name = "sRGB"
    pixels = np.empty(width * height * 4, dtype=np.float32)
    image.pixels.foreach_get(pixels)
    pixels = pixels.reshape(height, width, 4)
    columns = np.rint(point_uv[:, 0] * (width - 1)).astype(int)
    rows = np.rint(point_uv[:, 1] * (height - 1)).astype(int)
    colors = pixels[rows, columns].copy()
    colors[:, :3] = np.where(colors[:, :3] <= .04045, colors[:, :3] / 12.92,
                             ((colors[:, :3] + .055) / 1.055) ** 2.4)
    obj.data.color_attributes["Illustrative sample colors"].data.foreach_set(
        "color", np.repeat(colors, 6, axis=0).ravel())


u, v = np.meshgrid(np.linspace(0, 1, COLUMNS), np.linspace(1, 0, ROWS))
coords = np.column_stack((u.ravel(), v.ravel()))
assert len(wall.data.vertices) == len(amplitude.data.vertices) == len(coords)
depth = np.empty(len(coords), dtype=np.int32)
wall.data.attributes["depth_order"].data.foreach_get("value", depth)
assert np.array_equal(depth, np.repeat(np.arange(ROWS), COLUMNS))

hole = load_image("hole_size")
echo = load_image("amplitude")
layout = load_image("report_layout")
original_page = load_image("report_original")
paper_uv = np.array([((vertex.co.x + 1.49) / 2.98, vertex.co.z / 1.68)
                     for vertex in paper.data.vertices])
restore_full_page(paper, use_image(paper, layout, paper_uv), original_page)
use_image(wall, hole, coords)
use_image(amplitude, echo, coords)
for obj in (wall, amplitude):
    settle_into_page(obj)
destinations = {
    WALL: landing(wall, "Settle into laptop geometry track", registration["tracks"]["hole_size"], coords),
    AMP: landing(amplitude, "Laptop amplitude track", registration["tracks"]["amplitude"], coords),
}
color_samples(scene.objects["A | indexed reconstruction samples"], hole,
              np.stack((u[::2, ::2], v[::2, ::2]), axis=-1).reshape(-1, 2))
color_samples(scene.objects["B | amplitude samples"], echo,
              np.stack((u[::3, ::3], v[::3, ::3]), axis=-1).reshape(-1, 2))

# Substitute the page furniture while keeping the existing paper fade and laptop.
for obj in list(scene.objects):
    if obj.parent == paper.parent and obj.name not in {PAPER, "Thin screen bezel"}:
        for collection in list(obj.users_collection):
            collection.objects.unlink(obj)

scene.frame_set(25)
scene.render.filepath = "//../Cache/v028/wrap-preview/S06_"
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(target), relative_remap=False, compress=True)
bpy.ops.wm.open_mainfile(filepath=str(target), use_scripts=False)
scene = bpy.context.scene
scene.frame_set(276)
graph = bpy.context.evaluated_depsgraph_get()
for name, expected in destinations.items():
    mesh = scene.objects[name].evaluated_get(graph).data
    points = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", points)
    assert np.max(np.abs(points.reshape(-1, 3) - expected)) < .0002
assert all(bpy.data.images[name].packed_file for name in
           ("hole_size.png", "amplitude.png", "report_layout.png", "report_original.png"))
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
(shot / "Notes/v028-t2-report-registration.json").write_text(json.dumps({
    "source": source.name, "source_sha256": sha256(source.read_bytes()).hexdigest(),
    "native": target.name, "native_sha256": sha256(target.read_bytes()).hexdigest(),
    "registered_tracks": registration["tracks"], "corresponding_vertices_per_track": len(coords),
    "source_page": 2, "source_kind": "report raster tracks", "review_scope": "local",
    "artwork_packed": True, "camera_and_wrap_timing_inherited": True,
    "report_fade": "blended",
}, indent=2) + "\n")
