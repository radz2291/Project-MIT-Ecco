"""Render the v024 opening proof as a verified 24 fps image sequence."""

import json
from pathlib import Path
from time import perf_counter

import bpy


source = Path(bpy.data.filepath)
assert source.name == "S06_eased_measurement_wrap_v024.blend"
cache = source.parents[1] / "Cache/v024/wrap-preview"
cache.mkdir(parents=True, exist_ok=True)
timings = cache / "timings.json"
state = json.loads(timings.read_text()) if timings.exists() else {"frames": {}, "over_cap_attempts": 0}
scene = bpy.context.scene
assert (scene.render.fps, scene.render.fps_base) == (24, 1)
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.use_compositing = False
scene.render.use_sequencer = False
scene.eevee.shadow_pool_size = "256"
marks = (25, 64, 82, 98, 116, 129, 137)


def checkpoint():
    pending = timings.with_suffix(".tmp")
    pending.write_text(json.dumps(state, indent=2))
    pending.replace(timings)


def render(frame, path):
    scene.frame_set(frame)
    scene.render.filepath = str(path)
    started = perf_counter()
    bpy.ops.render.render(write_still=True)
    return perf_counter() - started


def configure(width, height, samples):
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.eevee.taa_render_samples = samples


scratch = cache / "benchmark.png"
if "settings" not in state:
    for width, height, samples in ((480, 270, 2), (448, 252, 2), (384, 216, 2), (352, 198, 1)):
        configure(width, height, samples)
        scene.frame_set(129)
        started = perf_counter()
        bpy.ops.render.render()
        setup = perf_counter() - started
        benchmark = {}
        for frame in (129, 98, 25, 64, 82, 116, 137):
            elapsed = render(frame, scratch)
            if elapsed >= 5:
                state["over_cap_attempts"] += 1
                break
            benchmark[str(frame)] = elapsed
            scratch.replace(cache / f"check_{frame:04}.png")
        if len(benchmark) == len(marks):
            state.update(settings={"width": width, "height": height, "samples": samples},
                         setup=setup, benchmark=benchmark,
                         relative_libraries=[lib.filepath for lib in bpy.data.libraries])
            for frame in marks:
                (cache / f"check_{frame:04}.png").replace(cache / f"S06_{frame:04}.png")
                state["frames"][str(frame)] = benchmark[str(frame)]
            checkpoint()
            break
    else:
        raise RuntimeError("No warm preview profile is below five seconds per frame")

configure(**state["settings"])
for frame in range(25, 138):
    out = cache / f"S06_{frame:04}.png"
    if str(frame) in state["frames"] and out.exists():
        continue
    for attempt in range(3):
        elapsed = render(frame, scratch)
        if elapsed < 5:
            scratch.replace(out)
            state["frames"][str(frame)] = elapsed
            checkpoint()
            break
        state["over_cap_attempts"] += 1
    else:
        raise RuntimeError(f"Frame {frame} could not meet the preview render budget")
