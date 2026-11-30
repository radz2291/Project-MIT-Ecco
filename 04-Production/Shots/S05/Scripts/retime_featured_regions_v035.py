"""Give the lower S05 feature another second and shorten the final reveal."""

from hashlib import file_digest
import json
from math import floor
from pathlib import Path
from shutil import copyfile
from time import perf_counter

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def transition(frame, start, end, ramp=16):
    """Integrate eased rate ramps around a constant-rate timing adjustment."""
    t = min(end - start, max(0, frame - start))
    length = end - start
    if t < ramp:
        q = t / ramp
        area = ramp * (q**3 - q**4 / 2)
    elif t > length - ramp:
        q = (length - t) / ramp
        area = length - ramp - ramp * (q**3 - q**4 / 2)
    else:
        area = t - ramp / 2
    return area / (length - ramp)


def source_time(frame):
    return frame - 24 * transition(frame, 37, 145) + 8 * transition(frame, 313, 397)


def rendered_owners(scene):
    owners = {scene, scene.world, scene.world.node_tree}
    for obj in scene.objects:
        if obj.hide_render or all(c.hide_render for c in obj.users_collection):
            continue
        owners.add(obj)
        if obj.data is not None:
            owners.add(obj.data)
            owners.add(getattr(obj.data, "shape_keys", None))
            owners.update(m.node_tree for m in getattr(obj.data, "materials", []) if m)
    return sorted(owners - {None}, key=lambda owner: (owner.name, type(owner).__name__))


def channels(owners):
    for owner in owners:
        animation = owner.animation_data
        if animation is None:
            continue
        assert not animation.drivers and not animation.nla_tracks, owner.name
        action = animation.action
        if action is None:
            continue
        assert action.library is None and len(action.layers) == 1, action.name
        strip = action.layers[0].strips[0]
        yield from strip.channelbag(animation.action_slot).fcurves


def activation(scene, sample):
    scene.frame_set(floor(sample), subframe=sample - floor(sample))


def signature(scene, owner_list, active_curves):
    values = []
    for obj in owner_list:
        if isinstance(obj, bpy.types.Object):
            values.extend(v for row in obj.matrix_world for v in row)
    for owner, paths in active_curves:
        for path, index in paths:
            resolved = owner.path_resolve(path)
            values.append(resolved[index] if hasattr(resolved, "__len__") else resolved)
    return np.array(values, dtype=np.float64)


def active_paths(owners):
    return [(owner, [(fc.data_path, fc.array_index) for fc in channels([owner])]) for owner in owners]


def make_steel(parent):
    vertices, faces = [], []
    for instance in bpy.context.evaluated_depsgraph_get().object_instances:
        if not instance.is_instance or instance.parent.name != parent:
            continue
        obj = instance.object
        if obj.type != "MESH" or obj.hide_render or not instance.show_self:
            continue
        offset = len(vertices)
        vertices.extend(instance.matrix_world @ v.co for v in obj.data.vertices)
        faces.extend([offset + i for i in face.vertices] for face in obj.data.polygons)
    assert faces
    return BVHTree.FromPolygons(vertices, faces)


