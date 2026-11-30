"""Render a detail crop from the actual S01 camera at the end of the descent."""

import json
from pathlib import Path
from time import perf_counter

import bpy


output = Path(__file__).resolve().parent
scene = bpy.context.scene
native = Path(bpy.data.filepath).name
proofs = {
    'S01-S02_tapered-adapter_v029.blend': ('T-064', 'ECCO-064_tapered-adapter.png'),
    'S01-S02_continuous-sub_v030.blend': ('T-065', 'ECCO-065_continuous-sub.png'),
    'S01-S02_straight-sub_v031.blend': ('T-066', 'ECCO-066_straight-sub.png'),
}
directory, filename = proofs[native]
output = output.with_name(directory)
assert scene.render.engine == 'BLENDER_WORKBENCH'
scene.frame_set(238)
render = scene.render
render.use_border = True
render.use_crop_to_border = True
render.border_min_x, render.border_max_x = .415, .585
render.border_min_y, render.border_max_y = .008, .49
render.resolution_percentage = 100
render.image_settings.file_format = 'PNG'
path = output / filename
render.filepath = str(path)

for width, height in ((3840, 2160), (2880, 1620), (1920, 1080)):
    render.resolution_x, render.resolution_y = width, height
    started = perf_counter()
    bpy.ops.render.render(write_still=True)
    elapsed = perf_counter() - started
    if elapsed < 5 and path.is_file():
        break
    path.unlink(missing_ok=True)
else:
    raise RuntimeError('S01 proof exceeded the rendering budget')

image = bpy.data.images.load(str(path), check_existing=True)
(output / 'adapter-still-verification.json').write_text(json.dumps({
    'native': Path(bpy.data.filepath).name, 'frame': 238, 'timeline_timecode': '01:00:09:21',
    'camera': scene.camera.name, 'engine': render.engine, 'full_frame_resolution': [width, height],
    'view': 'Detail crop from the unchanged film camera', 'png_size': list(image.size),
    'seconds_to_png': elapsed,
}, indent=2) + '\n', encoding='utf-8')
print('ADAPTER_STILL', list(image.size), elapsed, flush=True)
