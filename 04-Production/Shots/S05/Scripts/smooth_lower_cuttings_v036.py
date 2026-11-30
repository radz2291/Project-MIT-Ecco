"""Soften abrupt lateral steps in the lower-pad cuttings without retiming S05."""

from hashlib import file_digest
import json
from pathlib import Path
from shutil import copyfile
from time import perf_counter

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def location_curves(obj):
    animation = obj.animation_data
    strip = animation.action.layers[0].strips[0]
    curves = strip.channelbag(animation.action_slot).fcurves
    return [next(fc for fc in curves if fc.data_path == "location" and fc.array_index == axis)
            for axis in range(2)]


def read_steel():
    vertices, faces = [], []
    for instance in bpy.context.evaluated_depsgraph_get().object_instances:
        if not instance.is_instance or instance.parent.name != "S05 Shared BHA v008":
            continue
        obj = instance.object
        if obj.type != "MESH" or obj.hide_render or not instance.show_self:
            continue
        offset = len(vertices)
        vertices.extend(instance.matrix_world @ vertex.co for vertex in obj.data.vertices)
        faces.extend(tuple(offset + index for index in p.vertices) for p in obj.data.polygons)
    assert faces
    return BVHTree.FromPolygons(vertices, faces)


def evaluate(scene, frame):
    start = int(frame)
    scene.frame_set(start, subframe=frame - start)


def geometry_clearance(obj, pose, to_reference, delta):
    faces = [tuple(face.vertices) for face in obj.data.polygons]
    world = [pose @ vertex.co + delta for vertex in obj.data.vertices]
    wall = min(0.155575 - p.xy.length for p in world)
    if wall <= 0.0002:
        return False, wall, 0.0
    local = [to_reference @ p for p in world]
    if steel.overlap(BVHTree.FromPolygons(local, faces)):
        return False, wall, 0.0
    clearance = float("inf")
    for p in local:
        r = p.xy.length
        unit = Vector((p.x / r, p.y / r, 0))
        hit = steel.ray_cast(Vector((0, 0, p.z)) + 0.18 * unit, -unit, 0.18)[0]
        if hit is not None and r <= hit.xy.length:
            return False, wall, 0.0
        clearance = min(clearance, steel.find_nearest(p)[3])
    return clearance > 0.0002, wall, clearance


source = Path(bpy.data.filepath)
shot = source.parents[1]
assert source.name == "S05_feature-timing_v035.blend"
destination = shot / "Scenes/S05_smooth-cuttings_v036.blend"
assert not destination.exists()
source_hash = digest(source)
source_build = json.loads((shot / "Notes/v035-feature-timing.json").read_text(encoding="utf-8"))
assert source_build["native_sha256"] == source_hash
scene = bpy.context.scene
assert (scene.frame_start, scene.frame_end, scene.render.fps, scene.render.fps_base) == (1, 432, 24, 1)
assert not scene.render.use_motion_blur
cuttings = sorted([o for o in bpy.data.collections["S05_v018_ContinuousHydraulics"].objects
                   if "Cutting" in o.name], key=lambda o: o.name)
assert len(cuttings) == 9
root = scene.objects["S05_COMMON_AXIAL_ROTATION"]
scene.frame_set(100)
steel = read_steel()
reference = root.matrix_world.copy()

last = 208
poses = {o.name: [] for o in cuttings}
references = []
screen = {o.name: [] for o in cuttings}
for i in range(2 * last - 1):
    f = 1 + i / 2
    evaluate(scene, f)
    to_reference = reference @ root.matrix_world.inverted()
    references.append(to_reference)
    eye = to_reference @ scene.camera.matrix_world.translation
    for obj in cuttings:
        pose = obj.matrix_world.copy()
        poses[obj.name].append(pose)
        if i % 2:
            continue
        position = pose.translation
        px = world_to_camera_view(scene, scene.camera, position)
        target = to_reference @ position
        ray = target - eye
        visible = (px.z > 0 and -0.04 < px.x < 1.04 and -0.04 < px.y < 1.04
                   and steel.ray_cast(eye, ray.normalized(), max(0, ray.length - 0.007))[0] is None)
        screen[obj.name].append(visible)

