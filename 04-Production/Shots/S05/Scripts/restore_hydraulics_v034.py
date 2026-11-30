"""Re-stage the authored S05 transport on visible sides of the corrected tool."""

import hashlib
import json
from math import hypot, radians
from pathlib import Path
from time import perf_counter

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def tree_from_instances(depsgraph, parent_name):
    vertices, faces = [], []
    for instance in depsgraph.object_instances:
        if not instance.is_instance or instance.parent.name != parent_name:
            continue
        obj = instance.object
        if obj.type != "MESH" or obj.hide_render or not instance.show_self:
            continue
        offset = len(vertices)
        vertices.extend(instance.matrix_world @ v.co for v in obj.data.vertices)
        faces.extend(tuple(offset + i for i in poly.vertices) for poly in obj.data.polygons)
    assert faces, parent_name
    return BVHTree.FromPolygons(vertices, faces)


def clear_view(point):
    screen = world_to_camera_view(scene, scene.camera, point)
    if screen.z <= 0 or not (0.03 < screen.x < 0.97 and 0.04 < screen.y < 0.96):
        return False
    local = to_reference @ point
    ray = local - eye
    return steel.ray_cast(eye, ray.normalized(), ray.length - 0.001)[0] is None


def outside_radius(point):
    r = point.xy.length
    radial = Vector((point.x / r, point.y / r, 0))
    hit = steel.ray_cast(Vector((0, 0, point.z)) + 0.18 * radial, -radial, 0.18)[0]
    return r - hit.xy.length if hit is not None else r


def effect_points(obj, depsgraph):
    evaluated = obj.evaluated_get(depsgraph)
    vertices = np.empty(3 * len(evaluated.data.vertices), dtype=np.float32)
    evaluated.data.vertices.foreach_get("co", vertices)
    matrix = np.array(evaluated.matrix_world, dtype=np.float64)
    points = vertices.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3]
    return points


def place(obj, phase):
    obj.parent = phase_parents[phase]


shot = Path(__file__).resolve().parents[1]
source = shot / "Scenes/S05_straight-sub_v033.blend"
output = shot / "Scenes/S05_straight-sub_hydraulics_v034.blend"
assert Path(bpy.data.filepath).resolve() == source and not output.exists()
original_hash = digest(source)
scene = bpy.context.scene
assembly = scene.objects["S05 Shared BHA v008"]
spin = assembly.parent
fixed_joint = scene.objects["S05 Shared uphole joint"]
effects = bpy.data.collections["S05_v018_ContinuousHydraulics"]
rocks = sorted((o for o in effects.objects if "Cutting" in o.name), key=lambda o: o.name)
wisps = sorted((o for o in effects.objects if "Wisp" in o.name), key=lambda o: o.name)
assert (len(rocks), len(wisps)) == (9, 70)
scene.frame_set(205)
depsgraph = bpy.context.evaluated_depsgraph_get()
steel = tree_from_instances(depsgraph, assembly.name)
joint = tree_from_instances(depsgraph, fixed_joint.name)
reference = spin.matrix_world.copy()
old_parent = rocks[0].parent
phases = [Matrix.Rotation(radians(degrees), 4, "Z") for degrees in (0, 120, 240)]
phase_parents = [old_parent]
for degrees, rotation in zip((120, 240), phases[1:]):
    parent = bpy.data.objects.new(f"S05 hydraulic passage {degrees} degrees", None)
    scene.collection.objects.link(parent)
    parent.matrix_world = rotation @ old_parent.matrix_world
    phase_parents.append(parent)

# Rotate whole trajectories around the three pad passages. Picking a fixed
# passage per cutting cohort keeps the same fragments together from entry
# to exit and retains the original longitudinal motion and pad deflection.
scores = {o.name: [0, 0, 0] for o in rocks + wisps}
sample_frames = range(1, 433, 4)
for frame in sample_frames:
    scene.frame_set(frame)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    to_reference = reference @ spin.matrix_world.inverted()
    eye = to_reference @ scene.camera.matrix_world.translation
    for obj in rocks:
        point = obj.matrix_world.translation
        for phase, rotation in enumerate(phases):
            scores[obj.name][phase] += int(clear_view(rotation @ point))
    for obj in wisps:
        points = effect_points(obj, depsgraph)
        if len(points) < 20:
            continue
        for fraction in (0.2, 0.5, 0.8):
            point = Vector(points[int(fraction * len(points))])
            for phase, rotation in enumerate(phases):
                scores[obj.name][phase] += int(clear_view(rotation @ point))

chosen = {}
for i in range(0, len(rocks), 3):
    group = rocks[i:i + 3]
    phase = max(range(3), key=lambda k: sum(scores[o.name][k] for o in group))
    for obj in group:
        chosen[obj.name] = phase
        place(obj, phase)

