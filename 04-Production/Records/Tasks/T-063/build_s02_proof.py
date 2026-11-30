import bpy,sys,json,time,math,hashlib
from pathlib import Path
from mathutils import Vector
R=Path('C:/Users/RZ1/Desktop/RZ/261013-MIT-Ecco')
P=R/'04-Production/Shots/S02/ECCO-063_Cap-Exchange-Proof_v001'
P.mkdir(parents=True,exist_ok=True)
s=bpy.context.scene
source=Path(bpy.data.filepath)
source_hash=hashlib.sha256(source.read_bytes()).hexdigest()
sys.path.insert(0,str(R/'04-Production/Shared/Assets/Effects/Waveform/Scripts'))
from pulse_asset_api import get_input,arrival_readouts
event=bpy.data.objects['WF sequence event 1']
original_controls={x.name:str(get_input(event.modifiers[0],x.name)) for x in event.modifiers[0].node_group.interface.items_tree if getattr(x,'in_out','')=='INPUT' and x.socket_type!='NodeSocketGeometry'}
cap_name='TEMP | Imaging port 2 | removable acoustic cap'
def copy_path(collection):
    replacements={}
    for obj in collection.objects:
        if obj.name==cap_name:
            new=obj.copy()
            data=obj.data
            points=[tuple(v.co) for v in data.vertices]
            faces=[tuple(p.vertices) for p in data.polygons if p.normal.z<.9]
            boundary=sorted([v.index for v in data.vertices if v.co.z>.0009],key=lambda i:math.atan2(data.vertices[i].co.y,data.vertices[i].co.x))
            rings=[boundary]
            for ring in range(1,13):
                ids=[]
                for idx in boundary:
                    co=data.vertices[idx].co.copy()
                    co.x*=1-ring/13
                    co.y*=1-ring/13
                    ids.append(len(points));points.append(tuple(co))
                rings.append(ids)
            for a,b in zip(rings,rings[1:]):
                for j in range(len(a)):
                    k=(j+1)%len(a);faces.append((a[j],a[k],b[k],b[j]))
            center=len(points);points.append((0,0,.001))
            for j in range(len(boundary)):
                faces.append((rings[-1][j],rings[-1][(j+1)%len(boundary)],center))
            mesh=bpy.data.meshes.new('ECCO063 local cap face with editable drumhead')
            mesh.from_pydata(points,[],faces);mesh.update()
            for mat in data.materials:mesh.materials.append(mat)
            for f in mesh.polygons:f.use_smooth=True
            new.data=mesh
            new.shape_key_add(name='Supplied flat cap profile')
            flex=new.shape_key_add(name='Illustrative diaphragm flex')
            for v in flex.data:
                if v.co.z>.0009:
                    r=math.hypot(v.co.x,v.co.y)/.02
                    v.co.z+=.003*max(0,1-r*r)**2
            for frame,value in [(300,0),(303,.35),(305,1),(307,0),(309,-.35),(312,0),(354,0)]:
                flex.value=value;flex.keyframe_insert('value',frame=frame)
            new['ECCO063 note']='Illustrative drumhead deformation, 3mm maximum for readability. No engineering magnitude implied.'
            replacements[obj]=new
        elif obj.instance_collection:
            nested=copy_path(obj.instance_collection)
            if nested:
                new=obj.copy();new.instance_collection=nested;replacements[obj]=new
    children={c:copy_path(c) for c in collection.children}
    if not replacements and not any(children.values()):return None
    local=bpy.data.collections.new('ECCO063 | '+collection.name)
    local.instance_offset=collection.instance_offset
    for o in collection.objects:local.objects.link(replacements.get(o,o))
    for c in collection.children:local.children.link(children[c] or c)
    return local
hardware=bpy.data.objects['BHA sequence assembly']
hardware.instance_collection=copy_path(hardware.instance_collection)
assert hardware.instance_collection
# Keep native exchange placement and timing. The first event is the only exchange in this window.
# v027 production look uses Workbench material colors and studio shading.
s.render.engine='BLENDER_WORKBENCH'
s.render.resolution_x=960;s.render.resolution_y=540;s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG'
s.render.use_compositing=False;s.render.use_sequencer=False
s.display.render_aa='8'
rows=[]
for frame,name in [(305,'01_cap_flex_f0305'),(313,'02_outgoing_f0313'),(333,'03_sector_return_f0333')]:
    s.frame_set(frame)
    s.render.filepath=str(P/(name+'.png'))
    t=time.perf_counter();bpy.ops.render.render(write_still=True);dt=time.perf_counter()-t
    rows.append({'frame':frame,'path':s.render.filepath,'seconds':dt,'readouts':arrival_readouts(event)})
    print('PROOF',frame,dt,flush=True)
    assert dt<5,('Render budget exceeded',frame,dt)
s.frame_set(305)
bpy.ops.wm.save_as_mainfile(filepath=str(P/'S02_cap_exchange_proof_v001.blend'),relative_remap=True,compress=True)
assert hashlib.sha256(source.read_bytes()).hexdigest()==source_hash
report={'source':str(source),'source_sha256':source_hash,'proof':bpy.data.filepath,'render_engine':s.render.engine,'render_size':[960,540],'rows':rows,'controls_unchanged':original_controls=={x.name:str(get_input(event.modifiers[0],x.name)) for x in event.modifiers[0].node_group.interface.items_tree if getattr(x,'in_out','')=='INPUT' and x.socket_type!='NodeSocketGeometry'},'pulse_libraries':[l.filepath for l in bpy.data.libraries if 'Waveform' in l.filepath],'flex_m':.003,'frame_ids':[305,313,333]}
(P/'evidence.json').write_text(json.dumps(report,indent=2))
bpy.ops.wm.open_mainfile(filepath=report['proof'],use_scripts=False)
missing=[l.filepath for l in bpy.data.libraries if not Path(bpy.path.abspath(l.filepath)).is_file()]
assert not missing,missing
report['reopened']=True;report['missing_libraries']=missing
report['linked_controls']=[{'name':o.name,'library':o.library.filepath} for o in bpy.data.objects if o.name=='WF_MASTER_CONTROLS' and o.library]
assert len(report['linked_controls'])==1
(P/'evidence.json').write_text(json.dumps(report,indent=2))
print('PROOF_REOPEN_OK')


