"""Render the complete 11-second Scene 6 edit at a measured preview quality."""

import json
from hashlib import sha256
from pathlib import Path
from time import perf_counter

import bpy


FIRST, LAST = 25, 288
MARKS = (25, 58, 79, 100, 116, 127, 143, 183, 207, 223, 236, 258, 288)
PROFILES = ((800, 450), (640, 360), (576, 324), (512, 288), (448, 252))
BASE_SAMPLES = 2
LIGHT_SCENE_SAMPLES = 4


source = Path(bpy.data.filepath)
assert source.name == "S06_earlier_laptop_reveal_v030.blend"
shot = source.parents[1]
proof = json.loads((shot / "Notes/v030-earlier-laptop-reveal.json").read_text())
assert sha256(source.read_bytes()).hexdigest() == proof["native_sha256"]
scene = bpy.context.scene
assert (scene.frame_start, scene.frame_end, scene.render.fps, scene.render.fps_base) == (1, 288, 24, 1)
libraries = [lib.filepath for lib in bpy.data.libraries]
assert all(Path(bpy.path.abspath(library)).is_file() for library in libraries)
scene.render.use_compositing = scene.render.use_sequencer = False
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.image_settings.compression = 15
scene.eevee.shadow_pool_size = "256"


def samples_at(frame):
    return BASE_SAMPLES if frame < 145 else LIGHT_SCENE_SAMPLES


def freeze(path, state):
    pending = path.with_suffix(".tmp")
    pending.write_text(json.dumps(state, indent=2) + "\n")
    pending.replace(path)


def render(frame, scratch, preferred, state):
    scene.frame_set(frame)
    scene.render.filepath = str(scratch)
    # Driver contention may affect an individual attempt. Keep the first in-budget result.
    for samples in dict.fromkeys((preferred, BASE_SAMPLES, 1)):
        scene.eevee.taa_render_samples = samples
        start = perf_counter()
        bpy.ops.render.render(write_still=True)
        elapsed = perf_counter() - start
        if elapsed < 5:
            return elapsed, samples
        state["over_cap_attempts"] += 1
    return None


for width, height in PROFILES:
    cache = shot / f"Cache/v030/full-preview/{width}x{height}"
    cache.mkdir(parents=True, exist_ok=True)
    timing_file = cache / "timings.json"
    state = json.loads(timing_file.read_text()) if timing_file.is_file() else {
        "frames": {}, "render_samples": {}, "benchmark": {}, "over_cap_attempts": 0,
        "settings": {"width": width, "height": height, "samples": BASE_SAMPLES,
                     "late_preferred_samples": LIGHT_SCENE_SAMPLES},
        "relative_libraries": libraries,
    }
    if state.get("profile_failed"):
        continue
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scratch = cache / "working-frame.png"

    def retain(frame, result):
        elapsed, samples = result
        scratch.replace(cache / f"S06_{frame:04}.png")
        state["frames"][str(frame)] = elapsed
        state["render_samples"][str(frame)] = samples
        freeze(timing_file, state)

    scene.frame_set(116)
    scene.eevee.taa_render_samples = BASE_SAMPLES
    started = perf_counter()
    bpy.ops.render.render()
    state["setup"] = perf_counter() - started
    for frame in MARKS:
        if str(frame) in state["benchmark"]:
            continue
        result = render(frame, scratch, samples_at(frame), state)
        if result is None:
            state["profile_failed"] = f"benchmark frame {frame}"
            freeze(timing_file, state)
            break
        state["benchmark"][str(frame)] = result[0]
        retain(frame, result)
    if state.get("profile_failed"):
        print("FULL PREVIEW FALLBACK", state["settings"], state["profile_failed"], flush=True)
        continue

    print("FULL PREVIEW PROFILE", state["settings"], state["benchmark"], flush=True)
    for frame in range(FIRST, LAST + 1):
        if str(frame) in state["frames"] and (cache / f"S06_{frame:04}.png").is_file():
            continue
        result = render(frame, scratch, samples_at(frame), state)
        if result is None:
            # Retry once after evaluating the shot at a different time.
            scene.frame_set(288 if frame < 145 else 25)
            bpy.ops.render.render()
            result = render(frame, scratch, 1, state)
        if result is None:
            state["profile_failed"] = f"production frame {frame}"
            freeze(timing_file, state)
            print("FULL PREVIEW FALLBACK", state["settings"], state["profile_failed"], flush=True)
            break
        retain(frame, result)
        if frame % 24 == 0:
            print("FULL PREVIEW FRAME", frame, "OF", LAST, flush=True)
    else:
        approval = shot / "Cache/v030/full-preview/accepted.json"
        freeze(approval, {"render_directory": cache.name, "source_sha256": proof["native_sha256"]})
        print("FULL PREVIEW COMPLETE", cache, len(state["frames"]), flush=True)
        break
else:
    raise RuntimeError("No complete preview met the per-frame budget")
