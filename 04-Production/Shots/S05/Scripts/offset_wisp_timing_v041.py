"""Search for a timing offset that separates intact wisps from cuttings."""

from hashlib import file_digest
import json
from pathlib import Path
import sys
from time import perf_counter

import bpy
from mathutils import Matrix
import numpy as np


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def vertices(obj):
    data = obj.data
    co = np.empty(3 * len(data.vertices), dtype=np.float32)
    data.vertices.foreach_get("co", co)
    matrix = np.array(obj.matrix_world)
    return co.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3]


def sphere(points):
    center = points.mean(axis=-2)
    radius = np.linalg.norm(points - center[..., None, :], axis=-1).max(axis=-1)
    return center, radius


def project(points, camera, origin, scale):
    xyz = points @ camera[:3, :3].T + camera[:3, 3]
    return (xyz[:, :2] / -xyz[:, 2, None] - origin) * scale


def gaps(xyz, scene_frame, rock_indices):
    camera, origin, scale = cameras[scene_frame]
    projected = project(xyz, camera, origin, scale)
    ring, radius = sphere(xyz.reshape(-1, 10, 3))
    xy, width = sphere(projected.reshape(-1, 10, 2))
    # Check flow in the frame against rock silhouettes as well as separation
    # in the annulus. The figures are conservative bounds around the meshes.
    visible = ((xy >= (-20, -20)) & (xy <= (980, 560))).all(axis=1)
    active = ring[:, 2] > -1.43
    visible &= active
    rock_xy, rock_width = rock_screen[scene_frame]
    rock_c, rock_radius = rock_world[scene_frame]
    spread = np.linalg.norm(xy[:, None] - rock_xy[rock_indices], axis=2)
    pixel = spread - width[:, None] - rock_width[rock_indices]
    pixel[~visible] = np.inf
    space = np.linalg.norm(ring[:, None] - rock_c[rock_indices], axis=2)
    space -= radius[:, None] + rock_radius[rock_indices]
    space[~active] = np.inf
    return float(pixel.min()), float(space.min())


def turn(xyz, angle):
    c, s = np.cos(angle), np.sin(angle)
    return xyz @ np.array(((c, s, 0), (-s, c, 0), (0, 0, 1)))


