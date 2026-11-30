"""Ease the marked cutting paths in v037, v038 (--middle), or v039 (--outgoing)."""

from hashlib import file_digest
import json
from pathlib import Path
from shutil import copyfile
import sys
from time import perf_counter

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def steel_mesh():
    vertices, faces = [], []
    for item in bpy.context.evaluated_depsgraph_get().object_instances:
        if not item.is_instance or item.parent.name != "S05 Shared BHA v008":
            continue
        obj = item.object
        if obj.type != "MESH" or obj.hide_render or not item.show_self:
            continue
        offset = len(vertices)
        vertices.extend(item.matrix_world @ v.co for v in obj.data.vertices)
        faces.extend(tuple(offset + i for i in face.vertices) for face in obj.data.polygons)
    assert faces
    return BVHTree.FromPolygons(vertices, faces)


def frame_at(frame):
    scene.frame_set(int(frame), subframe=frame - int(frame))


def clearance(world, to_reference, faces):
    outside_wall = min(0.155575 - v.xy.length for v in world)
    local = [to_reference @ v for v in world]
    if outside_wall <= 0.00025 or steel.overlap(BVHTree.FromPolygons(local, faces)):
        return None
    outside_steel = float("inf")
    for p in local:
        r = p.xy.length
        u = Vector((p.x / r, p.y / r, 0))
        hit = steel.ray_cast(Vector((0, 0, p.z)) + 0.18 * u, -u, 0.18)[0]
        if hit is not None and r < hit.xy.length:
            return None
        outside_steel = min(outside_steel, steel.find_nearest(p)[3])
    return (outside_wall, outside_steel) if outside_steel > 0.00025 else None


def edge_ease(values):
    values = np.clip(values, 0, 1)
    return values * values * (3 - 2 * values)


def screen_position(position):
    xy = world_to_camera_view(scene, scene.camera, position)
    return np.array([960 * xy.x, 540 * xy.y])


source = Path(bpy.data.filepath)
shot = source.parents[1]
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
assert args in ([], ["--middle"], ["--outgoing"])
if args == ["--outgoing"]:
    source_stem = "S05_middle-cutting_v038"
    source_note = "v038-middle-cutting"
    source_cache, output_cache = "v038", "v039"
    output_stem = "S05_outgoing-cuttings_v039"
    output_note = "v039-outgoing-cuttings"
    names = [f"S05_v018_Cutting_0_{i}" for i in range(3)]
    first, last = 293, 326
    marked_frame, core_range = 311, (302, 312)
    benchmark_frames = (294, 306, 311, 325)
elif args == ["--middle"]:
    source_stem = "S05_pad-edge-cuttings_v037"
    source_note = "v037-pad-edge"
    source_cache, output_cache = "v037", "v038"
    output_stem = "S05_middle-cutting_v038"
    output_note = "v038-middle-cutting"
    names = ["S05_v018_Cutting_0_1"]
    first, last = 196, 230
    marked_frame, core_range = 215, (204, 221)
    benchmark_frames = (197, 210, 215, 229)
else:
    source_stem = "S05_smooth-cuttings_v036"
    source_note = "v036-smooth-cuttings"
    source_cache, output_cache = "v036", "v037"
    output_stem = "S05_pad-edge-cuttings_v037"
    output_note = "v037-pad-edge"
    names = [f"S05_v018_Cutting_1_{i}" for i in range(3)]
    first, last = 51, 113
    marked_frame, core_range = 68, (62, 100)
    benchmark_frames = (52, 68, 82, 112)
assert source.stem == source_stem
candidate = shot / "Scenes" / f"{output_stem}.blend"
assert not candidate.exists()
source_hash = digest(source)
source_record = json.loads((shot / "Notes" / f"{source_note}.json").read_text(encoding="utf-8"))
assert source_record["native_sha256"] == source_hash
scene = bpy.context.scene
assert (scene.frame_start, scene.frame_end, scene.render.fps, scene.render.fps_base) == (1, 432, 24, 1)
assert not scene.render.use_motion_blur
objects = [scene.objects[name] for name in names]
root = scene.objects["S05_COMMON_AXIAL_ROTATION"]
scene.frame_set(marked_frame)
steel = steel_mesh()
reference = root.matrix_world.copy()
span = np.arange(first, last + 1)
sample_frames = [first + i / 4 for i in range((last - first) * 4 + 1)]

poses, transforms = {name: [] for name in names}, []
for f in sample_frames:
    frame_at(f)
    transforms.append(reference @ root.matrix_world.inverted())
    for obj in objects:
        poses[obj.name].append(obj.matrix_world.copy())

