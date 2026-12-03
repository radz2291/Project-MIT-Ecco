"""Give only the opening camera glide a quicker pace."""
from hashlib import sha256
import json
import sys
from pathlib import Path
from time import perf_counter

import bpy
from mathutils import Vector

source = Path(bpy.data.filepath)
shot = source.parents[1]
stronger = "--stronger-start" in sys.argv or source.name == "S06_quick_opening_glide_v018.blend"
version = "v018" if stronger else "v017"
target = shot / f"Scenes/S06_quick_opening_glide_{version}.blend"
cache = shot / f"Cache/{version}/opening-preview"
cache.mkdir(parents=True, exist_ok=True)
scene = bpy.context.scene
first, rejoin = 25, 74
width, height = 800, 450
marks = (26, 30, 38, 46, 59, 73)
opening_boost = 1.45 if stronger else .65


def source_time(frame):
    # The bonus speed tapers into the original pace with a zero offset,
    # slope and acceleration at the join.
    progress = (frame - first) / (rejoin - first)
    return frame + opening_boost * (frame - first) * (1 - progress)**3


def curves(owner):
    data = owner.animation_data
    return data.action.layers[0].strips[0].channelbag(data.action_slot).fcurves


def camera_state(scene):
    camera = scene.camera
    data = camera.data
    return (tuple(camera.location), tuple(camera.rotation_quaternion),
            data.lens, data.shift_x, data.shift_y)


if source != target:
    assert source.name == "S06_smooth_tracking_pullback_v016.blend" and not target.exists()
    proof = json.loads((shot / "Notes/v016-smooth-pullback.json").read_text())
    assert proof["native_sha256"] == sha256(source.read_bytes()).hexdigest()
    before = {}
    for frame in range(1, 289):
        scene.frame_set(frame)
        before[frame] = camera_state(scene)

    time_map = {frame: source_time(frame) for frame in range(first, rejoin + 1)}
    assert all(b > a for a, b in zip(time_map.values(), list(time_map.values())[1:]))
    camera = scene.camera
    channels = [c for c in curves(camera) if c.data_path in {"location", "rotation_quaternion"}]
    channels.extend(c for c in curves(camera.data) if c.data_path in {"lens", "shift_x", "shift_y"})
    expected = {}
    for frame in range(first + 1, rejoin):
        time = time_map[frame]
        integer = int(time)
        scene.frame_set(integer, subframe=time - integer)
        expected[frame] = camera_state(scene)

    for curve in channels:
        values = {frame: curve.evaluate(time_map[frame]) for frame in expected}
        touches = 0
        for key in curve.keyframe_points:
            frame = round(key.co.x)
            if frame not in expected:
                continue
            offset = values[frame] - key.co.y
            key.co.y += offset
            key.handle_left.y += offset
            key.handle_right.y += offset
            touches += 1
        assert touches == len(expected), curve.data_path
        curve.update()

    scene.frame_set(first)
    scene.render.filepath = f"//../Cache/{version}/opening-preview/S06_"
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(target), relative_remap=False, compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target), use_scripts=False)
    scene = bpy.context.scene
    after = {}
    for frame in range(1, 289):
        scene.frame_set(frame)
        after[frame] = camera_state(scene)
        wanted = expected.get(frame, before[frame])
        for actual, base in zip(after[frame], wanted):
            actual = actual if isinstance(actual, tuple) else (actual,)
            base = base if isinstance(base, tuple) else (base,)
            assert max(abs(a - b) for a, b in zip(actual, base)) < 1e-5, frame
        if frame <= first or frame >= rejoin:
            assert after[frame] == before[frame], frame

    def travel(states, start, end):
        return sum((Vector(states[f + 1][0]) - Vector(states[f][0])).length
                   for f in range(start, end))

    early_travel_ratio = travel(after, 25, 37) / travel(before, 25, 37)
    join_velocity_ratio = travel(after, 73, 74) / travel(before, 73, 74)
    low, high = (1.55, 1.85) if stronger else (1.18, 1.5)
    assert low < early_travel_ratio < high, early_travel_ratio
    assert abs(join_velocity_ratio - 1) < .005
    (shot / f"Notes/{version}-opening-pace.json").write_text(json.dumps({
        "source": source.name, "source_sha256": proof["native_sha256"],
        "native": target.name, "native_sha256": sha256(target.read_bytes()).hexdigest(),
        "retimed_frames": [first + 1, rejoin - 1],
        "matching_camera_frames": [[1, first], [rejoin, 288]],
        "first_half_second_travel_ratio": early_travel_ratio,
        "join_frame_speed_ratio": join_velocity_ratio,
        "source_time_samples": {frame: time_map[frame] for frame in (25, 30, 37, 46, 60, 73, 74)},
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
scene.frame_set(42)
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