def ease(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def proposed_path(name, frame, source_frame):
    i = int(source_frame)
    mix = source_frame - i
    j = min(431, i + 1)
    xyz = (1 - mix) * tracks[name][i] + mix * tracks[name][j]
    old_spin = (1 - mix) * spins[i] + mix * spins[j]
    return turn(xyz, spins[frame] - old_spin)


def forward_time(frames, shift):
    """Keep advancing at the edge of the timeline for lead and lag offsets."""
    width = max(33, int(abs(shift) * 1.75))
    ramp = ease(frames / width) if shift < 0 else ease((431 - frames) / width)
    return frames + shift * ramp


native = Path(bpy.data.filepath)
assert native.name == "S05_outgoing-cuttings_v039.blend"
shot = native.parents[1]
candidate = shot / "Scenes/S05_offset-trails_v041.blend"
assert not candidate.exists()
source_hash = digest(native)
assert json.loads((shot / "Notes/v039-outgoing-cuttings.json").read_text())["native_sha256"] == source_hash
scene = bpy.context.scene
assert (scene.frame_start, scene.frame_end, scene.render.fps, scene.render.fps_base) == (1, 432, 24, 1)
assert not scene.render.use_motion_blur

cases = [
    (88, 1, ("S05_v018_Wisp_2_2",)),
    (208, 0, ("S05_v018_Wisp_2_22", "S05_v018_Wisp_2_23")),
    (385, 2, ("S05_v018_Wisp_2_7",)),
]
names = [name for _, _, group in cases for name in group]
wisps = [scene.objects[name] for name in names]
modifiers = [(modifier, modifier.show_viewport) for obj in wisps for modifier in obj.modifiers]
for modifier, _ in modifiers:
    modifier.show_viewport = False
rocks = [scene.objects[f"S05_v018_Cutting_{group}_{index}"] for group in range(3) for index in range(3)]
root = scene.objects["S05_COMMON_AXIAL_ROTATION"]
cameras, rock_world, rock_screen = [], [], []
tracks = {name: [] for name in names}
spins = []
for f in range(1, 433):
    scene.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    camera = np.array(scene.camera.matrix_world.inverted())
    corners = np.array([tuple(p) for p in scene.camera.data.view_frame(scene=scene)])
    corners = corners[:, :2] / -corners[:, 2, None]
    origin = corners.min(axis=0)
    scale = np.array((960, 540)) / (corners.max(axis=0) - origin)
    cameras.append((camera, origin, scale))
    points = [vertices(obj.evaluated_get(dg)) for obj in rocks]
    rock_world.append(tuple(np.array(a) for a in zip(*(sphere(p) for p in points))))
    rock_screen.append(tuple(np.array(a) for a in zip(*(sphere(project(p, camera, origin, scale)) for p in points))))
    spins.append(root.rotation_euler.z)
    for obj in wisps:
        # Keep all rings for the timing search. The existing bit trim is
        # restored for evaluation and rendering of the candidate.
        p = vertices(obj.evaluated_get(dg))
        assert len(p) == 250, (obj.name, f, len(p))
        tracks[obj.name].append(p)
for modifier, original in modifiers:
    modifier.show_viewport = original
spins = np.array(spins)
indices = np.arange(432)
chosen = []
for mark, cohort, group in cases:
    target_rocks = np.arange(cohort * 3, cohort * 3 + 3)
    active = range(mark - 16, 432 if mark == 385 else mark + 17)
    core = range(mark - 8, mark + 9)
    before = min(gaps(tracks[name][mark - 1], mark - 1, target_rocks)[0] for name in group)
    choices = []
    for shift in [n for n in range(-32, 33) if n]:
        # A positive offset shows a later wisp pose (slightly ahead).
        # Ease to source time at the shot boundaries to keep transport active.
        mapping = forward_time(indices, shift)
        if np.diff(mapping).min() < 0.12:
            continue
        pixels = min(gaps(proposed_path(name, f, mapping[f]), f, target_rocks)[0]
                     for name in group for f in active)
        if pixels < 0:
            continue
        core_gaps = [gaps(proposed_path(name, f, mapping[f]), f, target_rocks)
                     for name in group for f in core]
        if min(g[0] for g in core_gaps) < 6 or min(g[1] for g in core_gaps) < 0.003:
            continue
        # Reject an offset that brings these full wisps into another cohort
        # anywhere in the shot. Prefer the shortest qualified time shift.
        cost = 0
        for name in group:
            for f in range(0, 432, 2):
                old_pixel, old_world = gaps(tracks[name][f], f, np.arange(9))
                pixel, space = gaps(proposed_path(name, f, mapping[f]), f, np.arange(9))
                if pixel < 3 and pixel < old_pixel - 2:
                    cost += (3 - pixel)
                if space < 0 and space < old_world - 0.002:
                    cost += 80
        choices.append((cost + 18 * abs(shift), shift, pixels, float(min(g[0] for g in core_gaps)),
                        float(min(g[1] for g in core_gaps)), mapping))
    choices.sort(key=lambda row: row[0])
    print("TIMING OPTIONS", mark, "baseline gap", before, [r[:5] for r in choices[:12]], flush=True)
    assert choices, (mark, "No whole-trail timing shift cleared the marked passage")
    _, shift, pixel, core_pixel, space, mapping = choices[0]
    chosen.append((mark, cohort, group, shift, mapping, before, pixel, core_pixel, space))

if "--scan-only" in sys.argv:
    raise SystemExit(0)

def surface_tree(parent):
    from mathutils.bvhtree import BVHTree

    points, faces = [], []
    for item in bpy.context.evaluated_depsgraph_get().object_instances:
        if not item.is_instance or item.parent.name != parent:
            continue
        obj = item.object
        if obj.type != "MESH" or not item.show_self or obj.hide_render:
            continue
        start = len(points)
        points.extend(item.matrix_world @ v.co for v in obj.data.vertices)
        faces.extend(tuple(start + v for v in polygon.vertices) for polygon in obj.data.polygons)
    assert faces
    return BVHTree.FromPolygons(points, faces)


def linear_keys(animation):
    action = animation.action
    return action.layers[0].strips[0].channelbag(animation.action_slot).fcurves


scene.frame_set(208)
steel = surface_tree("S05 Shared BHA v008")
joint = surface_tree("S05 Shared uphole joint")
reference = root.matrix_world.copy()
record = []
mapping_by_name = {}
for mark, cohort, group, shift, mapping, before, pixel, core_pixel, space in chosen:
    row = {
        "reference_frame": mark, "offset_frames": shift, "offset_seconds": shift / 24,
        "trails": list(group), "previous_gap_px": before,
        "planned_minimum_gap_px": core_pixel, "planned_minimum_3d_gap_m": space,
    }
    record.append(row)
    for name in group:
        obj = scene.objects[name]
        previous_world = obj.matrix_world.copy()
        curve, = linear_keys(obj.data.shape_keys.animation_data)
        assert curve.data_path == "eval_time"
        old_values = [curve.evaluate(float(f + 1)) for f in mapping]
        assert len(curve.keyframe_points) == 432
        for i, key in enumerate(curve.keyframe_points):
            assert abs(key.co.x - (i + 1)) < 1e-6
            key.co.y = old_values[i]
        curve.update()
        # A wisp sampled at a neighbouring moment still clears the rotating
        # tool when the same change in tool angle is applied to that pose.
        pivot = bpy.data.objects.new(f"{name} · Timing alignment", None)
        scene.collection.objects.link(pivot)
        pivot.rotation_mode = "XYZ"
        obj.parent = pivot
        obj.matrix_parent_inverse = previous_world
        obj.matrix_basis = Matrix.Identity(4)
        delta = spins - np.interp(mapping, indices, spins)
        for i, angle in enumerate(delta, 1):
            pivot.rotation_euler.z = angle
            pivot.keyframe_insert("rotation_euler", index=2, frame=i)
        for fc in linear_keys(pivot.animation_data):
            for key in fc.keyframe_points:
                key.interpolation = "LINEAR"
        mapping_by_name[name] = mapping

from mathutils import Vector
from mathutils.bvhtree import BVHTree

wall_gap = float("inf")
checks = 0
measured = {row["reference_frame"]: [] for row in record}
maximum_coordinate_error = 0.0
for frame in range(432):
    scene.frame_set(frame + 1)
    dg = bpy.context.evaluated_depsgraph_get()
    transform = reference @ root.matrix_world.inverted()
    for obj in wisps:
        evaluated = obj.evaluated_get(dg)
        xyz = vertices(evaluated)
        polygons = evaluated.data.polygons
        if not polygons:
            continue
        wall_gap = min(wall_gap, float((0.155575 - np.linalg.norm(xyz[:, :2], axis=1)).min()))
        assert wall_gap > 0
        local = [transform @ Vector(p) for p in xyz]
        polygons = [tuple(poly.vertices) for poly in polygons]
        assert not steel.overlap(BVHTree.FromPolygons(local, polygons)), (obj.name, frame + 1, "steel")
        if xyz[:, 2].max() >= 2.94:
            assert not joint.overlap(BVHTree.FromPolygons(xyz.tolist(), polygons)), (obj.name, frame + 1, "joint")
        for point in local[::10]:
            rad = point.xy.length
            direction = Vector((point.x / rad, point.y / rad, 0))
            hit = steel.ray_cast(Vector((0, 0, point.z)) + 0.18 * direction, -direction, 0.18)[0]
            assert hit is None or rad > hit.xy.length - 1e-8, (obj.name, frame + 1, "inside")
        for mark, cohort, group in cases:
            if obj.name in group and abs(frame + 1 - mark) <= 8:
                assert len(xyz) == 250, (obj.name, frame, len(xyz))
                expected = proposed_path(obj.name, frame, mapping_by_name[obj.name][frame])
                maximum_coordinate_error = max(maximum_coordinate_error, float(np.abs(expected - xyz).max()))
                measured[mark].append(gaps(xyz, frame, np.arange(cohort * 3, cohort * 3 + 3)))
        checks += 1

assert maximum_coordinate_error < 0.0002, maximum_coordinate_error
for row in record:
    values = measured[row["reference_frame"]]
    row["minimum_new_gap_px"] = min(p for p, _ in values)
    row["minimum_new_3d_gap_m"] = min(d for _, d in values)
    assert row["minimum_new_gap_px"] >= 5.9 and row["minimum_new_3d_gap_m"] >= 0.0029, row
    print("VERIFIED TIMING", row, flush=True)
scene.frame_set(385)
scene.render.filepath = "//../Cache/v041/full/S05_"
bpy.ops.wm.save_as_mainfile(filepath=str(candidate), relative_remap=False)
bpy.ops.wm.open_mainfile(filepath=str(candidate), load_ui=False)
scene = bpy.context.scene
assert all(not lib.is_missing for lib in bpy.data.libraries)
assert digest(native) == source_hash
evidence = {
    "source": native.name, "source_sha256": source_hash,
    "native": candidate.name, "native_sha256": digest(candidate),
    "phase_offsets": record, "checked_mesh_frames": checks,
    "minimum_wall_m": wall_gap, "maximum_coordinate_error_m": maximum_coordinate_error,
}
(shot / "Notes/v041-offset-trails.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
output = shot / "Cache/v041/full"
output.mkdir(parents=True, exist_ok=True)
scene.render.image_settings.file_format = "PNG"
assert (scene.render.resolution_x, scene.render.resolution_y, scene.eevee.taa_render_samples) == (960, 540, 4)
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


benchmark = {frame: render(frame, output / f"mark_{frame:04}.png")
             for frame in (1, 88, 208, 307, 385, 432)}
timings = {}
for frame in range(1, 433):
    timings[frame] = render(frame, output / f"S05_{frame:04}.png")
    if frame % 48 == 0:
        print("Frames", frame, "of 432", flush=True)
(output / "timings.json").write_text(json.dumps({
    "native_sha256": evidence["native_sha256"], "timings": timings,
    "reused_frames": 0, "benchmark": benchmark
}, indent=2) + "\n", encoding="utf-8")
