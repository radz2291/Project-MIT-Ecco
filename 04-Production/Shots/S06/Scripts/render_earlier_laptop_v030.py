"""Render the revised overlap and reuse exact frames on either side."""

import json
from pathlib import Path
from shutil import copy2
from time import perf_counter

import bpy


scene = bpy.context.scene
source = Path(bpy.data.filepath)
assert source.name == "S06_earlier_laptop_reveal_v030.blend"
cache_root = source.parents[1] / "Cache"
previous = cache_root / "v029/wrap-preview"
cache = cache_root / "v030/wrap-preview"
cache.mkdir(parents=True, exist_ok=True)
checkpoint = cache / "timings.json"
previous_state = json.loads((previous / "timings.json").read_text())
settings = previous_state["settings"]
assert (settings["width"], settings["height"], settings["samples"]) == (352, 198, 1)
scene.render.use_compositing = scene.render.use_sequencer = False
scene.eevee.shadow_pool_size = "256"
scene.render.resolution_x = settings["width"]
scene.render.resolution_y = settings["height"]
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
state = json.loads(checkpoint.read_text()) if checkpoint.is_file() else {
    "settings": settings, "frames": {}, "over_cap_attempts": 0, "benchmark": {},
    "relative_libraries": [library.filepath for library in bpy.data.libraries],
    "reused_from": "S06_matched_report_proportions_v029.blend", "reused_frames": [],
    "render_samples": {},
}


def save():
    temp = checkpoint.with_suffix(".tmp")
    temp.write_text(json.dumps(state, indent=2))
    temp.replace(checkpoint)


def path(frame):
    return cache / f"S06_{frame:04}.png"


scratch = cache / "benchmark.png"


def render(frame, preferred_samples):
    scene.frame_set(frame)
    scene.render.filepath = str(scratch)
    for samples in (preferred_samples, 1, 1):
        scene.eevee.taa_render_samples = samples
        start = perf_counter()
        bpy.ops.render.render(write_still=True)
        elapsed = perf_counter() - start
        if elapsed < 5:
            scratch.replace(path(frame))
            state["frames"][str(frame)] = elapsed
            state["render_samples"][str(frame)] = samples
            save()
            return elapsed
        state["over_cap_attempts"] += 1
        save()
    raise RuntimeError(f"Frame {frame} did not meet the render budget")


scene.frame_set(208)
scene.eevee.taa_render_samples = 2
start = perf_counter()
bpy.ops.render.render()
state["setup"] = perf_counter() - start
for frame in (179, 188, 199, 209, 217):
    if str(frame) not in state["benchmark"]:
        state["benchmark"][str(frame)] = render(frame, 2 if frame >= 201 else 1)
save()

for frame in range(140, 259):
    if str(frame) in state["frames"] and path(frame).is_file():
        continue
    if frame <= 174 or frame >= 219:
        prior_frame = frame if frame <= 174 else frame + 18
        seconds = previous_state["frames"][str(prior_frame)]
        assert seconds < 5
        copy2(previous / f"S06_{prior_frame:04}.png", path(frame))
        state["frames"][str(frame)] = seconds
        state["reused_frames"].append(frame)
        save()
    else:
        render(frame, 2 if frame >= 201 else 1)