kernel = np.exp(-0.5 * (np.arange(-8, 9) / 2.7)**2)
kernel /= kernel.sum()
changes = {}
changed_frames = set()
for obj in cuttings:
    track = np.array([pose.translation[:] for pose in poses[obj.name][::2]])
    xy = track[:, :2]
    accel = np.pad(np.linalg.norm(np.diff(xy, n=2, axis=0), axis=1), (1, 1))
    # Follow the visible lower pad region, stopping before the established bend.
    nearby = np.convolve(screen[obj.name], np.ones(9), mode="same") > 0
    events = np.flatnonzero(nearby & (accel > 0.0008) & (track[:, 2] < 0.05)
                            & (track[:, 2] > -0.98) & (np.arange(last) < 189))
    if not len(events):
        continue
    weight = np.zeros(last)
    for peak in events:
        d = np.minimum(1.0, np.abs(np.arange(last) - peak) / 12)
        weight = np.maximum(weight, 1 - d * d * (3 - 2 * d))
    # Keep the opening pose and the later interaction untouched.
    edge = np.minimum(1.0, np.arange(last) / 5.0)
    weight *= edge * edge * (3 - 2 * edge)
    filtered = np.stack([np.convolve(np.pad(xy[:, axis], 8, mode="reflect"), kernel, mode="valid")
                         for axis in range(2)], axis=1)
    proposed = (filtered - xy) * weight[:, None]
    affected = np.flatnonzero(weight > 0)
    first, end = max(0, affected[0] - 1), min(last - 1, affected[-1] + 1)
    original_peak = float(accel[events].max())

    for amount in (1.0, 0.85, 0.7, 0.55, 0.4, 0.25):
        delta = proposed * amount
        check = []
        for i in range(first * 2, end * 2 + 1):
            index = i // 2
            offset = (delta[index] + delta[index + 1]) / 2 if i % 2 else delta[index]
            ok, wall, margin = geometry_clearance(
                obj, poses[obj.name][i], references[i], Vector((*offset, 0))
            )
            if not ok:
                break
            check.append((wall, margin))
        else:
            break
    else:
        raise RuntimeError(f"No safe smoothing strength for {obj.name}")

    parent_inverse = obj.parent.matrix_world.to_3x3().inverted()
    for axis, curve in enumerate(location_curves(obj)):
        keys = curve.keyframe_points
        for index in affected:
            assert abs(keys[index].co.x - (index + 1)) < 1e-5
            offset = parent_inverse @ Vector((*delta[index], 0))
            keys[index].co.y += offset[axis]
        curve.update()
    changed_frames.update(int(index + 1) for index in affected)
    smoothed = np.pad(np.linalg.norm(np.diff(xy + delta, n=2, axis=0), axis=1), (1, 1))
    changes[obj.name] = {
        "frames": [int(affected[0] + 1), int(affected[-1] + 1)],
        "peak_before_m_per_frame_squared": original_peak,
        "peak_after_m_per_frame_squared": float(smoothed[events].max()),
        "max_offset_m": float(np.linalg.norm(delta, axis=1).max()),
        "clearance_samples_at_frames_and_half_frames": len(check),
        "minimum_wall_m": min(wall for wall, _ in check),
        "minimum_steel_vertex_distance_m": min(margin for _, margin in check),
    }
    print("CUTTING", obj.name, changes[obj.name], flush=True)
assert changes and changed_frames and all(
    row["peak_after_m_per_frame_squared"] < row["peak_before_m_per_frame_squared"]
    for row in changes.values()
)
scene.frame_set(18)
scene.render.filepath = "//../Cache/v036/full/S05_"
bpy.ops.wm.save_as_mainfile(filepath=str(destination), relative_remap=False)
bpy.ops.wm.open_mainfile(filepath=str(destination), load_ui=False)
scene = bpy.context.scene
assert all(not lib.is_missing for lib in bpy.data.libraries)
assert digest(source) == source_hash
build = {
    "source": source.name, "source_sha256": source_hash,
    "native": destination.name, "native_sha256": digest(destination),
    "changed_frames": sorted(changed_frames),
    "cuttings": changes,
    "scope": "Local XY easing. Uphole motion, tumbling, flow and camera keep v035 timing."
}
(shot / "Notes/v036-smooth-cuttings.json").write_text(json.dumps(build, indent=2) + "\n", encoding="utf-8")

output = shot / "Cache/v036/full"
output.mkdir(parents=True, exist_ok=True)
old = shot / "Cache/v035/full"
scene.render.image_settings.file_format = "PNG"
assert (scene.render.resolution_x, scene.render.resolution_y, scene.eevee.taa_render_samples) == (960, 540, 4)
scene.frame_set(18)
bpy.ops.render.render()


def render(frame, target):
    scene.frame_set(frame)
    scene.render.filepath = str(target)
    for _ in range(2):
        started = perf_counter()
        bpy.ops.render.render(write_still=True)
        elapsed = perf_counter() - started
        if elapsed < 5:
            return elapsed
    raise RuntimeError(f"Frame {frame} exceeded the five-second preview limit")


bench = {f: render(f, output / "benchmark.png")
         for f in sorted({min(changed_frames), max(changed_frames), 18})}
timings = {}
for frame in range(1, 433):
    target = output / f"S05_{frame:04}.png"
    if frame in changed_frames:
        timings[frame] = render(frame, target)
    else:
        copyfile(old / target.name, target)
    if frame % 48 == 0:
        print("Frames", frame, "of 432", flush=True)
(output / "timings.json").write_text(json.dumps({
    "native_sha256": build["native_sha256"], "timings": timings,
    "reused_frames": 432 - len(timings), "benchmark": bench
}, indent=2) + "\n", encoding="utf-8")
