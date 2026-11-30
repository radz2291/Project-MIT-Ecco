"""Render the full v034 production preview with the verified excerpt as cache."""

from hashlib import file_digest
import json
from pathlib import Path
from shutil import copyfile
from time import perf_counter

import bpy


native = Path(bpy.data.filepath)
shot = native.parents[1]
scene = bpy.context.scene
assert native.name == "S05_straight-sub_hydraulics_v034.blend"
with native.open("rb") as stream:
    checksum = file_digest(stream, "sha256").hexdigest()
build = json.loads((shot / "Notes/v034-hydraulics.json").read_text(encoding="utf-8"))
assert build["native_sha256"] == checksum
assert (scene.frame_start, scene.frame_end, scene.render.fps, scene.render.fps_base) == (1, 432, 24, 1)
assert (scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage) == (960, 540, 100)
assert all(not lib.is_missing for lib in bpy.data.libraries)

cache = shot / "Cache/v034"
output = cache / "full"
output.mkdir(exist_ok=True)
timings_path = output / "timings.json"
scene.render.image_settings.file_format = "PNG"
settings = {
    "source": native.name, "native_sha256": checksum, "engine": scene.render.engine,
    "backend": "Vulkan", "resolution": [960, 540], "fps": 24,
    "samples": scene.eevee.taa_render_samples, "ray_tracing": scene.eevee.use_raytracing,
    "compositing": scene.render.use_compositing,
}
state = (json.loads(timings_path.read_text(encoding="utf-8")) if timings_path.exists()
         else {"settings": settings, "setup": [], "benchmark": {}, "frames": {},
               "over_cap_attempts": [], "reused_frames": []})
assert state["settings"] == settings


def save_timings():
    pending = timings_path.with_suffix(".tmp")
    pending.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    pending.replace(timings_path)


def render(frame, path):
    scene.frame_set(frame)
    scene.render.filepath = str(path)
    for _ in range(2):
        started = perf_counter()
        bpy.ops.render.render(write_still=True)
        elapsed = perf_counter() - started
        if elapsed < 5:
            return elapsed
        state["over_cap_attempts"].append({"frame": frame, "seconds": elapsed})
        save_timings()
    raise RuntimeError(f"Frame {frame} took {elapsed:.2f}s, above the preview cap")


scene.frame_set(205)
started = perf_counter()
bpy.ops.render.render()
state["setup"].append(perf_counter() - started)
for frame in (1, 57, 124, 205, 270, 330, 400, 432):
    if str(frame) not in state["benchmark"]:
        seconds = render(frame, output / "benchmark.png")
        state["benchmark"][str(frame)] = seconds
        print("BENCHMARK", frame, seconds, flush=True)
save_timings()

# The excerpt and six stills were rendered from this same native checksum.
# Reuse the PNGs directly. Times for cached frames are accounted for separately.
excerpt = json.loads((cache / "motion/timing.json").read_text(encoding="utf-8"))
assert excerpt["reopened"] == native.name
assert (excerpt["resolution"], excerpt["fps"], excerpt["samples"]) == (
    settings["resolution"], settings["fps"], settings["samples"])
state["excerpt_original_render_seconds"] = excerpt["render_seconds_total"]
for frame in range(1, 433):
    key = str(frame)
    final = output / f"S05_{frame:04d}.png"
    if (key in state["frames"] or frame in state["reused_frames"]) and final.is_file():
        continue
    cached = cache / "motion" / f"frame_{frame:04d}.png"
    if 139 <= frame <= 258 and cached.is_file():
        copyfile(cached, final)
        if frame not in state["reused_frames"]:
            state["reused_frames"].append(frame)
    else:
        pending = output / "pending.png"
        state["frames"][key] = render(frame, pending)
        pending.replace(final)
    save_timings()
    if frame % 24 == 0:
        print("PROGRESS", frame, "of 432", flush=True)

assert set(map(int, state["frames"])) | set(state["reused_frames"]) == set(range(1, 433))
assert not set(map(int, state["frames"])) & set(state["reused_frames"])
print("COMPLETE", len(state["frames"]), "new;", len(state["reused_frames"]), "reused", flush=True)
