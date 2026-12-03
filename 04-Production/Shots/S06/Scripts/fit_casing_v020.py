"""Fit the partial S06 casing to the approved S04 steel dimensions."""
from hashlib import sha256
import json
from math import cos, sin, radians
from pathlib import Path
from time import perf_counter

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

source = Path(bpy.data.filepath)
assert source.name == "S06_wrap_and_casing_v019.blend"
shot = source.parents[1]
target = source.with_name("S06_fitted_casing_v020.blend")
still = shot / "Previews/S06_fitted_casing_v020.png"
assert not target.exists() and not still.exists()
scene = bpy.context.scene
steel_name = "Scene 6 | Cutaway steel casing"
rock_name = "S06 | physical World live context"
inner, outer = .15894, .1698625
bore = .17045
start, end = .035, 1.198
review_frame = 48
scene.frame_set(review_frame)
steel = scene.objects[steel_name]
rock = scene.objects[rock_name]
assert steel.matrix_world.is_identity and rock.matrix_world.is_identity

# Preserve the existing steel section angles and construction.
for vertex in steel.data.vertices:
    x, y, z = vertex.co
    radius = vertex.co.xy.length
    new_radius = inner if radius < .201 else outer
    scale = new_radius / radius
    vertex.co = (x * scale, y * scale, start if z < .1 else end)
steel.data.update()
steel.modifiers["Soft machined lip"].width = .00035

# The existing World mesh has a bore cross-section at z=0. Apply the
# larger bore from that ring toward the top, just ahead of the steel.
tree = bpy.data.node_groups.new("S06 | Local casing seat", "GeometryNodeTree")
for direction in ("INPUT", "OUTPUT"):
    tree.interface.new_socket(name="Geometry", in_out=direction, socket_type="NodeSocketGeometry")
src = tree.nodes.new("NodeGroupInput")
out = tree.nodes.new("NodeGroupOutput")
pos = tree.nodes.new("GeometryNodeInputPosition")
split = tree.nodes.new("ShaderNodeSeparateXYZ")
radial = tree.nodes.new("ShaderNodeCombineXYZ")
length = tree.nodes.new("ShaderNodeVectorMath")
length.operation = "LENGTH"
normalize = tree.nodes.new("ShaderNodeVectorMath")
normalize.operation = "NORMALIZE"
delta = tree.nodes.new("ShaderNodeMath")
delta.operation = "SUBTRACT"
delta.inputs[0].default_value = bore
offset = tree.nodes.new("ShaderNodeVectorMath")
offset.operation = "SCALE"
small = tree.nodes.new("ShaderNodeMath")
small.operation = "LESS_THAN"
small.inputs[1].default_value = .166
upper = tree.nodes.new("ShaderNodeMath")
upper.operation = "GREATER_THAN"
upper.inputs[1].default_value = -.00001
selected = tree.nodes.new("FunctionNodeBooleanMath")
selected.operation = "AND"
move = tree.nodes.new("GeometryNodeSetPosition")
link = tree.links.new
link(pos.outputs["Position"], split.inputs[0])
for axis in ("X", "Y"):
    link(split.outputs[axis], radial.inputs[axis])
link(radial.outputs[0], length.inputs[0])
link(radial.outputs[0], normalize.inputs[0])
link(length.outputs["Value"], delta.inputs[1])
link(length.outputs["Value"], small.inputs[0])
link(split.outputs["Z"], upper.inputs[0])
link(small.outputs[0], selected.inputs[0])
link(upper.outputs[0], selected.inputs[1])
link(normalize.outputs["Vector"], offset.inputs["Vector"])
link(delta.outputs[0], offset.inputs["Scale"])
link(src.outputs["Geometry"], move.inputs["Geometry"])
link(selected.outputs[0], move.inputs["Selection"])
link(offset.outputs["Vector"], move.inputs["Offset"])
link(move.outputs["Geometry"], out.inputs["Geometry"])
for node, coord in ((src, (0, 300)), (pos, (0, 0)), (split, (200, 0)),
                    (radial, (400, 0)), (length, (610, 40)), (normalize, (610, -180)),
                    (small, (820, 330)), (upper, (820, 490)), (delta, (820, 60)),
                    (selected, (1030, 440)), (offset, (1030, 20)), (move, (1250, 300)),
                    (out, (1480, 300))):
    node.location = coord
