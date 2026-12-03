"""Track from the tool's upper side, then pull back around a fixed subject."""
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

source = Path(bpy.data.filepath)
shot = source.parents[1]
target = shot / "Scenes/S06_smooth_tracking_pullback_v016.blend"
cache = shot / "Cache/v016/pullback-preview"
cache.mkdir(parents=True, exist_ok=True)
scene = bpy.context.scene
first, centered, release, rejoin = 25, 74, 124, 146
width, height = 800, 450
marks = (97, 109, 26, 41, 57, 74, 125, 145)


def ease(t):
    t = min(1.0, max(0.0, t))
    return t**3 * (10 - 15*t + 6*t*t)


def axis_projection(scene):
    wall = scene.objects["A | reconstructed wall beginning to open"]
    return [world_to_camera_view(scene, scene.camera, wall.matrix_world @ Vector((0, 0, z))).xy
            for z in (-1.2, 1.2)]


def camera_state(scene):
    camera = scene.camera
    data = camera.data
    return (tuple(camera.location), tuple(camera.rotation_quaternion), data.lens,
            data.shift_x, data.shift_y)


def fcurves(owner):
    data = owner.animation_data
    return data.action.layers[0].strips[0].channelbag(data.action_slot).fcurves


if source != target:
    assert source.name == "S06_reframed_measurement_opening_v014.blend" and not target.exists()
    original = {}
    for frame in range(1, 289):
        scene.frame_set(frame)
        original[frame] = camera_state(scene)
    scene.frame_set(first)
    a, b = axis_projection(scene)
    opening_center = (a + b) / 2
    middle = Vector((.5, .5))
    data = scene.camera.data
    lens_curve = next(c for c in fcurves(data) if c.data_path == "lens")
    start_lens = original[first][2]
    for key in lens_curve.keyframe_points:
        frame = round(key.co.x)
        if first < frame < rejoin:
            # Hold the close tracking lens, then unwind it across the pullback.
            # The clean source lens is 48 mm after its opening correction fades.
            lens = start_lens + (original[110][2] - start_lens) * ease((frame - 42) / (110 - 42))
            if frame >= 110:
                lens = original[frame][2]
            offset = lens - key.co.y
            key.co.y += offset
            key.handle_left.y += offset
            key.handle_right.y += offset
    lens_curve.update()

    for frame in range(first + 1, rejoin + 1):
        scene.frame_set(frame)
        baseline = Vector(original[frame][3:])
        data.shift_x, data.shift_y = baseline
        a, b = axis_projection(scene)
        uncorrected = (a + b) / 2
        desired = opening_center.lerp(middle, ease((frame - first) / (centered - first)))
        dx, dy = uncorrected - desired
        weight = 1 - ease((frame - release) / (rejoin - release))
        shift = baseline + Vector((dx, dy * height / width)) * weight
        data.shift_x, data.shift_y = shift
        for name in ("shift_x", "shift_y"):
            data.keyframe_insert(name, frame=frame)
    for curve in fcurves(data):
        if curve.data_path in {"shift_x", "shift_y"}:
            for key in curve.keyframe_points:
                if first <= key.co.x <= rejoin:
                    key.interpolation = "LINEAR"

    scene.frame_set(74)
    scene.render.filepath = "//../Cache/v016/pullback-preview/S06_"
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(target), relative_remap=False, compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target), use_scripts=False)
    scene = bpy.context.scene
    travel = []
    sizes = []
    evidence = {}
    for frame in range(1, 289):
        scene.frame_set(frame)
        current = camera_state(scene)
        assert current[:2] == original[frame][:2]
        if frame <= first or frame >= rejoin:
            assert current == original[frame]
        if first <= frame <= release:
            a, b = axis_projection(scene)
            middle_observed = (a + b) / 2
            expected = opening_center.lerp(middle, ease((frame - first) / (centered - first)))
            assert (middle_observed - expected).length < .001, (frame, middle_observed, expected)
            travel.append(middle_observed.x)
            sizes.append((b - a).length)
            if frame in (25, 42, 57, 74, 97, 110, 124):
                evidence[frame] = {"axis_midpoint": list(middle_observed),
                                   "projected_axis_length": sizes[-1], "lens_mm": current[2]}
    assert all(a >= b - .0001 for a, b in zip(travel, travel[1:]))
    assert all(a > b for a, b in zip(sizes, sizes[1:]))
    (shot / "Notes/v016-smooth-pullback.json").write_text(json.dumps({
        "source": source.name, "native": target.name,
        "native_sha256": sha256(target.read_bytes()).hexdigest(),
        "modified_camera_optics_frames": [first + 1, rejoin - 1],
        "original_camera_position_and_rotation_match": [1, 288],
        "axis_center_held_on_frames": [centered, release],
        "axis_samples": evidence,
    }, indent=2))

assert (scene.frame_start, scene.frame_end, scene.render.fps) == (1, 288, 24)
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
scene.render.resolution_x, scene.render.resolution_y = width, height
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
timings = cache / "timings.json"
state = json.loads(timings.read_text()) if timings.exists() else {"seconds": {}}


def render(frame, prefix):
    scene.frame_set(frame)
    scene.render.filepath = str(cache / f"{prefix}_{frame:04}.png")
    for _ in range(3):
        started = perf_counter()
        bpy.ops.render.render(write_still=True)
        elapsed = perf_counter() - started
        if elapsed < 5:
            return elapsed
    raise RuntimeError(f"Frame {frame} exceeded the five-second limit")


def checkpoint():
    pending = timings.with_suffix(".tmp")
    pending.write_text(json.dumps(state, indent=2))
    pending.replace(timings)


assert not scene.compositing_node_group
assert not scene.sequence_editor or not scene.sequence_editor.strips
scene.render.use_sequencer = False
scene.render.use_compositing = False
scene.eevee.shadow_pool_size = "256"
scene.render.resolution_percentage = state.get("percentage", 66)
scene.eevee.taa_render_samples = state.get("samples", 4)
scene.frame_set(97)
bpy.ops.render.render()
if "samples" not in state:
    for percentage, samples in ((66, 2), (60, 2), (55, 2), (50, 2)):
        scene.render.resolution_percentage = percentage
        scene.eevee.taa_render_samples = samples
        benchmark = {}
        for frame in marks:
            try:
                benchmark[frame] = render(frame, "benchmark")
                if benchmark[frame] >= 4.95:
                    break
            except RuntimeError:
                break
        print("PULLBACK TEST", percentage, samples, benchmark, flush=True)
        if len(benchmark) == len(marks) and max(benchmark.values()) < 4.95:
            state.update(samples=samples, percentage=percentage, benchmarks=benchmark)
            for frame, seconds in benchmark.items():
                (cache / f"benchmark_{frame:04}.png").replace(cache / f"S06_{frame:04}.png")
                state["seconds"][str(frame)] = seconds
            checkpoint()
            break
    else:
        raise RuntimeError("No responsive review profile met the render limit")

for frame in range(first + 1, rejoin):
    name = str(frame)
    if name not in state["seconds"] or not (cache / f"S06_{frame:04}.png").is_file():
        state["seconds"][name] = render(frame, "S06")
        checkpoint()
print("PULLBACK COMPLETE", len(state["seconds"]), flush=True)
