"""Reinstate the original acquisition glitch with a slower, brightness-matched fluid response."""
import json
from math import cos, pi
from pathlib import Path
from random import Random
from time import perf_counter

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view

scene=bpy.context.scene
source=Path(bpy.data.filepath)
shot=source.parent.parent
target=shot/'Scenes/S04_matched_glitch_v066.blend'
cache=shot/'Cache/P01-P04_glitch_v066'
cache.mkdir(parents=True,exist_ok=True)
scene.render.resolution_x,scene.render.resolution_y,scene.render.resolution_percentage=960,540,100
scene.eevee.taa_render_samples=4
scene.render.image_settings.compression=12
def render(frame,path):
    scene.frame_set(frame)
    scene.render.filepath=str(path)
    start=perf_counter()
    bpy.ops.render.render(write_still=True)
    return perf_counter()-start
def sample(frame,tiles,label):
    scene.render.image_settings.file_format='OPEN_EXR'
    path=cache/(label+'.exr')
    render(frame,path)
    im=bpy.data.images.load(str(path),check_existing=False)
    pixels=np.empty(len(im.pixels),dtype=np.float32)
    im.pixels.foreach_get(pixels)
    arr=pixels.reshape(im.size[1],im.size[0],4)
    colors=[]
    for obj in tiles:
        center=obj.matrix_world@obj.data.polygons[0].center
        screen=world_to_camera_view(scene,scene.camera,center)
        x,y=int(screen.x*im.size[0]),int(screen.y*im.size[1])
        colors.append(np.median(arr[y-1:y+2,x-1:x+2,:3],axis=(0,1)))
    bpy.data.images.remove(im)
    return np.array(colors)
def curve(t):
    return .5-.5*cos(pi*min(1,max(0,t)))
def lobe(age,start,crest,end):
    if age<=crest:
        return curve((age-start)/(crest-start))
    return 1-curve((age-crest)/(end-crest))
if source!=target:
    assert source.name=='S04_P06_channel_materials_v055.blend' and not target.exists()
    tiles=[scene.objects[f'STEEL-BOUND acquisition segment ({k}, {j})'] for k in range(24) for j in range(4)]
    fluid=[scene.objects[o.name+'.001'] for o in tiles]
    scene.frame_set(82)
    active=np.array([not o.hide_render and o.material_slots[0].material.diffuse_color[3]>.08 for o in tiles])
    rgb=sample(82,tiles,'cement_peak')
    # Use the same axial part of the first flash for each fluid tile's lit colour.
    # The shaders are transparent during transitions, fully colour-matched at their crest.
    active_ids=np.flatnonzero(active)
    refs=np.array([i if active[i] else min(active_ids,key=lambda j:abs(j//4-i//4)+.1*abs(j%4-i%4)) for i in range(96)])
    targets=rgb[refs]
    for o in scene.objects:
        if o.name.endswith('.001') and o.name.startswith(('STEEL-ATTACHED resonance band','STEEL THICKNESS response')):
            o.animation_data_clear()
            o.hide_render=True
            o.hide_viewport=True
    for o in fluid:
        o.animation_data_clear()
        o.hide_render=False
        o.hide_viewport=False
        m=o.material_slots[0].material
        assert m.users==1
        m.animation_data_clear()
        m.node_tree.animation_data_clear()
        m.surface_render_method='BLENDED'
        m.node_tree.nodes['Mix Shader'].inputs[0].default_value=1
        m.node_tree.nodes['Emission'].inputs['Strength'].default_value=1
    def flat(v):
        for o in fluid:
            o.material_slots[0].material.node_tree.nodes['Emission'].inputs[0].default_value=(v,v,v,1)
    flat(0)
    black=sample(201,fluid,'fluid_black')
    flat(1)
    white=sample(201,fluid,'fluid_white')
    inks=np.clip((targets-black)/np.maximum(.001,white-black),0,4)
    rng=Random(66052)
    for i,o in enumerate(fluid):
        m=o.material_slots[0].material
        m.node_tree.nodes['Emission'].inputs[0].default_value=(*inks[i],1.)
    matched=sample(201,fluid,'fluid_matched')
    lum=np.array([.2126,.7152,.0722])
    rel=np.abs((matched-targets)@lum)/np.maximum(.01,targets@lum)
    print('CALIBRATION',np.percentile(rel,[50,90,99]),flush=True)
    (cache/'brightness.json').write_text(json.dumps({'median_relative_error':float(np.median(rel)),'p90_relative_error':float(np.percentile(rel,90))}))
    for i,o in enumerate(fluid):
        m=o.material_slots[0].material
        opacity=m.node_tree.nodes['Mix Shader'].inputs[0]
        start=rng.uniform(0,4) if active[i] else rng.uniform(4,13)
        peak=start+rng.uniform(5,10)
        end=peak+rng.uniform(8,15)
        start2=rng.uniform(20,30)
        peak2=start2+rng.uniform(5,9)
        end2=peak2+rng.uniform(8,15)
        second=rng.uniform(.55,.9) if rng.random()<.57 else 0
        for frame in range(193,252):
            age=frame-193
            opacity.default_value=max(lobe(age,start,peak,end),second*lobe(age,start2,peak2,end2))
            opacity.keyframe_insert('default_value',frame=frame)
        for frame,hidden in [(1,True),(193,False),(252,True)]:
            o.hide_render=hidden
            o.hide_viewport=hidden
            o.keyframe_insert('hide_render',frame=frame)
            o.keyframe_insert('hide_viewport',frame=frame)
    scene.render.image_settings.file_format='PNG'
    scene.frame_set(201)
    scene.render.filepath='//../Cache/P01-P04_glitch_v066/f'
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target))
    scene=bpy.context.scene
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
bench=(82,201,215,234,290,313)
scene.frame_set(82)
bpy.ops.render.render()
times={}
for f in dict.fromkeys((*bench,*range(1,433))):
    path=cache/f'f{f:04}.png'
    elapsed=render(f,path)
    if elapsed>=5:elapsed=render(f,path)
    assert elapsed<5,(f,elapsed)
    times[f]=elapsed
(cache/'render-times.json').write_text(json.dumps(times))
