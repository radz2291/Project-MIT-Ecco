"""Shot-local material study for the existing P06 channel and cement."""
from pathlib import Path
from math import pi
from time import perf_counter
import bpy
import json
import sys

source = Path(bpy.data.filepath)
shot = source.parent.parent
scene = bpy.context.scene
smooth = '--smooth' in sys.argv
version = 'v055' if smooth else 'v054'
target = shot / f'Scenes/S04_P06_channel_materials_{version}.blend'
out = shot / f'Cache/P06-materials-{version}'
out.mkdir(parents=True, exist_ok=True)

def build_surface():
    group = bpy.data.node_groups.new('P06 cement and mud contact', 'ShaderNodeTree')
    group.interface.new_socket(name='Surface', in_out='OUTPUT', socket_type='NodeSocketShader')
    def node(kind, label):
        n = group.nodes.new(kind)
        n.label = label
        return n
    def connect(value, socket):
        if isinstance(value, bpy.types.NodeSocket):
            group.links.new(value, socket)
        else:
            socket.default_value = value
    def math_node(op, a, b=0, label=''):
        n = node('ShaderNodeMath', label)
        n.operation = op
        connect(a, n.inputs[0])
        connect(b, n.inputs[1])
        return n.outputs[0]
    def clamp(x):
        return math_node('MINIMUM',1,math_node('MAXIMUM',0,x))
    def noise(scale,detail,label):
        n=node('ShaderNodeTexNoise',label)
        connect(pos,n.inputs['Vector'])
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        return n.outputs['Fac']
    def colors(fac, low, high, label):
        n=node('ShaderNodeMixRGB',label)
        connect(fac,n.inputs[0])
        connect((*low,1),n.inputs[1])
        connect((*high,1),n.inputs[2])
        return n.outputs[0]
    add=lambda a,b:math_node('ADD',a,b)
    sub=lambda a,b:math_node('SUBTRACT',a,b)
    mul=lambda a,b:math_node('MULTIPLY',a,b)
    sine=lambda a:math_node('SINE',a)
    pos=node('ShaderNodeNewGeometry','Stable world position').outputs['Position']
    xyz=node('ShaderNodeSeparateXYZ','Casing axis and cross section')
    connect(pos,xyz.inputs[0])
    x,y,z=xyz.outputs
    # Reconstruct the v053 contact on the cut face and around the casing.
    # Only its appearance varies. Both materials evaluate one continuous field.
    t=clamp(mul(add(x,2.29),1/1.07))
    envelope=math_node('POWER',math_node('MAXIMUM',0,sine(mul(t,pi))),.78)
    profile=add(.62,add(mul(.09,sine(add(mul(t,3*pi),.4))),mul(.045,sine(mul(t,7*pi)))))
    angle=math_node('ARCTAN2',z,y)
    arc=clamp(mul(sub(angle,.30),1/.38))
    spread=add(.018,mul(.982,math_node('POWER',sine(mul(arc,pi/2)),.85)))
    radius=math_node('SQRT',add(mul(y,y),mul(z,z)))
    thickness=mul(.0523875,add(.012,mul(envelope,profile)))
    coarse=noise(26,2,'Soft variations along the channel bank')
    grain=noise(440,1.5,'Fine cement grains')
    middle=noise(112,2,'Small irregularities at the contact')
    variation=add(mul(sub(coarse,.5),.026),mul(sub(middle,.5),.007))
    if smooth:
        bank=noise(13,.65,'Broad shallow bends at the contact')
        variation=add(mul(sub(bank,.5),.011),mul(sub(middle,.5),.0008))
    contact=add(.1698825,mul(spread,add(thickness,mul(envelope,variation))))
    mask=clamp(add(.5,mul(sub(contact,radius),650)))
    for gate in [math_node('GREATER_THAN',x,-2.29),math_node('LESS_THAN',x,-1.22),
                 math_node('GREATER_THAN',angle,.30)]:
        mask=mul(mask,gate)
    cement=node('ShaderNodeBsdfPrincipled','Dry matte cement')
    cement.inputs['Roughness'].default_value=.91
    cement.inputs['Specular IOR Level'].default_value=.23
    tone=clamp(add(.5,add(mul(sub(grain,.5),1.28),mul(sub(middle,.5),.48))))
    connect(colors(tone,(.244,.196,.100),(.465,.374,.213),'Fine warm aggregate'),cement.inputs['Base Color'])
    bump=node('ShaderNodeBump','Microscopic cement relief')
    bump.inputs['Strength'].default_value=.19
    bump.inputs['Distance'].default_value=.00029
    connect(grain,bump.inputs['Height'])
    connect(bump.outputs[0],cement.inputs['Normal'])
    mud=node('ShaderNodeBsdfPrincipled','Still fluid with a soft wet reflection')
    mud.inputs['Roughness'].default_value=.30
    mud.inputs['IOR'].default_value=1.34
    connect(colors(coarse,(.036,.110,.140),(.065,.185,.215),'Muted fluid depth'),mud.inputs['Base Color'])
    mix=node('ShaderNodeMixShader','Irregular cement to mud contact')
    connect(mask,mix.inputs[0])
    connect(cement.outputs[0],mix.inputs[1])
    connect(mud.outputs[0],mix.inputs[2])
    output=node('NodeGroupOutput','Surface')
    connect(mix.outputs[0],output.inputs[0])
    # Arrange the network by dependency depth for inspection in Blender.
    depth={}
    rows={}
    def level(n):
        if n.name not in depth:
            depth[n.name]=1+max((level(link.from_node) for inp in n.inputs for link in inp.links),default=-1)
        return depth[n.name]
    for n in group.nodes:
        col=level(n)
        row=rows.get(col,0)
        n.location=(col*230,-row*360)
        rows[col]=row+1
    return group

if source != target:
    assert source.name=='S04_P06_channel_preview_v053.blend' and not target.exists()
    group=build_surface()
    fluid=scene.objects['Stationary organic fluid-filled channel volume']
    cement=scene.objects['P06 cement surrounding the channel'].material_slots[0].material
    copies={}
    for obj in scene.objects:
        for slot in obj.material_slots:
            original=slot.material
            if original!=cement and obj!=fluid:
                continue
            if original not in copies:
                mat=original.copy()
                mat.name='P06 matte cement v054' if original==cement else 'P06 stationary mud v054'
                tree=mat.node_tree
                surface=tree.nodes.new('ShaderNodeGroup')
                surface.node_tree=group
                gate=tree.nodes['Mix Shader']
                surface.location=(gate.location.x-200,gate.location.y-240)
                tree.links.new(surface.outputs[0],gate.inputs[2])
                copies[original]=mat
            slot.link='OBJECT'
            slot.material=copies[original]
    assert len(copies)==2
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
render(290,out/'warm.png')
times={}
for f in (range(241,325) if batch else (258,290,313)):
    elapsed=render(f,out/f'f{f:04}.png')
    if elapsed>=5:
        elapsed=render(f,out/f'f{f:04}.png')
    assert elapsed<5,(f,elapsed)
    times[f]=elapsed
(out/('batch.json' if batch else 'bench.json')).write_text(json.dumps(times))

