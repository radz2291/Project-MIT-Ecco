"""Render only targeted still evidence from the S04 orientation candidate."""
import json
import sys
from pathlib import Path
from time import perf_counter

import bpy

native = Path(bpy.data.filepath)
assert native.name == "S04_corrected-ecco-orientation_v046.blend"
shot = native.parent.parent
output = shot / "Previews/ECCO-063_Orientation"
scene = bpy.context.scene
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.image_settings.compression = 20
resolution = [(960, 540, 8), (720, 405, 4), (640, 360, 4), (480, 270, 2)]
frames = {
    1: "S04_opening_corrected_f0001.png",
    80: "S04_supported_send_f0080.png",
    215: "S04_reduced_support_return_f0215.png",
}
evidence = []
scene.frame_set(80)
scene.render.resolution_percentage = 100
scene.render.resolution_x, scene.render.resolution_y, scene.eevee.taa_render_samples = resolution[0]
warm_start = perf_counter()
bpy.ops.render.render()
warm_time = perf_counter() - warm_start
print("S04_PREWARM", warm_time, flush=True)
for frame, name in frames.items():
    scene.frame_set(frame)
    path = output / name
    staged = output / ("_staged_" + name)
    scene.render.filepath = str(staged)
    for width, height, samples in resolution:
        scene.render.resolution_x = width
        scene.render.resolution_y = height
        scene.eevee.taa_render_samples = samples
        start = perf_counter()
        bpy.ops.render.render(write_still=True)
        elapsed = perf_counter() - start
        print("S04_FRAME_ATTEMPT", frame, elapsed, width, height, samples, flush=True)
        if elapsed < 5:
            staged.replace(path)
            evidence.append({"frame": frame, "path": name, "width": width, "height": height,
                             "eevee_render_samples": samples, "seconds_render_to_png": elapsed})
            break
        staged.unlink()
    else:
        raise RuntimeError(f"Frame {frame} could not render within the five second cap")
    (output / "S04_still_render_evidence.json").write_text(json.dumps(
        {"cold_shader_start_seconds": warm_time, "maximum_allowed_seconds_exclusive": 5,
         "output": evidence}, indent=2) + "\n")
print("S04_STILLS_READY", json.dumps(evidence), flush=True)
