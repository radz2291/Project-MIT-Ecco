"""Align the S06 steel section with both axial ground-cut stations."""
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

import bpy
from mathutils.bvhtree import BVHTree

source = Path(bpy.data.filepath)
assert source.name == "S06_fitted_casing_v020.blend"
shot = source.parents[1]
target = source.with_name("S06_aligned_casing_ends_v021.blend")
still = shot / "Previews/S06_aligned_casing_ends_v021.png"
assert not target.exists() and not still.exists()
record = json.loads((shot / "Notes/v020-casing-fit.json").read_text())
source_hash = sha256(source.read_bytes()).hexdigest()
assert source_hash == record["native_sha256"]
scene = bpy.context.scene
review_frame = 93
steel_name = "Scene 6 | Cutaway steel casing"
rock_name = "S06 | physical World live context"
scene.frame_set(review_frame)
steel = scene.objects[steel_name]
rock = scene.objects[rock_name]
assert steel.matrix_world.is_identity and rock.matrix_world.is_identity

# Read the actual cut stations from the prepared World bore, at the seat radius.
def seat_stations(scene):
    dg = bpy.context.evaluated_depsgraph_get()
    mesh = scene.objects[rock_name].evaluated_get(dg).data
    return sorted({round(v.co.z, 6) for v in mesh.vertices
                   if abs(v.co.xy.length - .17045) < .00001})


stations = seat_stations(scene)
assert len(stations) == 13 and stations[0] == 0 and stations[-1] == 1.2
start, end = stations[0], stations[-1]
old_radii = [v.co.xy.length for v in steel.data.vertices]
for v in steel.data.vertices:
    v.co.z = start if v.co.z < .6 else end
steel.data.update()


def verify(scene):
    dg = bpy.context.evaluated_depsgraph_get()
    steel = scene.objects[steel_name]
    actual = tuple(axis(coordinate.co.z for coordinate in steel.data.vertices)
                   for axis in (min, max))
    assert abs(actual[0] - start) < 1e-6 and abs(actual[1] - end) < 1e-6
    assert [v.co.xy.length for v in steel.data.vertices] == old_radii
    assert not BVHTree.FromObject(steel, dg).overlap(BVHTree.FromObject(scene.objects[rock_name], dg))
    assert seat_stations(scene) == stations


verify(scene)
scene.render.filepath = "//../Previews/S06_aligned_casing_ends_v021.png"
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(target), relative_remap=False, compress=True)
bpy.ops.wm.open_mainfile(filepath=str(target), use_scripts=False)
scene = bpy.context.scene
scene.frame_set(review_frame)
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
verify(scene)

scene.render.image_settings.file_format = "PNG"
scene.render.use_sequencer = False
scene.render.use_compositing = False
scene.eevee.shadow_pool_size = "256"
scene.render.resolution_percentage = 100
attempts = []
scratch = still.with_name(still.stem + "_benchmark.png")
for x, y, samples in ((960, 540, 4), (800, 450, 4), (640, 360, 2), (528, 297, 2)):
    scene.render.resolution_x = x
    scene.render.resolution_y = y
    scene.eevee.taa_render_samples = samples
    bpy.ops.render.render()
    scene.render.filepath = str(scratch)
    started = perf_counter()
    bpy.ops.render.render(write_still=True)
    elapsed = perf_counter() - started
    attempts.append({"size": [x, y], "samples": samples, "seconds": elapsed})
    if elapsed < 5:
        scratch.replace(still)
        break
else:
    raise RuntimeError("Still exceeded the per-frame budget")

(shot / "Notes/v021-casing-end-alignment.json").write_text(json.dumps({
    "source": source.name, "source_sha256": source_hash, "native": target.name,
    "native_sha256": sha256(target.read_bytes()).hexdigest(), "frame": review_frame,
    "steel_and_seat_end_stations_m": [start, end],
    "previous_steel_end_stations_m": record["casing_extent_m"],
    "fixed_radii": True, "evaluated_steel_ground_overlaps": 0,
    "still": still.name, "still_sha256": sha256(still.read_bytes()).hexdigest(),
    "render_benchmarks": attempts,
}, indent=2))
