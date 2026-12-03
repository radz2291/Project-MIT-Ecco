"""Center the Scene 6 measurement cylinder during the pullback."""
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

import bpy
import numpy as np

source = Path(bpy.data.filepath)
shot = source.parents[1]
target = shot / "Scenes/S06_centered_pullback_v015.blend"
cache = shot / "Cache/v015/pullback-800x450"
cache.mkdir(parents=True, exist_ok=True)
scene = bpy.context.scene
first, centered, release, rejoin = 52, 74, 113, 137
width, height = 800, 450
marks = (53, 65, 73, 85, 97, 109, 125, 136)


def ease(t):
    t = min(1.0, max(0.0, t))
    return t**3 * (10 - 15*t + 6*t*t)


def bounds(scene):
    graph = bpy.context.evaluated_depsgraph_get()
    camera = scene.camera.evaluated_get(graph)
    wall = scene.objects["A | reconstructed wall beginning to open"].evaluated_get(graph)
    transform = (camera.calc_matrix_camera(graph, x=width, y=height)
                 @ camera.matrix_world.inverted() @ wall.matrix_world)
    matrix = np.asarray(transform)
    points = np.empty((len(wall.data.vertices), 3), dtype=np.float32)
    wall.data.vertices.foreach_get("co", points.ravel())
    clip = points @ matrix.T[:3] + matrix[:, 3]
    assert np.all(clip[:, 3] > 0)
    uv = .5 + .5 * clip[:, :2] / clip[:, 3, None]
    return np.stack((uv.min(axis=0), uv.max(axis=0)))


def optics(scene):
    camera = scene.camera
    data = camera.data
    return (tuple(camera.location), tuple(camera.rotation_quaternion), data.lens,
            data.shift_x, data.shift_y)


if source != target:
    assert source.name == "S06_reframed_measurement_opening_v014.blend" and not target.exists()
    original = {}
    projected = {}
    for frame in range(1, 289):
        scene.frame_set(frame)
        original[frame] = optics(scene)
        if first - 1 <= frame <= rejoin + 1:
            projected[frame] = bounds(scene)

    camera = scene.camera.data
    for frame in range(first, rejoin + 1):
        scene.frame_set(frame)
        weight = ease((frame - first) / (centered - first)) * (1 - ease((frame - release) / (rejoin - release)))
        midpoint = sum(projected[f].mean(axis=0) for f in range(frame - 1, frame + 2)) / 3
        horizontal, vertical = (midpoint - .5) * weight
        for alias, delta, baseline in zip(("shift_x", "shift_y"), (horizontal, vertical * height / width),
                                          original[frame][3:]):
            setattr(camera, alias, baseline + float(delta))
            camera.keyframe_insert(alias, frame=frame)
    data = camera.animation_data
    for curve in data.action.layers[0].strips[0].channelbag(data.action_slot).fcurves:
        if curve.data_path in {"shift_x", "shift_y"}:
            for point in curve.keyframe_points:
                if first <= point.co.x <= rejoin:
                    point.interpolation = "LINEAR"

    scene.frame_set(97)
    scene.render.filepath = "//../Cache/v015/pullback-800x450/S06_"
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(target), relative_remap=False, compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target), use_scripts=False)
    scene = bpy.context.scene
    proof = {}
    for frame in range(1, 289):
        scene.frame_set(frame)
        current = optics(scene)
        assert current[:3] == original[frame][:3]
        if frame <= first or frame >= rejoin:
            assert current == original[frame]
        if frame in marks:
            before = projected[frame]
            after = bounds(scene)
            if centered <= frame <= release:
                assert np.max(np.abs(after.mean(axis=0) - .5)) < .006
            proof[frame] = {"before": before.tolist(), "after": after.tolist()}
    (shot / "Notes/v015-centered-pullback.json").write_text(json.dumps({
        "source": source.name, "native": target.name,
        "native_sha256": sha256(target.read_bytes()).hexdigest(),
        "camera_transform_and_lens_match": [1, 288],
        "lens_shift_changed": [first + 1, rejoin - 1],
        "full_centering": [centered, release],
        "projected_measurement_bounds": proof,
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
        for frame in (97, 109, 53, 65, 73, 85, 125, 136):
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
