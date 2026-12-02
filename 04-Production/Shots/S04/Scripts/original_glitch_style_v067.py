"""Use the first acquisition's material stack for the slower fluid-backed hit."""
from pathlib import Path
from time import perf_counter
import json
import os

import bpy

source=Path(bpy.data.filepath)
shot=source.parent.parent
target=shot/'Scenes/S04_original_glitch_style_v067.blend'
cache=shot/'Cache/P01-P04_glitch_v067'
cache.mkdir(parents=True,exist_ok=True)
scene=bpy.context.scene
frames=range(193,253)
def tile(k,j,second=False):
    return scene.objects[f'STEEL-BOUND acquisition segment ({k}, {j})'+('.001' if second else '')]
def band(k,second=False):
    return scene.objects[f'STEEL-ATTACHED resonance band {k}'+('.001' if second else '')]
def factor(material):
    return material.node_tree.nodes['Mix Shader'].inputs[0]
def material(o):
    return o.material_slots[0].material
def clean_copy(ref):
    m=ref.copy()
    m.name='Fluid slow | '+ref.name
    m.animation_data_clear()
    m.node_tree.animation_data_clear()
    return m
def animate(m,values):
    socket=factor(m)
    for f,value in zip(frames,values):
        socket.default_value=value
        socket.keyframe_insert('default_value',frame=f)
def set_window(o):
    o.animation_data_clear()
    for f,hidden in ((1,True),(193,False),(252,True)):
        o.hide_render=hidden
        o.hide_viewport=hidden
        o.keyframe_insert('hide_render',frame=f)
        o.keyframe_insert('hide_viewport',frame=f)
if source!=target:
    assert source.name=='S04_matched_glitch_v066.blend' and not target.exists()
    indices=[(k,j) for k in range(24) for j in range(4)]
    envelopes={i:[] for i in indices}
    for f in frames:
        scene.frame_set(f)
        for i in indices:
            envelopes[i].append(factor(material(tile(*i,second=True))).default_value)
    # Recover the original across-strip intensity profile even for cells that
    # were gated off in the first pattern. The carrier stores its ungated envelope.
    scene.frame_set(82)
    for k in range(24):
        carrier=material(band(k))
        band_peak=factor(carrier).default_value
        m=clean_copy(carrier)
        for prefix in ('STEEL-ATTACHED resonance band ','STEEL THICKNESS response '):
            obj=scene.objects[f'{prefix}{k}.001']
            obj.material_slots[0].material=m
            set_window(obj)
        animate(m,[band_peak*max(envelopes[k,j][idx] for j in range(4)) for idx in range(len(frames))])
        for j in range(4):
            obj=tile(k,j,second=True)
            ref=material(tile(k,j))
            m=clean_copy(ref)
            obj.material_slots[0].material=m
            peak=band_peak*9.5
            animate(m,[peak*v for v in envelopes[k,j]])
    scene.frame_set(201)
    scene.render.filepath='//../Cache/P01-P04_glitch_v067/f'
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target))
    scene=bpy.context.scene
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
def render(f):
    scene.frame_set(f)
    scene.render.filepath=str(cache/f'f{f:04}.png')
    start=perf_counter()
    bpy.ops.render.render(write_still=True)
    return perf_counter()-start
scene.frame_set(201)
bpy.ops.render.render()
times={}
for f in dict.fromkeys((201,215,234,*frames)):
    secs=render(f)
    if secs>=5:secs=render(f)
    assert secs<5,(f,secs)
    times[f]=secs
for f in range(1,433):
    if f in times:continue
    old=shot/'Cache/P01-P04_glitch_v066'/f'f{f:04}.png'
    dst=cache/old.name
    if not dst.exists():os.link(old,dst)
assert len(list(cache.glob('f????.png')))==432
(cache/'render-times.json').write_text(json.dumps(times))
