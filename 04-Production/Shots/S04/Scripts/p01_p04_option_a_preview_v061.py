"""Animate the v060 Option A material using the four reviewed frame states."""
import json
import runpy
import sys
from pathlib import Path
from time import perf_counter

import bpy

source = Path(bpy.data.filepath)
shot = source.parent.parent
target = shot / 'Scenes/S04_Option-A_reverberation_v061.blend'
cache = shot / 'Cache/P01-P04_Option-A_v061'
cache.mkdir(exist_ok=True, parents=True)
scene = bpy.context.scene
if source != target:
    assert source.name == 'S04_P01_P04_rigid_PE_v057.blend' and not target.exists()
    sys.argv.append('--backing-contact')
    look = runpy.run_path(str(shot / 'Scripts/p01_p04_option_a_stills_v059.py'))
    station, phase, level = (look[name] for name in ('station','phase','steel_level'))
    for frame in range(1,433):
        fluid = frame >= 160
        age = frame - (191.25 if fluid else 79.25)
        # The four stills fix both the first crest and the energy half a second later.
        if age < 2.75:
            t = max(0,age)/2.75
            gain = 2.8*t*t*(3-2*t)
            travel = 1.05*t
        else:
            dt = age-2.75
            gain = 2.8*((1.12 if fluid else .11)/2.8)**(dt/12)
            travel = 1.05 + dt*4.33/12
        if gain < .002:
            gain = 0.
        folded = 2-abs(2-travel%4)
        for socket,value in ((station,-1.5 if fluid else -.32),(phase,folded),(level,gain)):
            socket.default_value=value
            socket.keyframe_insert('default_value',frame=frame)
    scene.frame_set(82)
    scene.render.filepath='//../Cache/P01-P04_Option-A_v061/f'
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target))
    scene=bpy.context.scene

assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
def render(frame):
    scene.frame_set(frame)
    scene.render.filepath=str(cache/f'f{frame:04}.png')
    t=perf_counter()
    bpy.ops.render.render(write_still=True)
    return perf_counter()-t
scene.frame_set(82)
bpy.ops.render.render()
bench=(82,94,194,206)
times={}
for frame in dict.fromkeys((*bench,*range(61,249))):
    elapsed=render(frame)
    if elapsed>=5:
        elapsed=render(frame)
    assert elapsed<5,(frame,elapsed)
    times[frame]=elapsed
(cache/'render-times.json').write_text(json.dumps(times))
