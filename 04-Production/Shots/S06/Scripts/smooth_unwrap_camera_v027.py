"""Replace the camera's unwrap handoff with a continuous move."""

from hashlib import sha256
import json
from math import degrees, pi, sin
from pathlib import Path

import bpy
import numpy as np
from mathutils import Quaternion


FIRST, LAST = 114, 202
WALL = "A | reconstructed wall beginning to open"


def fcurves(owner):
    data = owner.animation_data
    return data.action.layers[0].strips[0].channelbag(data.action_slot).fcurves


def set_keys(curve, values):
    remaining = dict(values)
    for key in curve.keyframe_points:
        frame = round(key.co.x)
        if frame in remaining:
            offset = remaining.pop(frame) - key.co.y
            key.co.y += offset
            key.handle_left.y += offset
            key.handle_right.y += offset
    for frame, value in remaining.items():
        key = curve.keyframe_points.insert(frame, value, options={"FAST"})
        key.interpolation = "LINEAR"
    curve.update()


def camera_state(camera):
    return np.array((*camera.location, *camera.rotation_quaternion, camera.data.lens,
                     camera.data.shift_x, camera.data.shift_y), dtype=float)


def camera_bridge(before):
    """Match position, quaternion and their incoming and outgoing frame derivatives."""
    span = LAST - FIRST
    a, b = before[FIRST][:7], before[LAST][:7]
    va = (a - before[FIRST - 1][:7]) * span
    vb = (before[LAST + 1][:7] - b) * span
    aa = (a - 2 * before[FIRST - 1][:7] + before[FIRST - 2][:7]) * span**2
    ab = (before[LAST + 2][:7] - 2 * before[LAST + 1][:7] + b) * span**2
    coefficients = np.zeros((6, 7))
    coefficients[:3] = (a, va, aa / 2)
    coefficients[3:] = np.linalg.solve(
        ((1, 1, 1), (3, 4, 5), (6, 12, 20)),
        np.stack((b - a - va - aa / 2, vb - va - aa, ab - aa))
    )
    states = {}
    for frame in range(FIRST + 1, LAST):
        t = (frame - FIRST) / span
        state = np.array([t**i for i in range(6)]) @ coefficients
        state[3:7] /= np.linalg.norm(state[3:7])
        states[frame] = state
    return states


def screen_bounds(scene):
    graph = bpy.context.evaluated_depsgraph_get()
    camera = scene.camera.evaluated_get(graph)
    wall = scene.objects[WALL].evaluated_get(graph)
    coords = np.empty(len(wall.data.vertices) * 3, dtype=np.float32)
    wall.data.vertices.foreach_get("co", coords)
    projection = camera.calc_matrix_camera(graph, x=800, y=450)
    transform = np.array(projection @ camera.matrix_world.inverted() @ wall.matrix_world)
    clip = coords.reshape(-1, 3) @ transform[:, :3].T + transform[:, 3]
    uv = .5 + .5 * clip[:, :2] / clip[:, 3, None]
    return uv.min(axis=0), uv.max(axis=0)


def ease(t):
    return t**3 * (10 - 15 * t + 6 * t*t)


def speed_metrics(states):
    samples = [states[f] for f in range(FIRST - 1, LAST + 2)]
    travel = np.linalg.norm(np.diff([s[:3] for s in samples], axis=0), axis=1)
    turn = [degrees(Quaternion(a[3:7]).rotation_difference(Quaternion(b[3:7])).angle)
            for a, b in zip(samples, samples[1:])]
    return {"max_turn_per_frame_deg": max(turn),
            "max_turn_step_change_deg": max(abs(np.diff(turn))),
            "max_travel_per_frame_m": max(travel),
            "max_travel_step_change_m": max(abs(np.diff(travel)))}


