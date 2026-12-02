"""Repair the internal radial partition and stabilize CAD edges during the landing."""
from pathlib import Path
from statistics import median
from time import perf_counter
import json
import math
import sys
import bpy
import bmesh
from mathutils import Vector

source = Path(bpy.data.filepath)
shot = source.parent.parent
target = shot / "Scenes/S04_cylinder_and_wire_continuity_v075.blend"
cache = shot / "Cache/P03_continuity_v075"
cache.mkdir(exist_ok=True)
scene = bpy.context.scene
if source != target:
    assert source.name == "S04_inner_wall_groove_v074.blend" and not target.exists()
    mesh = scene.objects["STEEL - capped true source section"].data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    partition = []
    for face in bm.faces:
        angles = [math.atan2(v.co.z, v.co.y) for v in face.verts]
        if face.material_index == 0 and max(abs(a+math.pi/2) for a in angles)<1e-5:
            partition.append(face)
    assert len(partition) == 80
    bmesh.ops.delete(bm, geom=partition, context="FACES")
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-6)
    bm.to_mesh(mesh)
    bm.free()
    depth = mesh.attributes["ComputedWearDepth_m"]
    radii = [(math.hypot(v.co.y,v.co.z), d.value) for v,d in zip(mesh.vertices,depth.data)]
    bore = median(r-d for r,d in radii if r<.165)
    for v,(r,d) in zip(mesh.vertices,radii):
        if r < .165:
            v.co.y *= (bore+d)/r
            v.co.z *= (bore+d)/r
    mesh.update()
    # Several longitudinal strips of bore had accidentally inherited the flat cut-face finish.
    reassigned = 0
    for face in mesh.polygons:
        if face.material_index == 1 and all(math.hypot(mesh.vertices[i].co.y,mesh.vertices[i].co.z)<.165 for i in face.vertices):
            face.material_index = 0
            reassigned += 1
    assert reassigned == 200
    # Curved bore and outer barrel shade smoothly, independent of planar cut faces.
    # Retain the local slope of the approved groove from its geometry.
    inner_normals = {}
    for p in mesh.polygons:
        if p.material_index==0:
            p.use_smooth=True
            for i in p.vertices:
                inner_normals.setdefault(i,Vector((0,0,0)))
                inner_normals[i] += p.normal
    normals = [None]*len(mesh.loops)
    for p in mesh.polygons:
        for li in p.loop_indices:
            i=mesh.loops[li].vertex_index
            v=mesh.vertices[i].co
            if p.material_index!=0:
                n=p.normal
            elif depth.data[i].value>1e-7:
                n=inner_normals[i].normalized()
            else:
                sign=-1 if math.hypot(v.y,v.z)<.165 else 1
                n=Vector((0,sign*v.y,sign*v.z)).normalized()
            normals[li]=tuple(n)
    mesh.normals_split_custom_set(normals)
    edges=bpy.data.materials["v033 accepted CAD edges"]
    edges.surface_render_method="DITHERED"
    scene.frame_set(335)
    scene.render.filepath="//../Cache/P03_continuity_v075/f"
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target))
    scene=bpy.context.scene
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
proof="--proof" in sys.argv
samples=[323,324,326,328,329,332,333,335,336,345,400,82,201]
scene.frame_set(335)
bpy.ops.render.render()
times={}
for f in dict.fromkeys(samples if proof else [*samples,*range(1,433)]):
    scene.frame_set(f)
    scene.render.filepath=str(cache/f"f{f:04}.png")
    for attempt in range(2):
        start=perf_counter()
        bpy.ops.render.render(write_still=True)
        elapsed=perf_counter()-start
        if elapsed<5: break
    assert elapsed<5,(f,elapsed)
    times[f]=elapsed
(cache/("proof-times.json" if proof else "render-times.json")).write_text(json.dumps(times))

