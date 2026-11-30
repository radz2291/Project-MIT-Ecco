"""Reopen the S05 successor, compare the production pose, and render a review excerpt."""

import json
from pathlib import Path
from time import perf_counter

import bpy


shot = Path(__file__).resolve().parents[1]
source = shot / "Scenes/S05_straight-sub_v033.blend"
candidate = shot / "Scenes/S05_straight-sub_hydraulics_v034.blend"
cache = shot / "Cache/v034/motion"
cache.mkdir(parents=True, exist_ok=True)
check_frames = (1, 50, 120, 139, 175, 205, 258, 330, 400, 432)


def signature(scene, frames):
    result = []
    hardware = scene.objects["S05 Shared BHA v008"]
    for frame in frames:
        scene.frame_set(frame)
        camera = scene.camera
        result.append((
            camera.matrix_world.copy(), camera.data.lens,
            camera.data.shift_x, camera.data.shift_y,
            hardware.matrix_world.copy(),
            scene.objects["S05 Shared uphole joint"].matrix_world.copy(),
        ))
    return result


assert Path(bpy.data.filepath).resolve() == source
baseline = signature(bpy.context.scene, check_frames)
bpy.ops.wm.open_mainfile(filepath=str(candidate), load_ui=False)
scene = bpy.context.scene
assert signature(scene, check_frames) == baseline
libraries = {lib.filepath: str(Path(bpy.path.abspath(lib.filepath)))
             for lib in bpy.data.libraries if lib.parent is None}
assert libraries and all(p.startswith("//") and Path(v).is_file() for p, v in libraries.items())
assert all(not lib.is_missing for lib in bpy.data.libraries)
assert scene.objects["S05 Shared BHA v008"].instance_collection.library.filepath.endswith(
    "BHA_film_v012_straight-sub.blend")
assert (scene.frame_start, scene.frame_end, scene.render.fps, scene.render.fps_base) == (1, 432, 24, 1)

scene.render.image_settings.file_format = "PNG"
scene.frame_set(205)
warmup = perf_counter()
bpy.ops.render.render()
warmup = perf_counter() - warmup
timings = {}
for frame in range(139, 259):
    scene.frame_set(frame)
    pending = cache / "pending.png"
    scene.render.filepath = str(pending)
    started = perf_counter()
    bpy.ops.render.render(write_still=True)
    elapsed = perf_counter() - started
    assert elapsed < 5, ("Review render exceeded budget", frame, elapsed)
    pending.replace(cache / f"frame_{frame:04}.png")
    timings[frame] = elapsed
    if frame in (139, 175, 205, 235, 258):
        print("REVIEW FRAME", frame, elapsed, flush=True)

evidence = {
    "reopened": candidate.name,
    "camera_and_shared_hardware_sample_frames": check_frames,
    "direct_libraries": sorted(libraries),
    "native_review_range": [139, 258],
    "resolution": [scene.render.resolution_x, scene.render.resolution_y],
    "fps": scene.render.fps,
    "engine": scene.render.engine,
    "samples": scene.eevee.taa_render_samples,
    "renderer_warmup_seconds": warmup,
    "render_seconds_mean": sum(timings.values()) / len(timings),
    "render_seconds_max": max(timings.values()),
    "render_seconds_total": sum(timings.values()),
}
(cache / "timing.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
