"""P01/P04: local, illustrative damped flex of the steel at each pulse contact."""
from pathlib import Path
from math import atan2, cos, exp, hypot, pi, sin
from time import perf_counter
import json
import sys
import bpy
import bmesh

source = Path(bpy.data.filepath)
shot = source.parent.parent
candidate = shot/'Scenes/S04_P01_P04_casing_ring_v056.blend'
out = shot/'Cache/P01-P04-v056'
out.mkdir(exist_ok=True, parents=True)
scene = bpy.context.scene
# The send head reaches the wall 2.75 frames before its visible crest arrives.
events = [('Cement', -.32, 79.25, 5.2), ('Fluid', -1.50, 191.25, 10.0)]
angle = .68
period = 8.4
amplitude = .003
def level(age,damping):
    if age <= 0:
        return 0.
    peak=period/4
    # Common first outward excursion, followed by a support-dependent free decay.
    if age < peak:
        return sin(pi*age/(2*peak))**2
    dt=age-peak
    decay=exp(-dt/damping)
    return decay*(cos(2*pi*dt/period)+period/(2*pi*damping)*sin(2*pi*dt/period))

if source!=candidate:
    assert source.name=='S04_P06_channel_materials_v055.blend' and not candidate.exists()
    original=scene.objects['STEEL - capped true source section']
    assert original.animation_data is None and not original.hide_render
    legacy=('STEEL-ATTACHED resonance band','STEEL THICKNESS response','STEEL-BOUND acquisition segment','Casing response tail')
    old=[o for o in scene.objects if o.name.startswith(legacy)]
    for obj in old:
        # Unlink the legacy overlays locally, leaving their shared sources intact.
        for col in list(obj.users_collection):
            col.objects.unlink(obj)
    ringing=original.copy()
    ringing.data=original.data.copy()
    ringing.name='Casing localized flex at pulse contact'
    original.users_collection[0].objects.link(ringing)
    # Subpixel depth separation keeps the coplanar cut faces from flickering.
    ringing.location.z += .00022
    mesh=ringing.data
    bm=bmesh.new()
    bm.from_mesh(mesh)
    for label,center,onset,damping in events:
        for step in range(-20,21):
            bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
                plane_co=(center+step*.0035,0,0), plane_no=(1,0,0),dist=.0000002)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    ringing.shape_key_add(name='Rest')
    intervals=[]
    for label,center,onset,damping in events:
        key=ringing.shape_key_add(name=label+' backed ring')
        key.slider_min=-1.
        key.slider_max=1.
        for point in key.data:
            x,y,z=point.co
            ax=(x-center)/.023
            arc=(atan2(z,y)-angle)/.20
            if abs(ax)>3 or abs(arc)>3:
                continue
            weight=exp(-ax*ax-arc*arc)
            r=hypot(y,z)
            # The outer surface is constrained by the backing. Concentrate the
            # visible excursion on the inside lip of the section.
            radial=min(1.,max(0.,(.1698625-r)/.008))
            offset=amplitude*weight*(.12+.88*radial)
            point.co.y+=y/r*offset
            point.co.z+=z/r*offset
        first=int(onset)
        last=first+(31 if label=='Cement' else 52)
        intervals.append((first,last))
        for f in range(first,last+1):
            key.value=level(f-onset,damping) if f<last else 0.
            key.keyframe_insert('value',frame=f)
    for f in range(1,433):
        use_flex=any(lo<=f<=hi for lo,hi in intervals)
        for obj,hidden in ((original,use_flex),(ringing,not use_flex)):
            if f==1 or hidden!=obj.hide_render:
                obj.hide_render=hidden
                obj.hide_viewport=hidden
                obj.keyframe_insert('hide_render',frame=f)
                obj.keyframe_insert('hide_viewport',frame=f)
    scene.frame_set(82)
    bpy.ops.wm.save_as_mainfile(filepath=str(candidate),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(candidate))
    scene=bpy.context.scene

assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
scene.render.resolution_x,scene.render.resolution_y,scene.render.resolution_percentage=960,540,100
scene.eevee.taa_render_samples=4
scene.render.image_settings.file_format='PNG'
scene.render.image_settings.compression=12
def render(f,path):
    scene.frame_set(f)
    scene.render.filepath=str(path)
    start=perf_counter()
    bpy.ops.render.render(write_still=True)
    return perf_counter()-start
batch='--batch' in sys.argv
render(82,out/'warm.png')
times={}
for f in (range(61,249) if batch else (79,82,86,194,203,217)):
    secs=render(f,out/f'f{f:04}.png')
    if secs>=5:
        secs=render(f,out/f'f{f:04}.png')
    assert secs<5,(f,secs)
    times[f]=secs
(out/('batch.json' if batch else 'bench.json')).write_text(json.dumps(times))