kernel = np.exp(-0.5 * (np.arange(-11, 12) / 3.5)**2)
kernel /= kernel.sum()
weight = edge_ease((span - first) / 9) * edge_ease((last - span) / 9)
changed = set()
record = {}
for obj in objects:
    frames = poses[obj.name]
    centers = np.array([mat.translation[:] for mat in frames[::4]])
    xy = centers[:, :2]
    filtered = np.stack([np.convolve(np.pad(xy[:, axis], 11, mode="reflect"), kernel, mode="valid")
                         for axis in (0, 1)], axis=1)
    offset = (filtered - xy) * weight[:, None]
    faces = [tuple(face.vertices) for face in obj.data.polygons]

    # A small outward lift leaves room for the curved path at the pad tip.
    # Use the lowest safe amount and apply it over the same tapered interval.
    for lift in (0, 0.0005, 0.001, 0.0015, 0.002, 0.003):
        radial = xy / np.linalg.norm(xy, axis=1)[:, None]
        delta = offset + radial * (weight * lift)[:, None]
        checks = []
        for i, (pose, transform) in enumerate(zip(frames, transforms)):
            base, remainder = divmod(i, 4)
            adjustment = delta[base]
            if remainder:
                adjustment = adjustment + (delta[base + 1] - adjustment) * (remainder / 4)
            world_delta = Vector((*adjustment, 0))
            world = [pose @ v.co + world_delta for v in obj.data.vertices]
            margins = clearance(world, transform, faces)
            if margins is None:
                break
            checks.append(margins)
        else:
            break
    else:
        raise RuntimeError(f"No clear curved path for {obj.name}")

    before, after = [], []
    for frame, center, adjustment in zip(span, centers, delta):
        scene.frame_set(int(frame))
        before.append(screen_position(Vector(center)))
        after.append(screen_position(Vector(center) + Vector((*adjustment, 0))))
    before_step = np.linalg.norm(np.diff(before, n=2, axis=0), axis=1)
    after_step = np.linalg.norm(np.diff(after, n=2, axis=0), axis=1)
    core = (span[1:-1] >= core_range[0]) & (span[1:-1] <= core_range[1])
    before_peak, after_peak = float(before_step[core].max()), float(after_step[core].max())
    assert after_peak < 0.55 * before_peak, (obj.name, before_peak, after_peak)

    anim = obj.animation_data
    slot = anim.action.layers[0].strips[0].channelbag(anim.action_slot)
    inverse_parent = obj.parent.matrix_world.to_3x3().inverted()
    for axis in (0, 1):
        curve = next(fc for fc in slot.fcurves if fc.data_path == "location" and fc.array_index == axis)
        for frame, adjustment in zip(span, delta):
            if not np.any(adjustment):
                continue
            key = curve.keyframe_points[frame - 1]
            assert abs(key.co.x - frame) < 1e-6
            key.co.y += (inverse_parent @ Vector((*adjustment, 0)))[axis]
            changed.add(int(frame))
        curve.update()
    record[obj.name] = {
        "peak_screen_step_change_before_pixels_per_frame_squared": before_peak,
        "peak_screen_step_change_after_pixels_per_frame_squared": after_peak,
        "maximum_move_m": float(np.linalg.norm(delta, axis=1).max()),
        "outward_lift_m": lift,
        "clearance_samples": len(checks),
        "minimum_wall_m": min(row[0] for row in checks),
        "minimum_steel_vertex_distance_m": min(row[1] for row in checks),
    }
    print("PAD EDGE", obj.name, record[obj.name], flush=True)

scene.frame_set(marked_frame)
scene.render.filepath = f"//../Cache/{output_cache}/full/S05_"
bpy.ops.wm.save_as_mainfile(filepath=str(candidate), relative_remap=False)
bpy.ops.wm.open_mainfile(filepath=str(candidate), load_ui=False)
scene = bpy.context.scene
assert all(not library.is_missing for library in bpy.data.libraries)
assert digest(source) == source_hash
evidence = {
    "source": source.name, "source_sha256": source_hash,
    "native": candidate.name, "native_sha256": digest(candidate),
    "marked_frame_match": marked_frame,
    "targeted_frames": sorted(changed),
    "step_measurement_range": core_range,
    "cuttings": record,
    "quarter_frame_spacing": 0.25,
}
(shot / "Notes" / f"{output_note}.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")

old = shot / "Cache" / source_cache / "full"
output = shot / "Cache" / output_cache / "full"
output.mkdir(parents=True, exist_ok=True)
scene.render.image_settings.file_format = "PNG"
assert (scene.render.resolution_x, scene.render.resolution_y, scene.eevee.taa_render_samples) == (960, 540, 4)
bpy.ops.render.render()


def render(frame, path):
    scene.frame_set(frame)
    scene.render.filepath = str(path)
    for _ in range(2):
        started = perf_counter()
        bpy.ops.render.render(write_still=True)
        seconds = perf_counter() - started
        if seconds < 5:
            return seconds
    raise RuntimeError(f"Frame {frame} exceeds the five-second frame limit")


benchmark = {frame: render(frame, output / "benchmark.png") for frame in benchmark_frames}
times = {}
for frame in range(1, 433):
    path = output / f"S05_{frame:04}.png"
    if frame in changed:
        times[frame] = render(frame, path)
    else:
        copyfile(old / path.name, path)
print("Rendered", len(times), "frames; reused", 432 - len(times), flush=True)
(output / "timings.json").write_text(json.dumps({
    "native_sha256": evidence["native_sha256"], "timings": times,
    "reused_frames": 432 - len(times), "benchmark": benchmark
}, indent=2) + "\n", encoding="utf-8")
