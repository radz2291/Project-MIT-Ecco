"""Give the flattened tracks their report proportions before the laptop move."""

from hashlib import sha256
import json
from math import tau
from pathlib import Path

import bpy
import numpy as np


WALL = "A | reconstructed wall beginning to open"
AMP = "B | independent amplitude"
AMP_PARENT = "Amplitude following opening edge"
RADIUS = .19
HEIGHT = 2.4
PERIMETER = tau * RADIUS


def coords(block):
    result = np.empty(len(block) * 3, dtype=np.float32)
    block.foreach_get("co", result)
    return result.reshape(-1, 3)


def update(block, positions):
    block.foreach_set("co", positions.astype(np.float32).ravel())


def key_curve(owner, name, index=0):
    anim = owner.animation_data
    strip = anim.action.layers[0].strips[0]
    return strip.channelbag(anim.action_slot).fcurves.find(name, index=index)


def rectangle(points):
    width = np.linalg.norm(points[96] - points[0])
    height = np.linalg.norm(points[-97] - points[0])
    return width, height


def array_at(scene, name):
    graph = bpy.context.evaluated_depsgraph_get()
    obj = scene.objects[name].evaluated_get(graph)
    return coords(obj.data.vertices)


source = Path(bpy.data.filepath)
assert source.name == "S06_T2_report_handoff_v028.blend"
shot = source.parents[1]
target = source.with_name("S06_matched_report_proportions_v029.blend")
assert not target.exists()
previous = json.loads((shot / "Notes/v028-t2-report-registration.json").read_text())
source_hash = sha256(source.read_bytes()).hexdigest()
assert source_hash == previous["native_sha256"]
scene = bpy.context.scene
wall = scene.objects[WALL]
echo = scene.objects[AMP]
wall_keys = wall.data.shape_keys.key_blocks
echo_keys = echo.data.shape_keys.key_blocks
landing = coords(wall_keys["Settle into laptop geometry track"].data)
echo_landing = coords(echo_keys["Laptop amplitude track"].data)
width, height = rectangle(landing)
ratio = float(width / height)
flat_width = HEIGHT * ratio
scaled_gap = HEIGHT * float(np.linalg.norm(echo_landing[0] - landing[96]) / height)
old_gap = .045
width_change = PERIMETER - flat_width

# Narrow each newly opened part of the map. The still-curled part retains its radius.
for obj in scene.objects:
    shape = getattr(obj.data, "shape_keys", None)
    if not shape or "Opening 48" not in shape.key_blocks:
        continue
    keys = shape.key_blocks
    flat = coords(keys["Opening 48"].data)
    distance = np.clip(flat[:, 0], 0, PERIMETER)
    for step in range(1, 49):
        key = keys[f"Opening {step:02}"]
        points = coords(key.data)
        progress = step / 48
        straight = np.maximum(0, distance - (1 - progress) * PERIMETER)
        points[:, 0] += width_change * (.5 * progress - straight / PERIMETER)
        update(key.data, points)

# Give the amplitude the same report-derived width and adjust its spacing.
base = echo_keys["Independent amplitude"]
amp_bounds = coords(base.data)
left, right = float(amp_bounds[:, 0].min()), float(amp_bounds[:, 0].max())
for obj in scene.objects:
    if obj.parent != scene.objects[AMP_PARENT]:
        continue
    if obj.type == "MESH":
        shape = obj.data.shape_keys
        block = shape.key_blocks[0].data if shape else obj.data.vertices
        points = coords(block)
        points[:, 0] = left + (points[:, 0] - left) * (flat_width / (right - left))
        update(block, points)
    elif obj.type == "CURVE":
        for spline in obj.data.splines:
            for point in spline.points:
                point.co.x = left + (point.co.x - left) * (flat_width / (right - left))

parent = scene.objects[AMP_PARENT]
translation = key_curve(parent, "location")
settle = key_curve(echo.data.shape_keys, echo_keys["Laptop amplitude track"].path_from_id("value"))
for key in translation.keyframe_points:
    frame = key.co.x
    if not 72 <= frame <= 236:
        continue
    remaining = 1 - settle.evaluate(frame)
    if remaining <= 0:
        continue
    progress = max(0, min(1, key.co.y / (PERIMETER * remaining) + .35))
    correction = ((scaled_gap - old_gap) - width_change * progress / 2) * remaining
    key.co.y += correction
    key.handle_left.y += correction
    key.handle_right.y += correction
translation.update()

scene.frame_set(25)
scene.render.filepath = "//../Cache/v029/wrap-preview/S06_"
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(target), relative_remap=False, compress=True)
bpy.ops.wm.open_mainfile(filepath=str(target), use_scripts=False)
scene = bpy.context.scene
checks = {}
for frame in (204, 211, 218, 225, 232, 236, 276):
    scene.frame_set(frame)
    a, b = array_at(scene, WALL), array_at(scene, AMP)
    current = {}
    for name, points in (("hole_size", a), ("amplitude", b)):
        w, h = rectangle(points)
        current[name] = float(w / h)
        assert abs(w / h - ratio) / ratio < .007, (frame, name, w / h, ratio)
    checks[frame] = current
    if frame == 276:
        assert np.max(np.abs(a - landing)) < .0002
        assert np.max(np.abs(b - echo_landing)) < .0002
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)

(shot / "Notes/v029-report-proportions.json").write_text(json.dumps({
    "source": source.name, "source_sha256": source_hash,
    "native": target.name, "native_sha256": sha256(target.read_bytes()).hexdigest(),
    "report_width_to_height": ratio, "measured_track_proportions": checks,
    "report_placement_preserved": True, "camera_and_timing_inherited": True,
}, indent=2) + "\n")
