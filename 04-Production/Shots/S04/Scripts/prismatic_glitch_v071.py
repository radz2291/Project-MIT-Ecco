"""Casing-bound mosaic study with a packed tile atlas and the approved impact timings."""
import json
import os
from pathlib import Path
from random import Random
from time import perf_counter

import bpy
import numpy as np

scene = bpy.context.scene
source = Path(bpy.data.filepath)
shot = source.parent.parent
native = shot / "Scenes/S04_prismatic_glitch_v071.blend"
cache = shot / "Cache/P01-P04_glitch_v071"
cache.mkdir(exist_ok=True)
assert source.name == "S04_intro_light_hold_v070.blend" and not native.exists()

# Build a single atlas for both stations. Each plate has a dark joint and an
# inset face. The varied widths and occasional split face break up the checkerboard.
unit = 64
pixels = np.zeros((4*unit, 24*unit, 4), dtype=np.float32)
pixels[:, :, :] = (.008, .045, .066, .88)
palette = [(.012,.14,.20), (.015,.32,.43), (.015,.65,.79),
           (.03,.91,1.0), (.15,.98,1.0), (.67,1.0,1.0)]
rng = Random(7104)
for k in range(24):
    for j in range(4):
        cell = pixels[j*unit:(j+1)*unit, k*unit:(k+1)*unit]
        cut = rng.choice([0,0,0,23,39,48])
        for left,right in ([(3,61)] if not cut else [(3,cut-1),(cut+2,61)]):
            color = np.array(rng.choices(palette,weights=[13,22,24,23,13,5])[0])
            low = rng.choice([4,6,9])
            high = rng.choice([52,56,59,61])
            cell[low:high,left:right,:3] = color * np.linspace(.76,1,high-low)[:,None,None]
            cell[low:high,left:right,3] = 1
            if rng.random()<.48:
                cell[high-3:high,left:right,:3] = np.minimum(1,color*.75 + (.10,.21,.23))
atlas = bpy.data.images.new("Glitch mosaic - petrol to ice cyan", width=24*unit, height=4*unit, alpha=True)
atlas.colorspace_settings.name = "Non-Color"
atlas.pixels.foreach_set(pixels.ravel())
atlas.pack()

for k in range(24):
    for j in range(4):
        for suffix in ("",".001"):
            obj = scene.objects[f"STEEL-BOUND acquisition segment ({k}, {j}){suffix}"]
            if obj.data.users > 1:
                obj.data = obj.data.copy()
            mesh = obj.data
            uv = mesh.uv_layers.new(name="Mosaic cell")
            for poly in mesh.polygons:
                points = [mesh.vertices[i].co for i in poly.vertices]
                # For a curved strip unwrap along its transverse axis locally.
                xs = [p.x for p in points]
                ys = [p.y for p in points]
                zs = [p.z for p in points]
                across = ys if max(ys)-min(ys)>max(zs)-min(zs) else zs
                for i,loop in enumerate(poly.loop_indices):
                    u = (xs[i]-min(xs))/max(1e-9,max(xs)-min(xs))
                    v = (across[i]-min(across))/max(1e-9,max(across)-min(across))
                    uv.data[loop].uv = ((k+(.5+63*u)/64)/24,(j+(.5+63*v)/64)/4)
            tree = obj.active_material.node_tree
            coords = tree.nodes.new("ShaderNodeUVMap")
            coords.uv_map = uv.name
            tex = tree.nodes.new("ShaderNodeTexImage")
            tex.image = atlas
            tree.links.new(coords.outputs["UV"],tex.inputs["Vector"])
            tree.links.new(tex.outputs["Color"],tree.nodes["Emission"].inputs["Color"])

scene.frame_set(82)
scene.render.filepath = "//../Cache/P01-P04_glitch_v071/f"
bpy.ops.wm.save_as_mainfile(filepath=str(native), compress=True)
bpy.ops.wm.open_mainfile(filepath=str(native))
scene = bpy.context.scene
assert bpy.data.images[atlas_name := "Glitch mosaic - petrol to ice cyan"].packed_file
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
changed = set(range(79,115)) | set(range(193,253))
scene.frame_set(82)
bpy.ops.render.render()
times = {}
for f in dict.fromkeys((82,201,215,*sorted(changed))):
    scene.frame_set(f)
    scene.render.filepath = str(cache / f"f{f:04}.png")
    for attempt in range(2):
        start = perf_counter()
        bpy.ops.render.render(write_still=True)
        elapsed = perf_counter()-start
        if elapsed < 5:
            break
    assert elapsed < 5,(f,elapsed)
    times[f] = elapsed
for f in set(range(1,433))-changed:
    name = f"f{f:04}.png"
    os.link(shot/"Cache/P01-P04_glitch_v070"/name, cache/name)
(cache/"render-times.json").write_text(json.dumps(times))
