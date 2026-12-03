"""Advance the report handoff while retaining camera and track registration."""

from hashlib import sha256
import json
from pathlib import Path

import bpy


RAMP_START, RAMP_END = 174, 219
ADVANCE = 18
WALL = "A | reconstructed wall beginning to open"
PAPER = "Screen paper"


def time_at(frame):
    t = min(1.0, max(0.0, (frame - RAMP_START) / (RAMP_END - RAMP_START)))
    return frame + ADVANCE * t**3 * (10 + t * (-15 + 6*t))


def destination_frame(source_frame):
    if source_frame <= RAMP_START:
        return source_frame
    if source_frame >= RAMP_END + ADVANCE:
        return source_frame - ADVANCE
    low, high = RAMP_START, RAMP_END
    for _ in range(24):
        middle = (low + high) / 2
        if time_at(middle) < source_frame:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def curves(action):
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                yield from bag.fcurves


def old_frame(scene, frame):
    whole = int(frame)
    scene.frame_set(whole, subframe=frame - whole)


def state(scene):
    wall = scene.objects[WALL]
    paper = scene.objects[PAPER]
    camera = scene.camera
    return [
        *camera.location, *camera.rotation_quaternion,
        camera.data.lens, camera.data.shift_x, camera.data.shift_y,
        wall.data.shape_keys.key_blocks["Settle into laptop geometry track"].value,
        paper.material_slots[0].material.node_tree.nodes["SHOT_VISIBILITY"].inputs[0].default_value,
        scene.objects["Laptop base"].material_slots[0].material.node_tree.nodes["SHOT_VISIBILITY"].inputs[0].default_value,
        float(paper.hide_render),
    ]


source = Path(bpy.data.filepath)
assert source.name == "S06_matched_report_proportions_v029.blend"
shot = source.parents[1]
target = source.with_name("S06_earlier_laptop_reveal_v030.blend")
assert not target.exists()
source_hash = sha256(source.read_bytes()).hexdigest()
assert source_hash == json.loads((shot / "Notes/v029-report-proportions.json").read_text())["native_sha256"]
scene = bpy.context.scene
assert len(bpy.data.scenes) == 1
assert (scene.frame_start, scene.frame_end, scene.render.fps) == (1, 288, 24)
checks = (140, 173, 174, 185, 195, 202, 208, 216, 219, 240, 258, 270, 288)
expected = {}
for frame in checks:
    old_frame(scene, min(time_at(frame), 288))
    expected[frame] = state(scene)

changed = 0
for action in bpy.data.actions:
    if action.library or action.users == 0:
        continue
    for curve in curves(action):
        if not any(key.co.x > RAMP_START for key in curve.keyframe_points):
            continue
        for key in curve.keyframe_points:
            position = key.co.x
            left, right = key.handle_left.x, key.handle_right.x
            key.co.x = destination_frame(position)
            key.handle_left.x = destination_frame(left)
            key.handle_right.x = destination_frame(right)
        curve.update()
        changed += 1

scene.frame_set(25)
scene.render.filepath = "//../Cache/v030/wrap-preview/S06_"
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(target), relative_remap=False, compress=True)
bpy.ops.wm.open_mainfile(filepath=str(target), use_scripts=False)
scene = bpy.context.scene
assert all(Path(bpy.path.abspath(library.filepath)).is_file() for library in bpy.data.libraries)
actual = {}
for frame in checks:
    scene.frame_set(frame)
    result = state(scene)
    difference = max(abs(a-b) for a, b in zip(result, expected[frame]))
    assert difference < (.018 if RAMP_START < frame < RAMP_END else .00001), (frame, difference)
    actual[frame] = {
        "source_time": time_at(frame),
        "map_landing_progress": result[10],
        "report_opacity": result[11],
        "laptop_opacity": result[12],
    }

(shot / "Notes/v030-earlier-laptop-reveal.json").write_text(json.dumps({
    "source": source.name, "source_sha256": source_hash,
    "native": target.name, "native_sha256": sha256(target.read_bytes()).hexdigest(),
    "closed_cylinder_and_wrap_unchanged_through": RAMP_START,
    "ramp": [RAMP_START, RAMP_END], "advance_frames": ADVANCE,
    "retimed_local_curves": changed, "cues": actual, "scene_end": 288,
}, indent=2) + "\n")
