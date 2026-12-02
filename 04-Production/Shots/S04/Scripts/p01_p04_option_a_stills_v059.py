"""Four static direction studies, rendered with the P06 camera and geometry."""
from pathlib import Path
from math import pi, cos, sin
from time import perf_counter
import json
import sys
import bpy

source=Path(bpy.data.filepath)
assert source.name=='S04_P01_P04_rigid_PE_v057.blend'
scene=bpy.context.scene
contact_study='--backing-contact' in sys.argv
version='v060' if contact_study else 'v059'
out=source.parent.parent/'Previews'/f'P01-P04_Option-A_{version}'
out.mkdir(exist_ok=True,parents=True)
group=bpy.data.node_groups.new('Option A | reflected fronts in rigid steel','ShaderNodeTree')
for label in ('Steel','Backing','Section contrast'):
    group.interface.new_socket(name=label,in_out='OUTPUT',socket_type='NodeSocketFloat')
def node(kind,label):
    n=group.nodes.new(kind)
    n.label=label
    return n
def feed(v,s):
    if isinstance(v,bpy.types.NodeSocket):
        group.links.new(v,s)
    else:
        s.default_value=v
def op(kind,a,b=0):
    n=node('ShaderNodeMath',kind)
    n.operation=kind
    feed(a,n.inputs[0])
    feed(b,n.inputs[1])
    return n.outputs[0]
def parameter(name):
    return node('ShaderNodeValue',name).outputs[0]
def projection(axis):
    n=node('ShaderNodeVectorMath','Section coordinate')
    n.operation='DOT_PRODUCT'
    feed(position,n.inputs[0])
    n.inputs[1].default_value=axis
    return n.outputs['Value']
def plus(a,b):return op('ADD',a,b)
def mul(a,b):return op('MULTIPLY',a,b)
def sub(a,b):return op('SUBTRACT',a,b)
def squared(a):return mul(a,a)
def taper(distance):
    return op('EXPONENT',mul(-1,distance))
station=parameter('Pulse station along casing')
phase=parameter('Travel in wall thicknesses')
steel_level=parameter('Ring-down amplitude')
position=node('ShaderNodeNewGeometry','World position').outputs['Position']
dx=sub(projection((1,0,0)),station)
radius=projection((0,cos(.68),sin(.68)))
tangent=projection((0,-sin(.68),cos(.68)))
side=squared(mul(dx,1/.0105))
across=mul(sub(radius,.15886),1/.01091)
# A short incident packet and its mirror across the outer wall. The
# opposite curvature of the two fronts shows which surface reflected it.
bow=mul(.26,side)
def line(distance):
    return taper(squared(mul(distance,1/.044)))
def packet(distance):
    return plus(line(distance),mul(.52,line(plus(distance,.215))))
outbound=packet(plus(sub(across,phase),bow))
inbound=packet(plus(sub(sub(2,across),phase),bow))
fronts=op('MAXIMUM',outbound,inbound)
# A weak earlier round trip completes the pair at the inner boundary.
residual=mul(.35,packet(plus(sub(plus(across,1),phase),bow)))
window=mul(op('GREATER_THAN',across,.022),op('LESS_THAN',across,.978))
wall=mul(mul(window,op('MAXIMUM',fronts,residual)),taper(plus(side,squared(mul(tangent,1/.009)))))
dest=node('NodeGroupOutput','Static reflection study')
feed(mul(wall,steel_level),dest.inputs['Steel'])
if contact_study:
    # One short, bowed continuation of the incident front at the interface.
    # A compact spatial envelope pins the cue to a shallow volume of backing.
    depth=sub(radius,.16977)
    crest=mul(.00135,sub(1,squared(mul(dx,1/.0055))))
    profile=taper(squared(mul(sub(depth,crest),1/.00078)))
    footprint=taper(plus(squared(mul(dx,1/.0055)),squared(mul(tangent,1/.0045))))
    shallow=mul(op('GREATER_THAN',depth,0),op('LESS_THAN',depth,.0028))
    strength=mul(.105,steel_level)
    feed(mul(strength,mul(shallow,mul(profile,footprint))),dest.inputs['Backing'])
steel=scene.objects['STEEL - capped true source section']
assert not steel.modifiers and steel.data.shape_keys is None
contrast=mul(.56,mul(op('MINIMUM',1,steel_level),taper(plus(side,squared(mul(tangent,1/.009))))))
feed(contrast,dest.inputs['Section contrast'])
seen=set()
for obj in scene.objects:
    for slot in obj.material_slots:
        m=slot.material
        if not m or m in seen or not m.name.startswith('PE local |'):continue
        seen.add(m)
        tree=m.node_tree
        old=next(n for n in tree.nodes if n.type=='GROUP' and n.node_tree.name.startswith('P01 P04 acoustic energy'))
        emitter=next(n for n in tree.nodes if n.type=='EMISSION' and n.inputs['Strength'].is_linked and n.inputs['Strength'].links[0].from_node==old)
        wall_mat=obj==steel
        old.node_tree=group
        tree.links.new(old.outputs['Steel' if wall_mat else 'Backing'],emitter.inputs['Strength'])
        if wall_mat:
            add=next(link.to_node for link in emitter.outputs[0].links if link.to_node.type=='ADD_SHADER')
            base=add.inputs[0].links[0].from_socket
            shade=tree.nodes.new('ShaderNodeMixShader')
            tree.links.new(base,shade.inputs[1])
            tree.links.new(old.outputs['Section contrast'],shade.inputs[0])
            tree.links.new(shade.outputs[0],add.inputs[0])
        emitter.inputs['Color'].default_value=(.15,1.0,1.17,1) if wall_mat else (.12,.83,.91,1)
assert len(seen)>=3
scene.render.resolution_x,scene.render.resolution_y,scene.render.resolution_percentage=1280,720,100
scene.eevee.taa_render_samples=6
scene.render.image_settings.file_format='PNG'
studies=[
    ('01_cement_early',82,-.32,1.05,2.8),
    ('02_cement_late',94,-.32,1.38,.11),
    ('03_fluid_early',194,-1.5,1.05,2.8),
    ('04_fluid_late',206,-1.5,1.38,1.12),
]
def setup(study):
    name,frame,x,p,gain=study
    scene.frame_set(frame)
    for socket,value in zip((station,phase,steel_level),(x,p,gain)):
        socket.default_value=value
if __name__ in ('__main__', '__blender__'):
    setup(studies[0])
    bpy.ops.render.render()
    times={}
    for study in studies:
        setup(study)
        name=study[0]
        scene.render.filepath=str(out/(name+'.png'))
        start=perf_counter()
        bpy.ops.render.render(write_still=True)
        times[name]=perf_counter()-start
        assert times[name]<5,(name,times[name])
    print('STILL TIMINGS',json.dumps(times),flush=True)
