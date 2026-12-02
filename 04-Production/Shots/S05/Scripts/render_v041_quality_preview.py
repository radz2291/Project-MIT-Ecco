"""Export approved Scene 5 with a benchmarked higher-resolution preview profile."""
from hashlib import file_digest
import json
from pathlib import Path
from time import perf_counter
import traceback

import bpy

native = Path(bpy.data.filepath)
assert native.name == "S05_offset-trails_v041.blend"
shot = native.parents[1]
scene = bpy.context.scene
output = shot / "Cache/v041/quality-1080p"
output.mkdir(parents=True, exist_ok=True)
status = output / "status.txt"
timings = output / "timings.json"
with native.open("rb") as stream:
    checksum = file_digest(stream, "sha256").hexdigest()
approved = json.loads((shot / "Notes/v041-offset-trails-preview.json").read_text())
assert approved["native_sha256"] == checksum
assert (scene.frame_start, scene.frame_end, scene.render.fps, scene.render.fps_base) == (1, 432, 24, 1)
assert scene.render.engine == "BLENDER_EEVEE"
assert all(not lib.is_missing and Path(bpy.path.abspath(lib.filepath)).is_file()
           for lib in bpy.data.libraries)
scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.compression = 12
assert not scene.render.use_compositing and not scene.eevee.use_raytracing
marks = (1, 88, 165, 208, 307, 385, 432)
state = {"native": native.name, "native_sha256": checksum, "resolution": [1920, 1080],
         "backend": "EEVEE Vulkan", "fps": 24, "profiles": {}, "frames": {},
         "over_cap_attempts": []}
if timings.is_file():
    saved = json.loads(timings.read_text())
    assert saved["native_sha256"] == checksum
    state = saved


def save():
    pending = timings.with_suffix(".tmp")
    pending.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    pending.replace(timings)


def render(frame, path):
    scene.frame_set(frame)
    scene.render.filepath = str(path)
    started = perf_counter()
    bpy.ops.render.render(write_still=True)
    return perf_counter() - started


def accepted(frame, path):
    for _ in range(3):
        elapsed = render(frame, path)
        if elapsed < 5:
            return elapsed
        state["over_cap_attempts"].append({"frame": frame, "seconds": elapsed})
        save()
    raise RuntimeError(f"Frame {frame} failed the strict five-second cap")


# Sixteen-pixel volume tiles at 1080p preserve the original 120 × 68
# screen-space volume grid. The surface and grid still render at full resolution.
quality_profiles = ((1920, 1080, 8), (1600, 900, 8), (1280, 720, 8), (1280, 720, 6))


def apply_profile(width, height, samples):
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.eevee.taa_render_samples = samples
    scene.eevee.volumetric_tile_size = "16"


try:
    status.write_text("benchmarking")
    initial = (*state["resolution"], state["samples"]) if "samples" in state else quality_profiles[0]
    apply_profile(*initial)
    scene.frame_set(208)
    start = perf_counter()
    bpy.ops.render.render()
    state.setdefault("warmup_seconds", []).append(perf_counter() - start)
    if "samples" not in state:
        for width, height, samples in quality_profiles:
            apply_profile(width, height, samples)
            profile = f"{width}x{height}_{samples}spp_volume16"
            bench = {}
            for frame in marks:
                path = output / f"benchmark_{profile}_{frame:04}.png"
                elapsed = render(frame, path)
                bench[str(frame)] = elapsed
                print("BENCHMARK", profile, frame, elapsed, flush=True)
                if elapsed >= 4.5:
                    break
            state["profiles"][profile] = bench
            save()
            if len(bench) == len(marks) and max(bench.values()) < 4.5:
                state["samples"] = samples
                state["resolution"] = [width, height]
                state["volume_tile"] = 16
                for frame in marks:
                    mark = output / f"benchmark_{profile}_{frame:04}.png"
                    mark.replace(output / f"S05_{frame:04}.png")
                    state["frames"][str(frame)] = bench[str(frame)]
                break
        if "samples" not in state:
            raise RuntimeError("No improved profile passed the representative benchmark")
    save()
    print("QUALITY PROFILE", state["samples"], state["profiles"], flush=True)
    status.write_text("running")
    for frame in range(1, 433):
        key = str(frame)
        path = output / f"S05_{frame:04}.png"
        if key in state["frames"] and path.is_file():
            continue
        pending = output / "pending.png"
        state["frames"][key] = accepted(frame, pending)
        pending.replace(path)
        save()
        if frame % 24 == 0:
            print("PROGRESS", frame, "of 432", flush=True)
    assert len(state["frames"]) == 432 and max(state["frames"].values()) < 5
    status.write_text("complete")
except Exception:
    status.write_text(traceback.format_exc())
    raise
