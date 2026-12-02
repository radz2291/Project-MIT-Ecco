"""Animate the v058 X-ray and absorption study at its original camera frames."""
import json
import runpy
from math import sin, pi
from pathlib import Path
from time import perf_counter

import bpy

source = Path(bpy.data.filepath)
shot = source.parent.parent
target = shot / 'Scenes/S04_v058_Xray_absorption_motion_v062.blend'
cache = shot / 'Cache/P01-P04_v058_motion_v062'
cache.mkdir(exist_ok=True, parents=True)
scene = bpy.context.scene
if source != target:
    assert source.name == 'S04_P01_P04_rigid_PE_v057.blend' and not target.exists()
    look = runpy.run_path(str(shot / 'Scripts/p01_p04_concept_stills_v058.py'))
    station, phase, level, backing = (look[name] for name in ('station','phase','steel_level','transfer'))
    for frame in range(1,433):
        fluid = frame >= 160
        age = frame - (191.25 if fluid else 79.25)
        # At the same camera-relative time, the first transit is identical.
        # Subsequent exponential envelopes interpolate the original four states.
        if age <= 2.75:
            t = max(0,age)/2.75
            rise = t*t*(3-2*t)
            gain, absorbed, cycle = 2.5*rise, .10*t**4, .10*t
        elif age <= 11.75:
            t = (age-2.75)/9
            gain = 2.5*((1.75 if fluid else .28)/2.5)**t
            absorbed = .10 + .75*t*(2-t)
            cycle = .10 + .32*t - .85*sin(2*pi*t)
        else:
            t = (age-11.75)/10
            gain = (1.75 if fluid else .28)*((.57/1.75) if fluid else (.28/2.5))**t
            absorbed = .85*(.23/.85)**t
            cycle = .42 + .30*t - .85*sin(2*pi*t)
        for socket,value in ((station,-1.5 if fluid else -.32),(phase,cycle),
                             (level,gain if gain>.0005 else 0),(backing,absorbed if absorbed>.0005 else 0)):
            socket.default_value=value
            socket.keyframe_insert('default_value',frame=frame)
    scene.frame_set(82)
    scene.render.filepath='//../Cache/P01-P04_v058_motion_v062/f'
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
bench=(82,91,203,213)
times={}
for frame in dict.fromkeys((*bench,*range(61,249))):
    elapsed=render(frame)
    if elapsed>=5:
        elapsed=render(frame)
    assert elapsed<5,(frame,elapsed)
    times[frame]=elapsed
(cache/'render-times.json').write_text(json.dumps(times))

