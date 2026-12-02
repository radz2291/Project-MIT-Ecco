"""P01/P04 shot-local light response for the rigid pulse-echo section."""
from math import cos, sin, pi, exp
from pathlib import Path
from time import perf_counter
import bpy
import json
import sys

source=Path(bpy.data.filepath)
shot=source.parent.parent
target=shot/'Scenes/S04_P01_P04_rigid_PE_v057.blend'
cache=shot/'Cache/P01-P04-v057'
cache.mkdir(parents=True,exist_ok=True)
scene=bpy.context.scene
inner,outer=.15886,.16977
angle=.68
half_trip=3.8
events=[(-.32,79.25,5.4),(-1.50,191.25,10.5)]

def response_group():
    group=bpy.data.node_groups.new('P01 P04 acoustic energy at steel wall','ShaderNodeTree')
    for name in ('Steel','Backing'):
        group.interface.new_socket(name=name,in_out='OUTPUT',socket_type='NodeSocketFloat')
    def node(kind,label):
        n=group.nodes.new(kind)
        n.label=label
        return n
    def connect(value,socket):
        if isinstance(value,bpy.types.NodeSocket):
            group.links.new(value,socket)
        else:
            socket.default_value=value
    def op(kind,a,b=0):
        n=node('ShaderNodeMath',kind.title())
        n.operation=kind
        connect(a,n.inputs[0])
        connect(b,n.inputs[1])
        return n.outputs[0]
    def control(label):
        return node('ShaderNodeValue',label).outputs[0]
    def project(axis):
        n=node('ShaderNodeVectorMath','Project onto section axis')
        n.operation='DOT_PRODUCT'
        connect(position,n.inputs[0])
        n.inputs[1].default_value=axis
        return n.outputs['Value']
    def square(distance,width):
        u=op('MULTIPLY',distance,1/width)
        return op('MULTIPLY',u,u)
    def falloff(squared):
        return op('EXPONENT',op('MULTIPLY',squared,-1))
    position=node('ShaderNodeNewGeometry','Fixed surface position').outputs['Position']
    x=project((1,0,0))
    radial=project((0,cos(angle),sin(angle)))
    tangent=project((0,-sin(angle),cos(angle)))
    station=control('Pulse station')
    depth=control('Through-wall position')
    steel_gain=control('Steel energy')
    backing_gain=control('Transferred energy')
    for f in range(1,433):
        center,start,tau=events[int(f>=160)]
        age=f-start
        # First transit uses identical intensity, width and phase for both hits.
        travel=max(0,age)/half_trip
        distance=1-abs(travel%2-1)
        envelope=min(1,max(0,age)/1.65)*exp(-max(age-half_trip,0)/tau) if 0<age<60 else 0
        # Each outer-surface arrival deposits a small, quickly dissipating amount.
        deposited=0.
        if 0<age<60:
            for i in range(8):
                arrival=(2*i+1)*half_trip
                dt=age-arrival
                if dt>0:
                    deposited+=(1-exp(-dt/1.0))*exp(-dt/4.6)*exp(-(arrival-half_trip)/tau)
        for socket,value in ((station,center),(depth,inner+(outer-inner)*distance),
                             (steel_gain,envelope),(backing_gain,deposited)):
            socket.default_value=value
            socket.keyframe_insert('default_value',frame=f)
    lateral=op('ADD',square(op('SUBTRACT',x,station),.014),square(tangent,.017))
    wall=falloff(op('ADD',lateral,square(op('SUBTRACT',radial,depth),.00375)))
    # Backing illumination is fixed at the outside wall and dies off into the adjacent material.
    beyond=op('MAXIMUM',0,op('SUBTRACT',radial,outer))
    backing=falloff(op('ADD',lateral,square(beyond,.0068)))
    output=node('NodeGroupOutput','Local response')
    connect(op('MULTIPLY',wall,steel_gain),output.inputs['Steel'])
    connect(op('MULTIPLY',backing,backing_gain),output.inputs['Backing'])
    layers={}
    slots={}
    def layer(n):
        if n.name not in layers:
            layers[n.name]=1+max((layer(link.from_node) for port in n.inputs for link in port.links),default=-1)
        return layers[n.name]
    for n in group.nodes:
        col=layer(n)
        row=slots.get(col,0)
        n.location=(col*220,-row*200)
        slots[col]=row+1
    return group

if source!=target:
    assert source.name=='S04_P06_channel_materials_v055.blend' and not target.exists()
    for obj in list(scene.objects):
        if obj.name.startswith(('STEEL-ATTACHED resonance band','STEEL THICKNESS response',
                                'STEEL-BOUND acquisition segment','Casing response tail')):
            for col in list(obj.users_collection):
                col.objects.unlink(obj)
    steel=scene.objects['STEEL - capped true source section']
    assert not steel.modifiers and not steel.data.shape_keys
    group=response_group()
    copies={}
    for obj in scene.objects:
        for slot in obj.material_slots:
            mat=slot.material
            if not mat:
                continue
            wall=obj==steel
            if not wall and mat.name not in ('P06 matte cement v054','P06 stationary mud v054'):
                continue
            if mat not in copies:
                updated=mat.copy()
                updated.name='PE local | '+mat.name
                tree=updated.node_tree
                output=next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output)
                previous=output.inputs['Surface'].links[0].from_socket
                control=tree.nodes.new('ShaderNodeGroup')
                control.node_tree=group
                emission=tree.nodes.new('ShaderNodeEmission')
                emission.inputs['Color'].default_value=((.77,1.2,1.28,1) if wall else
                    ((.67,.57,.34,1) if 'cement' in mat.name else (.25,.71,.78,1)))
                add=tree.nodes.new('ShaderNodeAddShader')
                control.location=(output.location.x-440,output.location.y-260)
                emission.location=(output.location.x-220,output.location.y-230)
                add.location=output.location
                output.location.x+=210
                tree.links.new(control.outputs['Steel' if wall else 'Backing'],emission.inputs['Strength'])
                tree.links.new(previous,add.inputs[0])
                tree.links.new(emission.outputs[0],add.inputs[1])
                tree.links.new(add.outputs[0],output.inputs['Surface'])
                copies[mat]=updated
            slot.link='OBJECT'
            slot.material=copies[mat]
    scene.frame_set(82)
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target))
    scene=bpy.context.scene
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
scene.render.resolution_x,scene.render.resolution_y,scene.render.resolution_percentage=960,540,100
scene.eevee.taa_render_samples=4
scene.render.image_settings.file_format='PNG'
scene.render.image_settings.compression=12
def render(f,path):
    scene.frame_set(f)
    scene.render.filepath=str(path)
    t=perf_counter()
    bpy.ops.render.render(write_still=True)
    return perf_counter()-t
batch='--batch' in sys.argv
render(82,cache/'warm.png')
times={}
for f in (range(61,249) if batch else (82,85,87,94,194,197,199,206)):
    elapsed=render(f,cache/f'f{f:04}.png')
    if elapsed>=5:
        elapsed=render(f,cache/f'f{f:04}.png')
    assert elapsed<5,(f,elapsed)
    times[f]=elapsed
(cache/('batch.json' if batch else 'bench.json')).write_text(json.dumps(times))
