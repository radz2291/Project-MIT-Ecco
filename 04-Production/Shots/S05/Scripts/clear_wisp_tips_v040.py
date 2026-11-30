"""Taper the four wisps that overlap the three marked groups of cuttings."""

from hashlib import file_digest
import json
from pathlib import Path
from shutil import copyfile
from time import perf_counter

import bpy
import numpy as np


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def vertices(obj, dg):
    obj = obj.evaluated_get(dg)
    co = np.empty(3 * len(obj.data.vertices), dtype=np.float32)
    obj.data.vertices.foreach_get("co", co)
    matrix = np.array(obj.matrix_world)
    return co.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3]


def projection(scene):
    matrix = np.array(scene.camera.matrix_world.inverted())
    corners = np.array([tuple(v) for v in scene.camera.data.view_frame(scene=scene)])
    corners = corners[:, :2] / -corners[:, 2, None]
    origin = corners.min(axis=0)
    scale = np.array((960, 540)) / (corners.max(axis=0) - origin)

    def project(points):
        camera = points @ matrix[:3, :3].T + matrix[:3, 3]
        assert np.all(camera[:, 2] < 0)
        return (camera[:, :2] / -camera[:, 2, None] - origin) * scale

    return project


def sphere(points):
    center = points.mean(axis=-2)
    radius = np.linalg.norm(points - center[..., None, :], axis=-1).max(axis=-1)
    return center, radius


def ring_gaps(points, rocks, project):
    rings = points.reshape(-1, 10, 3)
    centers, sizes = sphere(rings)
    pixels, widths = sphere(project(points).reshape(-1, 10, 2))
    world = np.full(len(rings), np.inf)
    screen = np.full(len(rings), np.inf)
    for rock in rocks:
        c, r = sphere(rock)
        xy, radius = sphere(project(rock))
        world = np.minimum(world, np.linalg.norm(centers - c, axis=1) - sizes - r)
        screen = np.minimum(screen, np.linalg.norm(pixels - xy, axis=1) - widths - radius)
    return screen, world


def ease(x):
    x = min(1, max(0, x))
    return x * x * (3 - 2 * x)


def make_taper(wisp_name):
    group = bpy.data.node_groups.new(f"S05 trail clearance · {wisp_name}", "GeometryNodeTree")
    group.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    group.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    nodes, links = group.nodes, group.links

    def node(kind, x, y):
        item = nodes.new(kind)
        item.location = (x, y)
        return item

    source = node("NodeGroupInput", 0, 0)
    output = node("NodeGroupOutput", 1240, 0)
    control = node("ShaderNodeValue", 0, 200)
    control.label = "Animated trail tip"
    control.outputs[0].default_value = 29
    ring = node("GeometryNodeInputNamedAttribute", 0, -240)
    ring.data_type = "FLOAT"
    ring.inputs["Name"].default_value = "s05_tip_ring"
    opacity = node("GeometryNodeInputNamedAttribute", 220, -250)
    opacity.data_type = "FLOAT"
    opacity.inputs["Name"].default_value = "wisp_opacity"
    start = node("ShaderNodeMath", 220, 0)
    start.operation = "SUBTRACT"
    start.inputs[1].default_value = 4
    fade = node("ShaderNodeMapRange", 420, 0)
    fade.interpolation_type = "SMOOTHSTEP"
    fade.inputs["To Min"].default_value = 1
    fade.inputs["To Max"].default_value = 0
    multiply = node("ShaderNodeMath", 620, 0)
    multiply.operation = "MULTIPLY"
    store = node("GeometryNodeStoreNamedAttribute", 820, 0)
    store.data_type = "FLOAT"
    store.domain = "POINT"
    store.inputs["Name"].default_value = "wisp_opacity"
    past_tip = node("ShaderNodeMath", 630, -240)
    past_tip.operation = "GREATER_THAN"
    delete = node("GeometryNodeDeleteGeometry", 1030, 0)
    delete.domain = "POINT"

    for src, dst in (
        (control.outputs[0], start.inputs[0]),
        (start.outputs[0], fade.inputs["From Min"]),
        (control.outputs[0], fade.inputs["From Max"]),
        (ring.outputs["Attribute"], fade.inputs["Value"]),
        (fade.outputs["Result"], multiply.inputs[0]),
        (opacity.outputs["Attribute"], multiply.inputs[1]),
        (source.outputs["Geometry"], store.inputs["Geometry"]),
        (multiply.outputs[0], store.inputs["Value"]),
        (ring.outputs["Attribute"], past_tip.inputs[0]),
        (control.outputs[0], past_tip.inputs[1]),
        (store.outputs["Geometry"], delete.inputs["Geometry"]),
        (past_tip.outputs[0], delete.inputs["Selection"]),
        (delete.outputs["Geometry"], output.inputs["Geometry"]),
    ):
        links.new(src, dst)
    return group, control.outputs[0]


native = Path(bpy.data.filepath)
assert native.name == "S05_outgoing-cuttings_v039.blend"
shot = native.parents[1]
candidate = shot / "Scenes/S05_clear-trail-gaps_v040.blend"
assert not candidate.exists()
source_hash = digest(native)
assert json.loads((shot / "Notes/v039-outgoing-cuttings.json").read_text())["native_sha256"] == source_hash
scene = bpy.context.scene
assert (scene.frame_start, scene.frame_end, scene.render.fps, scene.render.fps_base) == (1, 432, 24, 1)
assert not scene.render.use_motion_blur