# Keep the supply distributed. Select the foreground passage for the main
# authored stream. Other streams add depth at their original clocking.
for obj in wisps:
    route = int(obj.name.split("_")[-2])
    phase = max(range(3), key=scores[obj.name].__getitem__) if route == 2 else 0
    chosen[obj.name] = phase
    place(obj, phase)

trail = wisps[0].data.materials[0]
assert all(o.data.materials[0] == trail for o in wisps)
nodes = trail.node_tree.nodes
links = trail.node_tree.links
diffuse = nodes["Diffuse BSDF"]
blend = nodes["Mix Shader"]
warmth = nodes.new("ShaderNodeEmission")
warmth.label = "Warm tracer fill under production light"
warmth.inputs["Color"].default_value = (1.0, 0.48, 0.035, 1.0)
warmth.inputs["Strength"].default_value = 1.1
soft = nodes.new("ShaderNodeMixShader")
soft.inputs[0].default_value = 0.48
links.new(diffuse.outputs[0], soft.inputs[1])
links.new(warmth.outputs[0], soft.inputs[2])
links.new(soft.outputs[0], blend.inputs[2])
opacity = nodes.new("ShaderNodeMath")
opacity.operation = "MULTIPLY"
opacity.use_clamp = True
opacity.inputs[1].default_value = 1.65
links.new(blend.inputs[0].links[0].from_socket, opacity.inputs[0])
links.new(opacity.outputs[0], blend.inputs[0])
for name, color in {
    "Body": (0.58, 0.27, 0.045, 1),
    "Light": (0.94, 0.56, 0.17, 1),
    "Dark": (0.19, 0.082, 0.022, 1),
}.items():
    shader = bpy.data.materials[f"S05_v018_Mineral{name}"].node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = color
fluid = scene.objects["S05_v018_AnnularFluidDomain"]
fluid.data.materials[0].node_tree.nodes["v017_FogStrength_44percent"].inputs[1].default_value = 0.34

# Test the continuous cohort and each finite wisp against the actual v033
# assembly in its rigid spin frame, the fixed joint, and the bore radius.
# Keep a wisp in its original passage if a re-clocked route fails.
def verify(owner_list):
    failed = {}
    margin = [float("inf"), float("inf")]
    steps = {}
    previous = {}
    for frame in range(1, 433):
        scene.frame_set(frame)
        depsgraph = bpy.context.evaluated_depsgraph_get()
        transform = np.array(reference @ spin.matrix_world.inverted())
        for obj in owner_list:
            if obj.name in failed:
                continue
            points = effect_points(obj, depsgraph)
            if not len(points):
                continue
            wall = float(np.min(0.155575 - np.linalg.norm(points[:, :2], axis=1)))
            local = points @ transform[:3, :3].T + transform[:3, 3]
            if obj in rocks:
                center = obj.matrix_world.translation
                if obj.name in previous:
                    step = center.z - previous[obj.name]
                    steps[obj.name] = min(steps.get(obj.name, step), step)
                previous[obj.name] = center.z
                probes = [(Vector(p), 0) for p in local]
                faces = [tuple(p.vertices) for p in obj.data.polygons]
                intersects = steel.overlap(BVHTree.FromPolygons(local.tolist(), faces))
            else:
                mesh = obj.evaluated_get(depsgraph).data
                faces = [tuple(p.vertices) for p in mesh.polygons]
                if not faces:
                    continue
                intersects = steel.overlap(BVHTree.FromPolygons(local.tolist(), faces))
                probes = [(Vector(p), 0) for p in local[::5]]
            signed = min(min(outside_radius(point), steel.find_nearest(point)[3] - radius)
                         for point, radius in probes)
            if np.max(points[:, 2]) >= 2.94:
                fixed = min(joint.find_nearest(Vector(p))[3] for p in points)
                signed = min(signed, fixed)
            if wall <= 0 or signed <= 0 or intersects:
                failed[obj.name] = [frame, wall, signed, bool(intersects)]
            margin[0] = min(margin[0], signed)
            margin[1] = min(margin[1], wall)
    return failed, margin, steps


