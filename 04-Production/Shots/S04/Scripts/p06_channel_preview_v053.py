from math import cos, sin, pi
from pathlib import Path
from time import perf_counter
import json
import os
import bpy

source = Path(bpy.data.filepath)
shot = source.parent.parent
scene = bpy.context.scene
candidate = shot / "Scenes/S04_P06_channel_preview_v053.blend"
out = shot / "Cache/P06-channel-v053"
out.mkdir(exist_ok=True, parents=True)
objects = scene.objects
fluid = objects["Stationary organic fluid-filled channel volume"]
cement = objects["Cement either side of organic gap A"]
inner, outer = .1698625, .22225
start, end = -2.29, -1.22

def boundary(x):
    t = min(1., max(0., (x + 2.5) / 2.1))
    envelope = sin(pi*t)**.78
    return inner + (outer-inner)*(.012 + envelope*(.62 + .09*sin(3*pi*t+.4) + .045*sin(7*pi*t)))


if source != candidate:
    assert source.name == 'S04_stronger-sensor_v052.blend'
    bpy.context.preferences.filepaths.save_version=0
    shoulder = cement.copy()
    shoulder.data = fluid.data.copy()
    shoulder.name = "P06 cement surrounding the channel"
    cement.users_collection[0].objects.link(shoulder)
    shoulder.material_slots[0].link = 'OBJECT'
    shoulder.material_slots[0].material = cement.material_slots[0].material
    # The legacy cut cap is a single planar ngon. Loft its replacement in
    # short axial sections so its silhouette follows the actual fluid boundary.
    def loft(obj, low, high, bottom, top, divisions):
        mat = obj.material_slots[0].material
        verts, faces = [], []
        stride = 2*(divisions+1)
        for i in range(97):
            t = i/96
            x = start+(end-start)*t
            for radius in (bottom,top):
                for j in range(divisions+1):
                    a=low+(high-low)*j/divisions
                    r=radius(t,a)
                    verts.append((x,r*cos(a),r*sin(a)))
            k=i*stride
            for j in range(divisions):
                v=k+j
                w=v+divisions+1
                if i<96:
                    faces.extend([(v,v+stride,v+stride+1,v+1),(w,w+1,w+stride+1,w+stride)])
                if i in (0,96):
                    face=(v,v+1,w+1,w)
                    faces.append(face if i==96 else face[::-1])
            if i<96:
                for j in (0,divisions):
                    v=k+j
                    w=v+divisions+1
                    face=(v,w,w+stride,v+stride)
                    faces.append(face if j==0 else face[::-1])
        mesh=bpy.data.meshes.new(obj.name+' P06')
        mesh.from_pydata(verts,[],faces)
        mesh.update()
        obj.data=mesh
        mesh.materials.append(mat)
        obj.material_slots[0].material=mat
    rim=.68
    side=.30
    floor=lambda t,a:inner+.00002
    rock=lambda t,a:outer
    def interface(t,a):
        # Rounded footprint across the casing and a pinched tip in the axial cut.
        spread=.018+.982*sin((a-side)/(rim-side)*pi/2)**.85
        return floor(t,a)+(boundary(-2.5+2.1*t)-inner)*spread
    loft(cement,-2.46159,side,floor,rock,38)
    loft(fluid,side,rim,floor,interface,14)
    loft(shoulder,side,rim,interface,rock,14)
    objects["Cement either side of organic gap B"].hide_render=True
    for name, old, new in (("Cement uphole continuation",-2.5,start),("Cement downhole supported interval",-.4,end)):
        for v in objects[name].data.vertices:
            if abs(v.co.x-old)<.00001:
                v.co.x=new
    scene.frame_set(290)
    bpy.ops.wm.save_as_mainfile(filepath=str(candidate),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(candidate))
    scene = bpy.context.scene
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
scene.render.resolution_x,scene.render.resolution_y,scene.render.resolution_percentage=960,540,100
scene.eevee.taa_render_samples=4
scene.render.image_settings.file_format='PNG'
scene.render.image_settings.compression=12
def render(frame,path):
    scene.frame_set(frame)
    scene.render.filepath=str(path)
    t=perf_counter()
    bpy.ops.render.render(write_still=True)
    return perf_counter()-t
render(290,out/'warm.png')
times={}
frames=[258,290,313] if not os.getenv('P06_BATCH') else range(241,325)
for f in frames:
    sec=render(f,out/f'f{f:04}.png')
    if sec>=5:
        sec=render(f,out/f'f{f:04}.png')
    assert sec<5,(f,sec)
    times[f]=sec
(out/('batch.json' if os.getenv('P06_BATCH') else 'bench.json')).write_text(json.dumps(times))