# Screenshot frame, edit window, cutting group, screen gap in preview pixels,
# and the side of the original trail kept for each marked wisp.
cases = (
    (88, 63, 116, 1, 7, {"S05_v018_Wisp_2_2": False}),
    (208, 186, 232, 0, 7, {"S05_v018_Wisp_2_22": True, "S05_v018_Wisp_2_23": True}),
    (385, 360, 413, 2, 5, {"S05_v018_Wisp_2_7": True}),
)
changed, evidence = set(), []
for mark, first, last, cohort, min_gap, wisps in cases:
    rocks = [scene.objects[f"S05_v018_Cutting_{cohort}_{i}"] for i in range(3)]
    samples = {name: [] for name in wisps}
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        dg = bpy.context.evaluated_depsgraph_get()
        project = projection(scene)
        rock_points = [vertices(rock, dg) for rock in rocks]
        for name, reverse in wisps.items():
            points = vertices(scene.objects[name], dg)
            assert len(points) == 250, (name, frame, len(points))
            if reverse:
                points = points.reshape(25, 10, 3)[::-1].reshape(-1, 3)
            screen, world = ring_gaps(points, rock_points, project)
            overlaps = np.flatnonzero((screen < min_gap) | (world < 0.002))
            limit = float(overlaps[0]) - 0.35 if len(overlaps) else 29.0
            samples[name].append((limit, float(screen.min())))

    for name, reverse in wisps.items():
        obj = scene.objects[name]
        assert obj.data.users == 1
        attribute = obj.data.attributes.new(name="s05_tip_ring", type="FLOAT", domain="POINT")
        rings = np.arange(25, dtype=np.float32)
        attribute.data.foreach_set("value", np.repeat(rings[::-1] if reverse else rings, 10))
        modifier = obj.modifiers.new("Local clearance taper", "NODES")
        group, tip = make_taper(name)
        modifier.node_group = group
        raw = np.array([row[0] for row in samples[name]])
        indices = np.arange(len(raw))
        for index, frame in enumerate(range(first, last + 1)):
            distance = np.maximum(0, np.abs(indices - index) - 3)
            limit = min(29.0, float((raw + distance * 1.45).min()))
            envelope = ease((frame - first) / 11) * ease((last - frame) / 11)
            value = 29.0 + (limit - 29.0) * envelope
            tip.default_value = value
            tip.keyframe_insert("default_value", frame=frame)
            if value < 29 - 1e-5:
                changed.add(frame)
        animation = group.animation_data
        strip = animation.action.layers[0].strips[0]
        for curve in strip.channelbag(animation.action_slot).fcurves:
            for key in curve.keyframe_points:
                key.interpolation = "LINEAR"

        pixels, meters, faded = [], [], []
        for frame in range(mark - 5, mark + 6):
            scene.frame_set(frame)
            dg = bpy.context.evaluated_depsgraph_get()
            if not obj.evaluated_get(dg).data.polygons:
                faded.append(frame)
                continue
            screen, world = ring_gaps(vertices(obj, dg), [vertices(rock, dg) for rock in rocks],
                                      projection(scene))
            assert screen.min() >= min_gap - 0.1, (name, frame, screen.min())
            assert world.min() >= 0.00195, (name, frame, world.min())
            pixels.append(float(screen.min()))
            meters.append(float(world.min()))
        row = {
            "reference_frame": mark, "window": [first, last], "wisp": name,
            "old_reference_gap_px": samples[name][mark - first][1],
            "verified_frames": [mark - 5, mark + 5],
            "minimum_new_gap_px": min(pixels) if pixels else None,
            "minimum_new_3d_gap_m": min(meters) if meters else None,
            "fully_faded_frames": faded,
        }
        print("TRAIL GAP", row, flush=True)
        evidence.append(row)

scene.frame_set(385)
scene.render.filepath = "//../Cache/v040/full/S05_"
bpy.ops.wm.save_as_mainfile(filepath=str(candidate), relative_remap=False)
bpy.ops.wm.open_mainfile(filepath=str(candidate), load_ui=False)
scene = bpy.context.scene
assert all(not lib.is_missing for lib in bpy.data.libraries)
assert digest(native) == source_hash
record = {"source": native.name, "source_sha256": source_hash, "native": candidate.name,
          "native_sha256": digest(candidate), "targeted_frames": sorted(changed), "trail_clearance": evidence}
(shot / "Notes/v040-trail-gaps.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")

old = shot / "Cache/v039/full"
output = shot / "Cache/v040/full"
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
    raise RuntimeError(f"Frame {frame} exceeded the five-second render limit")


benchmark = {case[0]: render(case[0], output / f"mark_{case[0]:04}.png") for case in cases}
times = {}
for frame in range(1, 433):
    target = output / f"S05_{frame:04}.png"
    if frame in changed:
        times[frame] = render(frame, target)
    else:
        copyfile(old / target.name, target)
    if frame % 48 == 0:
        print("Frames", frame, "of 432", flush=True)
(output / "timings.json").write_text(json.dumps({
    "native_sha256": record["native_sha256"], "timings": times,
    "reused_frames": 432 - len(times), "benchmark": benchmark
}, indent=2) + "\n", encoding="utf-8")