mod = rock.modifiers.new("Shot-local measured casing seat", "NODES")
mod.node_group = tree


def check_fit(scene):
    graph = bpy.context.evaluated_depsgraph_get()
    steel = scene.objects[steel_name]
    rock = scene.objects[rock_name]
    casing_bvh = BVHTree.FromObject(steel, graph)
    rock_bvh = BVHTree.FromObject(rock, graph)
    assert not casing_bvh.overlap(rock_bvh), "steel intersects ground"
    # Test the physical bore and shell on covered azimuths across the seat,
    # away from the two beveled cut edges and rounded axial ends.
    gaps = []
    for z in (.05, .10, .24, .5, .75, 1.0, 1.175):
        for step in range(0, 181, 5):
            angle = radians(step)
            origin = Vector((0, 0, z))
            ray = Vector((cos(angle), sin(angle), 0))
            rock_hit, *_ = rock_bvh.ray_cast(origin, ray, .18)
            if rock_hit is None:
                continue
            steel_hit, *_ = casing_bvh.ray_cast(origin + ray * .175, -ray, .025)
            assert steel_hit is not None, (z, step)
            gap = rock_hit.xy.length - steel_hit.xy.length
            assert 0 < gap < .004, (z, step, gap)
            gaps.append(gap)
    assert len(gaps) >= 100
    return len(gaps), min(gaps), max(gaps)


scene.frame_set(review_frame)
count, low, high = check_fit(scene)
original_hash = sha256(source.read_bytes()).hexdigest()
assert original_hash == json.loads((shot / "Notes/v019-wrap-and-casing.json").read_text())["native_sha256"]
scene.render.filepath = "//../Previews/S06_fitted_casing_v020.png"
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(target), relative_remap=False, compress=True)
bpy.ops.wm.open_mainfile(filepath=str(target), use_scripts=False)
scene = bpy.context.scene
scene.frame_set(review_frame)
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
assert check_fit(scene) == (count, low, high)
scene.render.image_settings.file_format = "PNG"
scene.render.use_sequencer = False
scene.render.use_compositing = False
scene.eevee.shadow_pool_size = "256"
scene.eevee.taa_render_samples = 4
scene.render.resolution_percentage = 100
bench = []
scratch = still.with_name("S06_fitted_casing_v020_benchmark.png")
for width, height in ((960, 540), (800, 450), (640, 360)):
    scene.render.resolution_x, scene.render.resolution_y = width, height
    bpy.ops.render.render()
    scene.render.filepath = str(scratch)
    started = perf_counter()
    bpy.ops.render.render(write_still=True)
    seconds = perf_counter() - started
    bench.append((width, height, seconds))
    if seconds < 5:
        scratch.replace(still)
        break
else:
    raise RuntimeError("Still exceeded the per-frame budget")
(shot / "Notes/v020-casing-fit.json").write_text(json.dumps({
    "source": source.name, "source_sha256": original_hash,
    "native": target.name, "native_sha256": sha256(target.read_bytes()).hexdigest(),
    "frame": review_frame, "steel_inner_diameter_mm": inner * 2000,
    "steel_outer_diameter_mm": outer * 2000, "ground_seat_diameter_mm": bore * 2000,
    "casing_extent_m": [start, end], "steel_ground_bvh_overlap": 0,
    "cross_section_samples": count, "minimum_radial_gap_mm": low * 1000,
    "maximum_radial_gap_mm": high * 1000, "benchmarks": bench,
}, indent=2))
