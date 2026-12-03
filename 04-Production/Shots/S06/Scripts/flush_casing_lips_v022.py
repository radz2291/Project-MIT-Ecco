"""Cut the two longitudinal casing faces back to the ground opening."""
from hashlib import sha256
import json
import sys
from math import asin, cos, pi, sin
from pathlib import Path
from time import perf_counter

import bpy
from mathutils.bvhtree import BVHTree

source = Path(bpy.data.filepath)
assert source.name == "S06_aligned_casing_ends_v021.blend"
shot = source.parents[1]
target = source.with_name("S06_flush_casing_lips_v022.blend")
still = shot / "Previews/S06_flush_casing_lips_v022_fit-check.png"
assert not still.exists() and (not target.exists() or "--retry-still" in sys.argv)
reference = json.loads((shot / "Notes/v021-casing-end-alignment.json").read_text())
source_hash = sha256(source.read_bytes()).hexdigest()
assert source_hash == reference["native_sha256"]
scene = bpy.context.scene
scene.frame_set(93)
steel_name = "Scene 6 | Cutaway steel casing"
rock_name = "S06 | physical World live context"
steel = scene.objects[steel_name]
rock = scene.objects[rock_name]
assert steel.matrix_world.is_identity and rock.matrix_world.is_identity


def ground_edges(scene):
    graph = bpy.context.evaluated_depsgraph_get()
    rock = scene.objects[rock_name].evaluated_get(graph)
    stations = {side: {} for side in (-1, 1)}
    for v in rock.data.vertices:
        x, y, z = v.co
        if abs(v.co.xy.length - .17045) < .00001 and abs(x) > .169 and y < 0:
            side = 1 if x > 0 else -1
            station = round(z, 5)
            stations[side][station] = min(y, stations[side].get(station, 0))
    assert all(len(side) == 13 for side in stations.values())
    return stations


levels = ground_edges(scene)
stations = sorted(levels[1])
assert stations == sorted(levels[-1])
assert stations[0] == 0 and stations[-1] == 1.2
# A 0.05 mm inset prevents a visible seam at the two cut-face boundaries.
plane = {side: {z: y + .00005 for z, y in values.items()} for side, values in levels.items()}
segments = 108
stride = segments + 1
radius_values = [v.co.xy.length for v in steel.data.vertices]
inner, outer = min(radius_values), max(radius_values)
assert abs(inner - .15894) < 1e-6 and abs(outer - .1698625) < 1e-6
vertices = []
faces = []
curved_faces = 2 * (len(stations) - 1) * segments
for radius in (inner, outer):
    for z in stations:
        start = asin(plane[1][z] / radius)
        end = pi - asin(plane[-1][z] / radius)
        for point in range(stride):
            angle = start + (end - start) * point / segments
            vertices.append((radius*cos(angle), radius*sin(angle), z))
size = len(stations) * stride
for layer in range(2):
    base = layer * size
    for ring in range(len(stations) - 1):
        for step in range(segments):
            a = base + ring*stride + step
            face = (a, a+1, a+stride+1, a+stride)
            faces.append(face if layer else face[::-1])
for ring in (0, len(stations)-1):
    base = ring * stride
    for step in range(segments):
        a = base + step
        face = (a, a+size, a+size+1, a+1)
        faces.append(face if ring else face[::-1])
for ring in range(len(stations)-1):
    for column in (0, segments):
        a = ring*stride + column
        face = (a, a+stride, a+stride+size, a+size)
        faces.append(face if column else face[::-1])
steel.data.clear_geometry()
steel.data.from_pydata(vertices, [], faces)
steel.data.update()
assert not steel.data.validate()
for poly in steel.data.polygons:
    poly.use_smooth = poly.index < curved_faces


def verify(scene):
    graph = bpy.context.evaluated_depsgraph_get()
    steel = scene.objects[steel_name]
    rock = scene.objects[rock_name]
    assert abs(min(v.co.z for v in steel.data.vertices)) < 1e-6
    assert abs(max(v.co.z for v in steel.data.vertices) - 1.2) < 1e-6
    for layer, radius in enumerate((inner, outer)):
        start_index = layer * size
        assert all(abs(v.co.xy.length - radius) < 1e-6
                   for v in steel.data.vertices[start_index:start_index + size])
    assert not BVHTree.FromObject(steel, graph).overlap(BVHTree.FromObject(rock, graph))
    inset = []
    for side, column in ((1, 0), (-1, segments)):
        for index, z in enumerate(stations):
            for layer in range(2):
                coordinate = steel.data.vertices[layer*size + index*stride + column].co
                inset.append(coordinate.y - levels[side][z])
    assert min(inset) > 0 and max(inset) < .00006
    return [min(inset) * 1000, max(inset) * 1000]


verify(scene)
scene.render.filepath = "//../Previews/S06_flush_casing_lips_v022_fit-check.png"
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(target), relative_remap=False, compress=True)
bpy.ops.wm.open_mainfile(filepath=str(target), use_scripts=False)
scene = bpy.context.scene
scene.frame_set(93)
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
inset = verify(scene)

# Remove measurement overlays only from this proof.
guide_names = ("A depth contour", "A length contour", "A visible end contour",
               "A opening edge", "A | upper-side", "A | lower-side",
               "A | indexed reconstruction", "A | reconstructed wall")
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
for x, y in ((800, 450), (640, 360), (528, 297), (480, 270)):
    scene.render.resolution_x, scene.render.resolution_y = x, y
    bpy.ops.render.render()
    scene.render.filepath = str(scratch)
    start = perf_counter()
    bpy.ops.render.render(write_still=True)
    elapsed = perf_counter() - start
    benchmarks.append({"size": [x, y], "seconds": elapsed})
    if elapsed < 5:
        scratch.replace(still)
        break
else:
    raise RuntimeError("Still exceeded the render budget")

(shot / "Notes/v022-casing-lip-alignment.json").write_text(json.dumps({
    "source": source.name, "source_sha256": source_hash, "native": target.name,
    "native_sha256": sha256(target.read_bytes()).hexdigest(),
    "axial_ends_and_casing_radii_preserved": True,
    "ground_stations_per_side": 13,
    "cut_planes_y_mm": {side: {z: y * 1000 for z, y in values.items()} for side, values in plane.items()},
    "inset_from_adjacent_rock_mm": inset, "steel_ground_overlaps": 0,
    "still": still.name, "still_sha256": sha256(still.read_bytes()).hexdigest(),
    "render_benchmarks": benchmarks,
}, indent=2))