def verify_subframes(scene, samples):
    # The shifted integer poses already passed v034's clearance check. Test
    # the newly exposed subframes against the current rotating hardware.
    fx = bpy.data.collections["S05_v018_ContinuousHydraulics"]
    objects = [obj for obj in fx.objects if not obj.hide_render]
    assert len(objects) == 79
    scene.frame_set(205)
    steel = make_steel("S05 Shared BHA v008")
    joint = make_steel("S05 Shared uphole joint")
    root = scene.objects["S05_COMMON_AXIAL_ROTATION"]
    reference = root.matrix_world.copy()
    count = 0
    wall_margin = float("inf")
    for frame, sample in samples:
        if abs(sample - round(sample)) < 1e-8:
            continue
        scene.frame_set(frame)
        to_reference = reference @ root.matrix_world.inverted()
        dg = bpy.context.evaluated_depsgraph_get()
        for obj in objects:
            evaluated = obj.evaluated_get(dg)
            mesh = evaluated.data
            if not mesh.polygons:
                continue
            raw = np.empty(3 * len(mesh.vertices), dtype=np.float32)
            mesh.vertices.foreach_get("co", raw)
            matrix = np.array(evaluated.matrix_world)
            points = raw.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3]
            margin = float((0.155575 - np.linalg.norm(points[:, :2], axis=1)).min())
            assert margin > 0, (frame, obj.name, margin)
            wall_margin = min(wall_margin, margin)
            transform = np.array(to_reference)
            local = points @ transform[:3, :3].T + transform[:3, 3]
            faces = [tuple(p.vertices) for p in mesh.polygons]
            tree = BVHTree.FromPolygons(local.tolist(), faces)
            assert not steel.overlap(tree), (frame, obj.name)
            if points[:, 2].max() >= 2.94:
                assert not joint.overlap(BVHTree.FromPolygons(points.tolist(), faces)), (frame, obj.name)
            point = Vector(local[len(local) // 2])
            r = point.xy.length
            direction = Vector((point.x / r, point.y / r, 0))
            hit = steel.ray_cast(Vector((0, 0, point.z)) + 0.18 * direction, -direction, 0.18)[0]
            assert hit is None or r > hit.xy.length, (frame, obj.name)
            count += 1
    return count, wall_margin


native = Path(bpy.data.filepath)
assert native.name == "S05_straight-sub_hydraulics_v034.blend"
shot = native.parents[1]
destination = shot / "Scenes/S05_feature-timing_v035.blend"
assert not destination.exists()
scene = bpy.context.scene
assert (scene.frame_start, scene.frame_end, scene.render.fps, scene.render.fps_base) == (1, 432, 24, 1)
assert not scene.render.use_motion_blur
assert all(marker.camera is None for marker in scene.timeline_markers)
source_hash = digest(native)
v034_render = json.loads((shot / "Notes/v034-hydraulics-full-preview.json").read_text(encoding="utf-8-sig"))
assert v034_render["profile"]["native_sha256"] == source_hash
samples = [(frame, source_time(frame)) for frame in range(1, 433)]
assert (samples[0], samples[144], samples[312], samples[-1]) == ((1, 1), (145, 121), (313, 289), (432, 416))
rates = [b[1] - a[1] for a, b in zip(samples, samples[1:])]
assert 0.7 < min(rates) and max(rates) < 1.15

owners = rendered_owners(scene)
paths = active_paths(owners)
expected = []
for _, sample in samples:
    activation(scene, sample)
    expected.append(signature(scene, owners, paths))
print("Read source motion across all 432 mapped frames.", flush=True)
curves = list(channels(owners))
assert 125 < len(curves) < 160, len(curves)
for curve in curves:
    assert not curve.modifiers and not curve.sampled_points
    values = [curve.evaluate(sample) for _, sample in samples]
    points = curve.keyframe_points
    points.clear()
    points.add(len(samples))
    points.foreach_set("co", [v for (frame, _), value in zip(samples, values) for v in (frame, value)])
    for key in points:
        key.interpolation = "LINEAR"
    curve.update()

error = 0.0
for (frame, _), baseline in zip(samples, expected):
    scene.frame_set(frame)
    error = max(error, float(np.max(np.abs(signature(scene, owners, paths) - baseline))))
assert error < 1e-5, error
print("Camera, spin, cuttings, wisps and fluid shader agree with source time.", error, flush=True)

# Keep existing shot cues attached to their original compositions.
for marker in scene.timeline_markers:
    original = marker.frame
    marker.frame = min(samples, key=lambda item: abs(item[1] - original))[0]
scene.timeline_markers.new("Schedule · B feature begins", frame=145)
scene.timeline_markers.new("Schedule · C feature begins", frame=313)
scene.frame_set(87)
scene.render.filepath = "//../Cache/v035/full/S05_"
bpy.ops.wm.save_as_mainfile(filepath=str(destination), relative_remap=False)
bpy.ops.wm.open_mainfile(filepath=str(destination), load_ui=False)
scene = bpy.context.scene
assert all(not lib.is_missing for lib in bpy.data.libraries)
assert digest(native) == source_hash
owners = rendered_owners(scene)
paths = active_paths(owners)
for frame in (1, 55, 87, 145, 229, 313, 352, 397, 432):
    scene.frame_set(frame)
    reopened_error = float(np.max(np.abs(signature(scene, owners, paths) - expected[frame - 1])))
    assert reopened_error < 1e-5, (frame, reopened_error)

checks, wall_margin = verify_subframes(scene, samples)
build = {
    "source": native.name, "source_sha256": source_hash,
    "native": destination.name, "native_sha256": digest(destination),
    "tool_feature_ranges_seconds": {"A": [0, 6], "B": [6, 13], "C": [13, 18]},
    "frames_at_unchanged_B_rate": [145, 313],
    "last_source_frame": 416,
    "minimum_maximum_source_frame_steps": [min(rates), max(rates)],
    "retimed_channels": len(curves), "max_evaluated_delta": error,
    "newly_sampled_effect_mesh_checks": checks,
    "minimum_sampled_wall_margin_m": wall_margin,
}
(shot / "Notes/v035-feature-timing.json").write_text(json.dumps(build, indent=2) + "\n", encoding="utf-8")
print("Native v035 reopened and clearance checked.", checks, flush=True)

output = shot / "Cache/v035/full"
output.mkdir(parents=True, exist_ok=True)
cache = shot / "Cache/v034/full"
scene.render.image_settings.file_format = "PNG"
profile = v034_render["profile"]
assert (scene.render.engine, scene.eevee.taa_render_samples, scene.eevee.use_raytracing,
        scene.render.use_compositing, scene.render.resolution_x, scene.render.resolution_y) == (
    profile["engine"], profile["samples"], profile["ray_tracing"], profile["compositing"],
    *profile["resolution"]
)
timings = {"native": destination.name, "new_frames": {}, "reused_frames": {}, "benchmark": {}}


def render(frame, path):
    scene.frame_set(frame)
    scene.render.filepath = str(path)
    for _ in range(2):
        started = perf_counter()
        bpy.ops.render.render(write_still=True)
        seconds = perf_counter() - started
        if seconds < 5:
            return seconds
        print("Over cap; retrying:", frame, seconds, flush=True)
    raise RuntimeError(f"Frame {frame} exceeds the 5-second preview limit")


scene.frame_set(229)
started = perf_counter()
bpy.ops.render.render()
timings["setup_seconds"] = perf_counter() - started
for frame in (65, 109, 229, 354, 413):
    timings["benchmark"][frame] = render(frame, output / "benchmark.png")
    print("Benchmark", frame, timings["benchmark"][frame], flush=True)
for frame, sample in samples:
    target = output / f"S05_{frame:04}.png"
    if abs(sample - round(sample)) < 1e-8:
        previous = cache / f"S05_{round(sample):04}.png"
        copyfile(previous, target)
        timings["reused_frames"][frame] = round(sample)
    else:
        timings["new_frames"][frame] = render(frame, target)
    if frame % 24 == 0:
        print("Frames", frame, "of 432", flush=True)
assert len(timings["new_frames"]) + len(timings["reused_frames"]) == 432
(output / "timings.json").write_text(json.dumps(timings, indent=2) + "\n", encoding="utf-8")
