"""Static Scene 4 studies of the Scene 2 surface-bound reading field."""
from math import cos, sin, pi
from pathlib import Path
from time import perf_counter
import bpy

source = Path(bpy.data.filepath)
assert source.name == 'S04_P01_P04_rigid_PE_v057.blend'
out = source.parent.parent / 'Previews/P01-P04_reading-field_v063'
out.mkdir(parents=True,exist_ok=True)
group = bpy.data.node_groups.new('S04 localized sampling grid','ShaderNodeTree')
for label in ('Steel weight','Backing weight'):
    group.interface.new_socket(name=label,in_out='OUTPUT',socket_type='NodeSocketFloat')
def node(kind,label):
    n=group.nodes.new(kind)
    n.label=label
    return n
def feed(value,socket):
    if isinstance(value,bpy.types.NodeSocket):
        group.links.new(value,socket)
    else:
        socket.default_value=value
def math_op(op,a,b=0):
    n=node('ShaderNodeMath',op)
    n.operation=op
    feed(a,n.inputs[0])
    feed(b,n.inputs[1])
    return n.outputs[0]
def project(axis):
    n=node('ShaderNodeVectorMath','Section coordinate')
    n.operation='DOT_PRODUCT'
    feed(position,n.inputs[0])
    n.inputs[1].default_value=axis
    return n.outputs['Value']
def mul(a,b):return math_op('MULTIPLY',a,b)
def add(a,b):return math_op('ADD',a,b)
def sub(a,b):return math_op('SUBTRACT',a,b)
def sq(a):return mul(a,a)
def fall(a):return math_op('EXPONENT',mul(-1,a))
def gridline(distance,spacing,width):
    # Distance to the closest cell edge, in scene units.
    periodic=math_op('PINGPONG',add(distance,spacing),spacing/2)
    return fall(sq(mul(periodic,1/width)))

position=node('ShaderNodeNewGeometry','Stationary material coordinates').outputs['Position']
station=node('ShaderNodeValue','Axial impact station').outputs[0]
strength=node('ShaderNodeValue','Recorded field strength').outputs[0]
dx=sub(project((1,0,0)),station)
radial=project((0,cos(.68),sin(.68)))
tangent=project((0,-sin(.68),cos(.68)))
depth=sub(radial,.15886)
# Unfold the inner surface and cut face into a single continuous cell coordinate.
surface=add(depth,tangent)
crossbars=gridline(dx,.009,.00027)
rows=gridline(sub(surface,.0013),.00355,.00019)
rails=math_op('MAXIMUM',fall(sq(mul(sub(surface,.0013),1/.00034))),
                       fall(sq(mul(sub(surface,.0084),1/.00034))))
weight=add(.105,math_op('MAXIMUM',mul(.83,rails),math_op('MAXIMUM',mul(.70,crossbars),mul(.62,rows))))
footprint=mul(fall(sq(sq(mul(dx,1/.025)))),fall(sq(mul(tangent,1/.0045))))
field=mul(strength,mul(weight,footprint))
outside=math_op('MAXIMUM',0,sub(depth,.01091))
back_fade=mul(.62,fall(sq(mul(outside,1/.0033))))
dest=node('NodeGroupOutput','Surface field and shallow contact')
feed(field,dest.inputs['Steel weight'])
feed(mul(field,mul(back_fade,math_op('LESS_THAN',outside,.007))),dest.inputs['Backing weight'])
s=bpy.context.scene
steel=s.objects['STEEL - capped true source section']
assert not steel.modifiers and not steel.data.shape_keys
seen=set()
for obj in s.objects:
    for slot in obj.material_slots:
        m=slot.material
        if not m or m in seen or not m.name.startswith('PE local |'):continue
        seen.add(m)
        tree=m.node_tree
        output=next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output)
        old=output.inputs['Surface'].links[0].from_node
        assert old.type=='ADD_SHADER'
        base=old.inputs[0].links[0].from_socket
        control=tree.nodes.new('ShaderNodeGroup')
        control.node_tree=group
        ink=tree.nodes.new('ShaderNodeEmission')
        ink.inputs['Color'].default_value=(.062,.28,.49,1)
        blend=tree.nodes.new('ShaderNodeMixShader')
        tree.links.new(control.outputs['Steel weight' if obj==steel else 'Backing weight'],blend.inputs[0])
        tree.links.new(base,blend.inputs[1])
        tree.links.new(ink.outputs[0],blend.inputs[2])
        tree.links.new(blend.outputs[0],output.inputs['Surface'])
assert len(seen)>=3
s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage=1280,720,100
s.eevee.taa_render_samples=6
s.render.image_settings.file_format='PNG'
studies=[('01_cement_reading',82,-.32,1.),('02_cement_decay',94,-.32,.14),
         ('03_fluid_reading',194,-1.5,1.),('04_fluid_retained',206,-1.5,.64)]
def setup(study):
    name,frame,x,gain=study
    s.frame_set(frame)
    station.default_value=x
    strength.default_value=gain
setup(studies[0])
bpy.ops.render.render()
for study in studies:
    setup(study)
    s.render.filepath=str(out/(study[0]+'.png'))
    start=perf_counter()
    bpy.ops.render.render(write_still=True)
    sec=perf_counter()-start
    print('STUDY',study[0],sec,flush=True)
    assert sec<5
