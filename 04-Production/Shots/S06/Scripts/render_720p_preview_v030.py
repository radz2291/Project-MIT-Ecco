"""Benchmark and render all or part of the v030 edit at native 1280 × 720."""

import json
from hashlib import sha256
from pathlib import Path
import sys
from time import perf_counter

import bpy


FIRST, LAST = 25, 288
MARKS = (25, 58, 79, 100, 116, 118, 127, 143, 183, 207, 223, 236, 258, 288)
source = Path(bpy.data.filepath)
assert source.name == "S06_earlier_laptop_reveal_v030.blend"
shot = source.parents[1]
source_hash = sha256(source.read_bytes()).hexdigest()
assert source_hash == json.loads((shot / "Notes/v030-earlier-laptop-reveal.json").read_text())["native_sha256"]
mode, backend, shadow_pool = sys.argv[sys.argv.index("--") + 1:]
assert mode in {"benchmark", "render", "all", "late"} and backend in {"opengl", "vulkan"}
late_shadow_pool = "128" if backend == "vulkan" and shadow_pool == "64" else shadow_pool
profile = f"{backend}-{shadow_pool}-report{late_shadow_pool}"
if mode == "late":
    FIRST = 145
    MARKS = (145, 161, 183, 207, 218, 223, 236, 258, 288)
    profile += "-late"
cache = shot / f"Cache/v030/preview-720p/{profile}"
cache.mkdir(parents=True, exist_ok=True)
checkpoint = cache / "timings.json"
scratch = cache / "working.png"
scene = bpy.context.scene
assert (scene.frame_start, scene.frame_end, scene.render.fps, scene.render.fps_base) == (1, 288, 24, 1)
scene.render.use_compositing = scene.render.use_sequencer = False
scene.render.resolution_x, scene.render.resolution_y = 1280, 720
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.image_settings.compression = 5
scene.eevee.shadow_pool_size = shadow_pool
state = json.loads(checkpoint.read_text()) if checkpoint.is_file() else {
    "settings": {"width": 1280, "height": 720, "samples": 1, "late_preferred_samples": 4,
                 "backend": backend, "shadow_pool_size": shadow_pool,
                 "report_shadow_pool_size": late_shadow_pool},
    "relative_libraries": [library.filepath for library in bpy.data.libraries],
    "source_sha256": source_hash, "benchmark": {}, "frames": {},
    "render_samples": {}, "over_cap_attempts": 0,
}
assert state["source_sha256"] == source_hash
assert all(Path(bpy.path.abspath(library)).is_file() for library in state["relative_libraries"])


def save():
    pending = checkpoint.with_suffix(".tmp")
    pending.write_text(json.dumps(state, indent=2) + "\n")
    pending.replace(checkpoint)


def path(frame):
    return cache / f"S06_{frame:04}.png"


def try_frame(frame, samples):
    desired_pool = late_shadow_pool if frame >= 207 else shadow_pool
    if scene.eevee.shadow_pool_size != desired_pool:
        scene.eevee.shadow_pool_size = desired_pool
    scene.frame_set(frame)
    scene.render.filepath = str(scratch)
    if scene.eevee.taa_render_samples != samples:
        scene.eevee.taa_render_samples = samples
    start = perf_counter()
    bpy.ops.render.render(write_still=True)
    return perf_counter() - start


def retain(frame, elapsed, samples):
    scratch.replace(path(frame))
    state["frames"][str(frame)] = elapsed
    state["render_samples"][str(frame)] = samples
    save()


def render(frame):
    # The map and laptop can afford more samples once the physical context has faded.
    budget = (1, 1, 1) if frame < 145 else (4, 2, 1, 1)
    attempts = []
    for samples in budget:
        elapsed = try_frame(frame, samples)
        attempts.append({"seconds": elapsed, "samples": samples})
        if elapsed < 5:
            retain(frame, elapsed, samples)
            return attempts
        state["over_cap_attempts"] += 1
    save()
    return attempts


scene.frame_set(223 if mode == "late" else 116)
scene.eevee.taa_render_samples = 1
start = perf_counter()
bpy.ops.render.render()
state["setup"] = perf_counter() - start
save()
if mode in {"benchmark", "all", "late"} and not state.get("benchmark_passed"):
    for frame in MARKS:
        attempts = render(frame)
        state["benchmark"][str(frame)] = attempts
        print("720P BENCHMARK", frame, attempts, flush=True)
        save()
        if attempts[-1]["seconds"] >= 5:
            break
    state["benchmark_passed"] = all(
        str(frame) in state["benchmark"] and state["benchmark"][str(frame)][-1]["seconds"] < 5
        for frame in MARKS
    )
    save()
    print("720P BENCHMARK PASSED", state["benchmark_passed"], flush=True)
if mode in {"render", "all", "late"}:
    assert state.get("benchmark_passed"), "720p has not passed the representative benchmark"
    for frame in range(FIRST, LAST + 1):
        if str(frame) in state["frames"] and path(frame).is_file():
            continue
        attempts = render(frame)
        if attempts[-1]["seconds"] >= 5:
            state["failed_frame"] = frame
            save()
            raise RuntimeError(f"Frame {frame} exceeded the per-frame budget")
        if frame % 24 == 0:
            print("720P FRAME", frame, "OF", LAST, flush=True)
    state.pop("failed_frame", None)
    save()
    print("720P COMPLETE", len(state["frames"]), flush=True)
