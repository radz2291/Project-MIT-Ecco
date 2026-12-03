"""Reframe the S06 edit in-point and delay the opening measurement reveal."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter

import bpy

source = Path(bpy.data.filepath)
shot = source.parents[1]
target = shot / "Scenes/S06_reframed_measurement_opening_v014.blend"
cache = shot / "Cache/v014/opening-800x450"
cache.mkdir(parents=True, exist_ok=True)
edit_in, rejoin = 25, 77
scene = bpy.context.scene
guides = ("A guide color", "A seam")
points = "A | indexed reconstruction samples material"


def curves(owner):
    binding = owner.animation_data
    return binding.action.layers[0].strips[0].channelbag(binding.action_slot).fcurves


def curve_for(owner, path):
    return next(curve for curve in curves(owner) if curve.data_path == path)


def reveal_curve(name):
    tree = bpy.data.materials[name].node_tree
    socket = (tree.nodes["RECONSTRUCTION_PROGRESS"].outputs[0] if name == points else
              tree.nodes["SHOT_VISIBILITY"].inputs[0])
    return curve_for(tree, socket.path_from_id("default_value"))


def ease(t):
    t = min(1.0, max(0.0, t))
    return t**3 * (10 - 15*t + 6*t*t)


def weight(frame):
    return 1 - ease((frame - 50) / (rejoin - 50))


def sample(scene):
    result = {}
    camera = scene.camera
    reveal = [reveal_curve(name) for name in (*guides, points)]
    for frame in range(1, 289):
        scene.frame_set(frame)
        result[frame] = (tuple(camera.location), tuple(camera.rotation_quaternion),
                         camera.data.lens, camera.data.shift_x, camera.data.shift_y,
                         tuple(curve.evaluate(frame) for curve in reveal))
    return result


def open_target():
    bpy.ops.wm.open_mainfile(filepath=str(target), use_scripts=False)
    return bpy.context.scene


if source != target:
    assert source.name == "S06_stable-reconstruction_v013.blend" and (not target.exists() or "--refresh-preview" in sys.argv)
    expected_source = "310afaaacbf3d233cc09c69394addbc1f3de79e9a6d696f3258e528ad754cbb8"
    assert sha256(source.read_bytes()).hexdigest() == expected_source
    before = sample(scene)
    optics = scene.camera.data
    lens = curve_for(optics, "lens")
    assert all(before[f][3:5] == (0.0, 0.0) for f in range(1, rejoin + 1))
    for key in lens.keyframe_points:
        frame = round(key.co.x)
        if frame < rejoin:
            # Magnify toward the interior of the rock section while leaving the
            # physical camera move and viewing angle intact.
            change = key.co.y * .24 * weight(frame)
            key.co.y += change
            key.handle_left.y += change
            key.handle_right.y += change
    lens.update()
    for prop, amount in (("shift_x", .090), ("shift_y", .018)):
        for frame in range(1, rejoin + 1):
            setattr(optics, prop, amount * weight(frame))
            optics.keyframe_insert(prop, frame=frame)
        for key in curve_for(optics, prop).keyframe_points:
            key.interpolation = "LINEAR"
    for name, old_start, end in [(name, 10, 70) for name in guides] + [(points, 8, 76)]:
        curve = reveal_curve(name)
        original = {f: curve.evaluate(old_start + (end - old_start) *
                                     (f - edit_in) / (end - edit_in))
                    for f in range(edit_in + 1, end)}
        for key in curve.keyframe_points:
            frame = round(key.co.x)
            if frame < end:
                level = original.get(frame, 0.0)
                delta = level - key.co.y
                key.co.y = level
                key.handle_left.y += delta
                key.handle_right.y += delta
        curve.update()
    scene.frame_set(edit_in)
    scene.render.filepath = "//../Cache/v014/opening-800x450/S06_"
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(target), relative_remap=False, compress=True)
    scene = open_target()
    after = sample(scene)
    assert all(after[f][:2] == before[f][:2] for f in before)
    assert all(after[f] == before[f] for f in range(rejoin, 289))
    assert all(after[f][5] == (0.0, 0.0, 0.0) for f in range(1, edit_in + 1))
    assert all(v > 0 for v in after[edit_in + 1][5])
    assert after[70][5][:2] == before[70][5][:2] and after[76][5] == before[76][5]
    (shot / "Notes/v014-reframed-opening.json").write_text(json.dumps({
        "source": source.name, "source_sha256": expected_source,
        "native": target.name, "native_sha256": sha256(target.read_bytes()).hexdigest(),
        "edit_in": edit_in, "edit_in_seconds": 1, "matched_camera_transforms": 288,
        "matching_full_state_frames": [rejoin, 288], "sample_frames": {
            f: {"optics": after[f][2:5], "wrap": after[f][5]}
            for f in (24, 25, 26, 40, 50, 70, 76, 77)},
    }, indent=2))

assert (scene.frame_start, scene.frame_end, scene.render.fps) == (1, 288, 24)
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 800, 450, 100
scene.eevee.taa_render_samples = 4
scene.render.image_settings.file_format = "PNG"


def render(frame):
    scene.frame_set(frame)
    scene.render.filepath = str(cache / f"S06_{frame:04}.png")
    for _ in range(2):
        start = perf_counter()
        bpy.ops.render.render(write_still=True)
        elapsed = perf_counter() - start
        if elapsed < 5:
            return elapsed
    raise RuntimeError(f"Scene 6 frame {frame} exceeds the render budget")


scene.frame_set(edit_in)
bpy.ops.render.render()
marks = (25, 32, 43, 53, 65, 73, 76)
for samples in (4, 2):
    scene.eevee.taa_render_samples = samples
    try:
        times = {frame: render(frame) for frame in marks}
        if samples > 2 and max(times.values()) >= 4.65:
            continue
        break
    except RuntimeError:
        if samples == 2:
            raise
print("OPENING BENCHMARK", times, flush=True)
if "--stills-only" not in sys.argv:
    for frame in range(edit_in, rejoin):
        if frame not in times:
            times[frame] = render(frame)
(cache / "timings.json").write_text(json.dumps({"samples": samples, "seconds": times}, indent=2))
