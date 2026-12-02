"""Four static direction studies, rendered with the P06 camera and geometry."""
from pathlib import Path
from math import pi, cos, sin
from time import perf_counter
import json
import bpy

source=Path(bpy.data.filepath)
assert source.name=='S04_P01_P04_rigid_PE_v057.blend'
scene=bpy.context.scene
out=source.parent.parent/'Previews/P01-P04_concepts_v058'
out.mkdir(exist_ok=True,parents=True)
group=bpy.data.node_groups.new('Acoustic section | static studies','ShaderNodeTree')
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
def stripes(cycles,phase,power):
    carrier=op('COSINE',mul(2*pi,plus(cycles,phase)))
    return op('POWER',mul(.5,plus(1,carrier)),power)

station,phase,steel_level,transfer=[parameter(k) for k in ('Station','Reflection phase','Wall envelope','Transferred envelope')]
position=node('ShaderNodeNewGeometry','World position').outputs['Position']
dx=sub(projection((1,0,0)),station)
radius=projection((0,cos(.68),sin(.68)))
tangent=projection((0,-sin(.68),cos(.68)))
side=squared(mul(dx,1/.016))
across=mul(sub(radius,.15886),1/.01091)
# Gently bowed wavefronts intersect the section face at four distinct depths.
# Keep a dark interval between crests even at the highest exposure.
bow=mul(.28,side)
wall_pattern=stripes(plus(mul(across,3.85),bow),phase,4.2)
wall_window=mul(op('GREATER_THAN',across,.035),op('LESS_THAN',across,.965))
wall=mul(mul(wall_window,wall_pattern),taper(plus(side,squared(mul(tangent,1/.009)))))
# Transmitted wavefronts originate at the same point on the outer steel face.
# Elliptical contours open into the immediately adjacent backing.
outside=mul(sub(radius,.16977),1/.011)
rr=op('SQRT',plus(squared(mul(dx,1/.018)),squared(outside)))
arcs=stripes(mul(rr,2.55),mul(.5,phase),4)
backing=mul(op('GREATER_THAN',outside,0),mul(arcs,taper(plus(mul(1.8,squared(rr)),squared(mul(tangent,1/.009))))))
dest=node('NodeGroupOutput','Static pressure and absorption')
feed(mul(wall,steel_level),dest.inputs['Steel'])
feed(mul(backing,transfer),dest.inputs['Backing'])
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
    ('01_cement_active',82,-.32,.10,2.5,.10),
    ('02_cement_transfer_decay',91,-.32,.42,.28,.85),
    ('03_fluid_sustained',203,-1.5,.42,1.75,.85),
    ('04_fluid_later_decay',213,-1.5,.72,.57,.23),
]
# Warm the actual proof shaders before timing renders.
def setup(study):
    name,frame,x,p,wall_strength,back_strength=study
    scene.frame_set(frame)
    for socket,v in zip((station,phase,steel_level,transfer),(x,p,wall_strength,back_strength)):
        socket.default_value=v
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
