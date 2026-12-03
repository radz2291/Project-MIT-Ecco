"""Render Scene 6 opening proofs as verified 24 fps image sequences."""

import json
from pathlib import Path
from shutil import copy2
from time import perf_counter

import bpy


source = Path(bpy.data.filepath)
variants = {
    "S06_eased_measurement_wrap_v024.blend": ("v024", 137, (25, 64, 82, 98, 116, 129, 137)),
    "S06_bottom_up_texture_wrap_v025.blend": ("v025", 171, (48, 75, 90, 100, 108, 114, 129, 150, 171)),
    "S06_overlapping_measurement_wrap_v026.blend": ("v026", 171, (53, 63, 75, 81, 90, 101, 111, 114, 150)),
    "S06_continuous_unwrap_camera_v027.blend": ("v027", 206, (114, 121, 134, 148, 162, 177, 192, 202)),
    "S06_T2_report_handoff_v028.blend": ("v028", 276, (72, 89, 112, 143, 181, 222, 232, 238, 260, 276)),
    "S06_matched_report_proportions_v029.blend": ("v029", 276, (117, 131, 155, 177, 204, 219, 231, 242, 276)),
}
version, last, marks = variants[source.name]
cache = source.parents[1] / f"Cache/{version}/wrap-preview"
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
    profiles = ((480, 270, 2), (448, 252, 2), (384, 216, 2), (352, 198, 1))
    if version == "v029":
        profiles = (profiles[-1], (320, 180, 1))
    elif version in {"v027", "v028"}:
        profiles = profiles[2:]
    for width, height, samples in profiles:
        configure(width, height, samples)
        scene.frame_set(marks[-3])
        started = perf_counter()
        bpy.ops.render.render()
        setup = perf_counter() - started
        benchmark = {}
        for frame in reversed(marks):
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
reuse = {
    "v025": ("v024", "S06_eased_measurement_wrap_v024.blend", range(25, 48)),
    "v026": ("v025", "S06_bottom_up_texture_wrap_v025.blend",
             (*range(25, 53), *range(115, 172))),
    "v027": ("v026", "S06_overlapping_measurement_wrap_v026.blend", range(25, 114)),
    "v028": ("v027", "S06_continuous_unwrap_camera_v027.blend", range(25, 72)),
    "v029": ("v028", "S06_T2_report_handoff_v028.blend", (*range(25, 117), *range(243, 277))),
}
if version in reuse:
    previous_version, previous_native, reusable_frames = reuse[version]
    previous = cache.parents[1] / previous_version / "wrap-preview"
    previous_timings = previous / "timings.json"
    if previous_timings.is_file():
        previous_state = json.loads(previous_timings.read_text())
        if previous_state["settings"] == state["settings"]:
            reused = []
            for frame in reusable_frames:
                if frame in marks:
                    continue
                image = previous / f"S06_{frame:04}.png"
                elapsed = previous_state["frames"].get(str(frame), 5)
                if image.is_file() and elapsed < 5:
                    copy2(image, cache / image.name)
                    state["frames"][str(frame)] = elapsed
                    reused.append(frame)
            state.update(reused_frames=reused, reused_from=previous_native)
            checkpoint()

for frame in range(25, last + 1):
    out = cache / f"S06_{frame:04}.png"
    if str(frame) in state["frames"] and out.exists():
        continue
    for attempt in range(4 if version == "v028" else 3):
        if version == "v028" and attempt >= 2:
            scene.eevee.taa_render_samples = 1
        elapsed = render(frame, scratch)
        if elapsed < 5:
            scratch.replace(out)
            state["frames"][str(frame)] = elapsed
            if scene.eevee.taa_render_samples != state["settings"]["samples"]:
                state.setdefault("single_sample_frames", []).append(frame)
            scene.eevee.taa_render_samples = state["settings"]["samples"]
            checkpoint()
            break
        state["over_cap_attempts"] += 1
        if version == "v028":
            checkpoint()
    else:
        raise RuntimeError(f"Frame {frame} could not meet the preview render budget")