source = Path(bpy.data.filepath)
assert source.name == "S06_overlapping_measurement_wrap_v026.blend"
shot = source.parents[1]
target = source.with_name("S06_continuous_unwrap_camera_v027.blend")
assert not target.exists()
source_hash = sha256(source.read_bytes()).hexdigest()
assert source_hash == json.loads((shot / "Notes/v026-overlapping-wrap.json").read_text())["native_sha256"]
scene = bpy.context.scene
camera = scene.camera
assert camera.rotation_mode == "QUATERNION"
before = {}
old_bounds = {}
for frame in range(1, 289):
    scene.frame_set(frame)
    before[frame] = camera_state(camera)
    if FIRST <= frame <= LAST:
        old_bounds[frame] = screen_bounds(scene)

bridge = camera_bridge(before)
for curve in fcurves(camera):
    if curve.data_path in {"location", "rotation_quaternion"}:
        index = curve.array_index + (3 if curve.data_path == "rotation_quaternion" else 0)
        set_keys(curve, {f: state[index] for f, state in bridge.items()})

# Give the rotating map a little headroom at its tallest projected size.
set_keys(fcurves(camera.data).find("lens"), {
    frame: before[frame][7] - 3.6 * sin(pi * (frame - FIRST) / (LAST - FIRST))**2
    for frame in bridge
})

# Blend the screen-space aim from the centered wrap into the report composition.
# Smooth the silhouette measurement so changes in which edge is visible cannot jerk the camera.
centers = np.array([(low + high) / 2 for low, high in old_bounds.values()])
corrections = np.zeros((LAST - FIRST + 1, 2))
for frame in bridge:
    scene.frame_set(frame)
    low, high = screen_bounds(scene)
    t = (frame - FIRST) / (LAST - FIRST)
    desired = (1 - ease(t)) * centers[0] + ease(t) * centers[-1]
    observed = (low + high) / 2
    corrections[frame - FIRST] = (observed - desired) * (1, 450 / 800)
window = np.array((1, 4, 10, 16, 19, 16, 10, 4, 1), dtype=float)
window /= window.sum()
for index, field in enumerate(("shift_x", "shift_y")):
    smoothed = np.convolve(corrections[:, index], window, mode="same")
    curve = fcurves(camera.data).find(field)
    values = {frame: before[frame][8 + index] + smoothed[frame - FIRST] *
              ease(min(1, (frame - FIRST) / 9, (LAST - frame) / 9))
              for frame in bridge}
    values[FIRST], values[LAST] = before[FIRST][8 + index], before[LAST][8 + index]
    set_keys(curve, values)

scene.frame_set(25)
scene.render.filepath = "//../Cache/v027/wrap-preview/S06_"
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(target), relative_remap=False, compress=True)
bpy.ops.wm.open_mainfile(filepath=str(target), use_scripts=False)
scene = bpy.context.scene
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
after = {}
samples = {}
for frame in range(1, 289):
    scene.frame_set(frame)
    after[frame] = camera_state(scene.camera)
    if frame <= FIRST or frame >= LAST:
        assert np.array_equal(after[frame], before[frame]), frame
    if FIRST <= frame <= LAST:
        low, high = screen_bounds(scene)
        assert np.all(low > .025) and np.all(high < .975), (frame, low, high)
        if frame in (114, 121, 132, 145, 156, 169, 182, 194, 202):
            samples[frame] = {"before_center": np.mean(old_bounds[frame], axis=0).tolist(),
                              "after_center": ((low + high) / 2).tolist(),
                              "framing_bounds": [low.tolist(), high.tolist()]}
old_speed, new_speed = speed_metrics(before), speed_metrics(after)
assert new_speed["max_turn_step_change_deg"] < old_speed["max_turn_step_change_deg"]
assert new_speed["max_travel_step_change_m"] < old_speed["max_travel_step_change_m"]

(shot / "Notes/v027-continuous-unwrap-camera.json").write_text(json.dumps({
    "source": source.name, "source_sha256": source_hash,
    "native": target.name, "native_sha256": sha256(target.read_bytes()).hexdigest(),
    "camera_bridge": [FIRST, LAST], "unchanged_frames": [[1, FIRST], [LAST, 288]],
    "motion_before": old_speed, "motion_after": new_speed, "framing_samples": samples,
}, indent=2) + "\n")
