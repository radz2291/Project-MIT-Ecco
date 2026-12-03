"""Remove the distant ground surface from Scene 6 only and render a fit-check still."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

import bpy
from mathutils.bvhtree import BVHTree


ROCK = "S06 | physical World live context"
CASING = "Scene 6 | Cutaway steel casing"
REVIEW_FRAME = 93
FAR_FACE_Y = 19.99


def rock_faces(scene):
    obj = scene.objects[ROCK].evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = obj.data
    return Counter(
        (poly.material_index, tuple(tuple(mesh.vertices[index].co) for index in poly.vertices))
        for poly in mesh.polygons
    )


def casing_camera(scene):
    casing = scene.objects[CASING]
    camera = scene.camera.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return (
        tuple(tuple(vertex.co) for vertex in casing.data.vertices),
        tuple(tuple(row) for row in casing.matrix_world),
        tuple(tuple(row) for row in camera.matrix_world),
        camera.data.lens,
        camera.data.shift_x,
        camera.data.shift_y,
    )


source = Path(bpy.data.filepath)
assert source.name == "S06_flush_casing_lips_v022.blend"
shot = source.parents[1]
target = source.with_name("S06_clean_ground_edge_v023.blend")
still = shot / "Previews/S06_clean_ground_edge_v023_fit-check.png"
assert not target.exists() and not still.exists()
scene = bpy.context.scene
scene.frame_set(REVIEW_FRAME)
assert scene.objects[ROCK].matrix_world.is_identity
original_faces = rock_faces(scene)
foreground_faces = Counter({
    face: count for face, count in original_faces.items()
    if sum(vertex[1] for vertex in face[1]) / len(face[1]) <= FAR_FACE_Y
})
removed = sum(original_faces.values()) - sum(foreground_faces.values())
assert removed > 0
original_fit = casing_camera(scene)
source_hash = sha256(source.read_bytes()).hexdigest()
assert source_hash == json.loads(
    (shot / "Notes/v022-casing-lip-alignment.json").read_text()
)["native_sha256"]

tree = bpy.data.node_groups.new("S06 | Remove distant ground backing", "GeometryNodeTree")
for direction in ("INPUT", "OUTPUT"):
    tree.interface.new_socket(name="Geometry", in_out=direction, socket_type="NodeSocketGeometry")
source_node = tree.nodes.new("NodeGroupInput")
position = tree.nodes.new("GeometryNodeInputPosition")
axes = tree.nodes.new("ShaderNodeSeparateXYZ")
far = tree.nodes.new("ShaderNodeMath")
far.operation = "GREATER_THAN"
far.inputs[1].default_value = FAR_FACE_Y
delete = tree.nodes.new("GeometryNodeDeleteGeometry")
delete.domain = "FACE"
output = tree.nodes.new("NodeGroupOutput")
for node, coordinates in (
    (source_node, (0, 200)), (position, (0, -70)), (axes, (190, -70)),
    (far, (370, -70)), (delete, (570, 200)), (output, (790, 200)),
):
    node.location = coordinates
tree.links.new(source_node.outputs["Geometry"], delete.inputs["Geometry"])
tree.links.new(position.outputs["Position"], axes.inputs[0])
tree.links.new(axes.outputs["Y"], far.inputs[0])
tree.links.new(far.outputs[0], delete.inputs["Selection"])
tree.links.new(delete.outputs["Geometry"], output.inputs["Geometry"])
modifier = scene.objects[ROCK].modifiers.new("Shot-local distant ground removal", "NODES")
modifier.node_group = tree
bpy.context.view_layer.update()
assert rock_faces(scene) == foreground_faces

scene.render.filepath = "//../Previews/" + still.name
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(target), relative_remap=False, compress=True)
bpy.ops.wm.open_mainfile(filepath=str(target), use_scripts=False)
scene = bpy.context.scene
scene.frame_set(REVIEW_FRAME)
assert rock_faces(scene) == foreground_faces
assert casing_camera(scene) == original_fit
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
graph = bpy.context.evaluated_depsgraph_get()
assert not BVHTree.FromObject(scene.objects[CASING], graph).overlap(
    BVHTree.FromObject(scene.objects[ROCK], graph)
)

# Match the clean casing view used for the owner's reference still.
guide_names = (
    "A depth contour", "A length contour", "A visible end contour",
    "A opening edge", "A | upper-side", "A | lower-side",
    "A | indexed reconstruction", "A | reconstructed wall",
)
for obj in list(scene.objects):
    if obj.name.startswith(guide_names):
        for collection in list(obj.users_collection):
            collection.objects.unlink(obj)
scene.render.use_compositing = False
scene.render.use_sequencer = False
scene.eevee.shadow_pool_size = "256"
scene.eevee.taa_render_samples = 2
scene.render.image_settings.file_format = "PNG"
scene.render.resolution_percentage = 100
scratch = still.with_name(still.stem + "_benchmark.png")
benchmarks = []
for width, height in ((640, 360), (528, 297), (480, 270)):
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    bpy.ops.render.render()
    scene.render.filepath = str(scratch)
    started = perf_counter()
    bpy.ops.render.render(write_still=True)
    seconds = perf_counter() - started
    benchmarks.append({"resolution": [width, height], "seconds": seconds})
    if seconds < 5:
        scratch.replace(still)
        break
else:
    raise RuntimeError("Still exceeded the render budget")

(shot / "Notes/v023-clean-ground-edge.json").write_text(json.dumps({
    "source": source.name, "source_sha256": source_hash,
    "native": target.name, "native_sha256": sha256(target.read_bytes()).hexdigest(),
    "still": still.name, "still_sha256": sha256(still.read_bytes()).hexdigest(),
    "review_frame": REVIEW_FRAME, "backing_faces_removed": removed,
    "remaining_ground_faces": sum(foreground_faces.values()),
    "foreground_geometry_identical": True, "camera_and_casing_match_at_review_frame": True,
    "steel_ground_overlaps": 0, "render_benchmarks": benchmarks,
}, indent=2) + "\n")
