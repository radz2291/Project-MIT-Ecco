"""Show both physical casing ends without the later measurement overlay in the proof."""
from pathlib import Path
from time import perf_counter

import bpy

source = Path(bpy.data.filepath)
assert source.name == "S06_aligned_casing_ends_v021.blend"
scene = bpy.context.scene
scene.frame_set(93)
visual_measurement = ("A depth contour", "A length contour", "A visible end contour",
                      "A opening edge", "A | upper-side", "A | lower-side",
                      "A | indexed reconstruction", "A | reconstructed wall")
for obj in list(scene.objects):
    if obj.name.startswith(visual_measurement):
        for collection in list(obj.users_collection):
            collection.objects.unlink(obj)
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
scene.render.use_compositing = False
scene.render.use_sequencer = False
scene.eevee.shadow_pool_size = "256"
scene.eevee.taa_render_samples = 4
scene.render.image_settings.file_format = "PNG"
scene.render.resolution_percentage = 100
out = source.parents[1] / "Previews/S06_aligned_casing_ends_v021_fit-check.png"
scratch = out.with_name(out.stem + "_benchmark.png")
for x, y in ((960, 540), (800, 450), (640, 360)):
    scene.render.resolution_x, scene.render.resolution_y = x, y
    bpy.ops.render.render()
    scene.render.filepath = str(scratch)
    begin = perf_counter()
    bpy.ops.render.render(write_still=True)
    elapsed = perf_counter() - begin
    if elapsed < 5:
        scratch.replace(out)
        print("FIT_STILL_COMPLETE", x, y, elapsed, flush=True)
        break
else:
    raise RuntimeError("Casing fit check is over budget")