def repair_cutting(obj):
    """Add the smallest feasible outward correction along the original track."""
    offsets = np.zeros(432)
    points_by_frame = []
    faces = [tuple(p.vertices) for p in obj.data.polygons]
    for frame in range(1, 433):
        scene.frame_set(frame)
        depsgraph = bpy.context.evaluated_depsgraph_get()
        points = effect_points(obj, depsgraph)
        transform = np.array(reference @ spin.matrix_world.inverted())
        local = points @ transform[:3, :3].T + transform[:3, 3]
        center = obj.matrix_world.translation
        radial = np.array([center.x, center.y, 0]) / center.xy.length
        local_radial = transform[:3, :3] @ radial
        points_by_frame.append(center.copy())
        for offset in np.arange(0, 0.025, 0.0005):
            trial = local + local_radial * offset
            if np.linalg.norm((points + radial * offset)[:, :2], axis=1).max() > 0.154575:
                break
            if min(outside_radius(Vector(p)) for p in trial) < 0.0008:
                continue
            if steel.overlap(BVHTree.FromPolygons(trial.tolist(), faces)):
                continue
            offsets[frame - 1] = offset
            break
        else:
            return False
        if offset > 0 and offsets[frame - 1] == 0:
            return False
    # Ease into and out of the required detour over adjacent frames.
    envelope = np.maximum.reduce([
        np.maximum(0, np.roll(offsets, shift) * (1 - abs(shift) / 10))
        for shift in range(-9, 10)
    ])
    envelope[:9] = np.maximum(envelope[:9], offsets[:9])
    inverse = obj.parent.matrix_world.inverted()
    animation = obj.animation_data
    channels = animation.action.layers[0].strips[0].channelbag(animation.action_slot)
    for axis in (0, 1):
        curve = next(fc for fc in channels.fcurves
                     if fc.data_path == "location" and fc.array_index == axis)
        for key in curve.keyframe_points:
            i = round(key.co.x) - 1
            center = points_by_frame[i]
            target = center + Vector((center.x, center.y, 0)).normalized() * envelope[i]
            key.co.y = (inverse @ target)[axis]
        curve.update()
    return True


# Use the final displayed wisp mesh, including its existing bit-side trim.
print("PASSAGE CHOICE", {o.name: (chosen[o.name], scores[o.name]) for o in rocks}, flush=True)
margins, steps = [float("inf")] * 2, {}
adjusted_rocks = []
for index in range(0, len(rocks), 3):
    group = rocks[index:index + 3]
    ranked = sorted(range(3), key=lambda k: -sum(scores[o.name][k] for o in group))
    for phase in ranked:
        for obj in group:
            place(obj, phase)
        failures, group_margins, group_steps = verify(group)
        if not failures:
            break
        print("COHORT REJECTED", phase * 120, failures, flush=True)
    if failures:
        phase = ranked[0]
        for obj in group:
            place(obj, phase)
        failures, _, _ = verify(group)
        for obj in group:
            if obj.name in failures:
                assert repair_cutting(obj), ("No radial repair", obj.name)
                adjusted_rocks.append(obj.name)
        failures, group_margins, group_steps = verify(group)
        assert not failures, failures
    for obj in group:
        chosen[obj.name] = phase
    margins = [min(a, b) for a, b in zip(margins, group_margins)]
    steps.update(group_steps)
assert min(steps.values()) > 0, steps
print("ROCK CLEARANCE", margins, flush=True)
failed_wisps, wisp_margins, _ = verify(wisps)
fallback_wisps = [obj for obj in wisps if obj.name in failed_wisps and chosen[obj.name]]
for obj in fallback_wisps:
    obj.parent = old_parent
    chosen[obj.name] = 0
retry_failed, retry_margins, _ = verify(fallback_wisps) if fallback_wisps else ({}, [], {})
hidden_wisps = (set(failed_wisps) - {obj.name for obj in fallback_wisps}) | set(retry_failed)
for name in hidden_wisps:
    scene.objects[name].hide_render = True
    scene.objects[name].hide_set(True)
print("WISP CLEARANCE", failed_wisps, retry_failed, sorted(hidden_wisps), flush=True)

scene.frame_set(205)
scene.render.filepath = "//../Cache/v034/S05_"
scene["s05_hydraulics_v034"] = "Corrected orientation. Authored uphole tracks moved into visible pad passages."
assert digest(source) == original_hash
bpy.ops.wm.save_as_mainfile(filepath=str(output), relative_remap=False)
evidence = {
    "source": source.name, "source_sha256": original_hash,
    "native": output.name, "native_sha256": digest(output),
    "sampled_rock_frames": 432,
    "rock_tracks_with_radial_detour": adjusted_rocks,
    "rock_clearance_m": {"steel": margins[0], "borehole": margins[1]},
    "minimum_upward_cutting_step_m": min(steps.values()),
    "sampled_wisp_frames": 432,
    "visible_wisps": len(wisps) - len(hidden_wisps),
    "suppressed_wisps": sorted(hidden_wisps),
    "wisp_clearance_rejections": failed_wisps,
    "phase_degrees": {name: 120 * phase for name, phase in chosen.items()},
    "camera_clear_samples": {name: {"original": score[0], "v034": score[chosen[name]]}
                             for name, score in scores.items()},
}
(shot / "Notes/v034-hydraulics.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")

cache = shot / "Cache/v034"
cache.mkdir(exist_ok=True)
timings = {}
for frame in (55, 140, 205, 260, 329, 400):
    scene.frame_set(frame)
    scene.render.filepath = str(cache / f"review_{frame:04}.png")
    started = perf_counter()
    bpy.ops.render.render(write_still=True)
    timings[frame] = perf_counter() - started
    print("REVIEW", frame, timings[frame], flush=True)
(cache / "review-timings.json").write_text(json.dumps(timings, indent=2) + "\n", encoding="utf-8")
