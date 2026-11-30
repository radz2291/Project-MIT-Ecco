"""S02 v036: keep the tube cross-section visible as its waveform turns."""
from pathlib import Path
import sys
import bpy
from mathutils import Vector

source=Path(bpy.data.filepath)
assert source.name=="S01-S02_wave-roll-study_v035.blend"
shot=source.parent.parent
target=source.with_name("S01-S02_bend-weight_v036.blend")
assert not target.exists()
sys.path.insert(0,str(shot.parents[1]/"Shared/Assets/Effects/Waveform/Scripts"))
from pulse_asset_api import get_input,set_input

group=bpy.data.node_groups.new("S02 | Follow waveform bends","GeometryNodeTree")
def socket(label,kind,direction="INPUT"):
    return group.interface.new_socket(name=label,in_out=direction,socket_type=kind)
socket("Geometry","NodeSocketGeometry")
socket("Geometry","NodeSocketGeometry","OUTPUT")
socket("Travel direction","NodeSocketVector")
socket("Amplitude direction","NodeSocketVector")
gain=socket("Bend radius scale","NodeSocketFloat")
gain.default_value=1.6
gain.min_value=1
gain.max_value=4
def node(kind,label=""):
    n=group.nodes.new(kind)
    n.label=label
    return n
def plug(v,s):
    if isinstance(v,bpy.types.NodeSocket):group.links.new(v,s)
    else:s.default_value=v
def scalar(op,a,b):
    n=node("ShaderNodeMath")
    n.operation=op
    plug(a,n.inputs[0]);plug(b,n.inputs[1])
    return n.outputs[0]
def vec(op,a,b=None):
    n=node("ShaderNodeVectorMath")
    n.operation=op
    plug(a,n.inputs[0])
    if b is not None:plug(b,n.inputs["Scale"] if op=="SCALE" else n.inputs[1])
    return n.outputs["Value" if op in {"DOT_PRODUCT","LENGTH"} else "Vector"]
def attr(name):
    n=node("GeometryNodeInputNamedAttribute",name)
    n.data_type="FLOAT"
    n.inputs["Name"].default_value=name
    return n.outputs["Attribute"]
def sample(field,index,dtype):
    n=node("GeometryNodeFieldAtIndex")
    n.data_type=dtype
    n.domain="POINT"
    plug(index,n.inputs["Index"]);plug(field,n.inputs["Value"])
    return n.outputs["Value"]
inputs=node("NodeGroupInput").outputs
pos=node("GeometryNodeInputPosition").outputs[0]
index=node("GeometryNodeInputIndex").outputs[0]
ring=attr("wf17_ring")
u=attr("wf17_u")
component=attr("wf17_component")
base=scalar("SUBTRACT",index,ring)
def center(base):
    left=sample(pos,base,"FLOAT_VECTOR")
    right=sample(pos,scalar("ADD",base,2),"FLOAT_VECTOR")
    return vec("SCALE",vec("ADD",left,right),.5)
middle=center(base)
def neighbor(step):
    other=scalar("ADD",base,step*4)
    # A deleted packet boundary may abut another strand in the evaluated mesh.
    du=scalar("MULTIPLY",scalar("SUBTRACT",sample(u,other,"FLOAT"),u),step)
    valid=scalar("MULTIPLY",scalar("GREATER_THAN",du,.0018),scalar("LESS_THAN",du,.0021))
    same=scalar("SUBTRACT",sample(component,other,"FLOAT"),component)
    valid=scalar("MULTIPLY",valid,scalar("LESS_THAN",scalar("ABSOLUTE",same,0),.1))
    return vec("SCALE",vec("SUBTRACT",center(other),middle),valid)
tangent=vec("NORMALIZE",vec("SUBTRACT",neighbor(1),neighbor(-1)))
axis=inputs["Travel direction"]
up=inputs["Amplitude direction"]
along=vec("DOT_PRODUCT",tangent,axis)
rise=vec("DOT_PRODUCT",tangent,up)
tilt=scalar("MULTIPLY",rise,rise)
normal=vec("NORMALIZE",vec("SUBTRACT",vec("SCALE",up,along),vec("SCALE",axis,rise)))
signed_radius=vec("DOT_PRODUCT",vec("SUBTRACT",pos,middle),up)
side_radius=vec("LENGTH",vec("SUBTRACT",sample(pos,base,"FLOAT_VECTOR"),middle))
radius=scalar("ABSOLUTE",signed_radius,0)
wanted=scalar("MULTIPLY",scalar("MAXIMUM",side_radius,radius),inputs["Bend radius scale"])
width=scalar("ADD",radius,scalar("MULTIPLY",tilt,scalar("SUBTRACT",wanted,radius)))
offset=vec("SUBTRACT",vec("SCALE",normal,scalar("MULTIPLY",width,scalar("SIGN",signed_radius,0))),vec("SCALE",up,signed_radius))
# Ring vertices 1 and 3 are opposite sides in the amplitude direction.
selection=scalar("MULTIPLY",scalar("MODULO",ring,2),scalar("LESS_THAN",component,2.5))
selection=scalar("MULTIPLY",selection,scalar("GREATER_THAN",tilt,.000001))
deform=node("GeometryNodeSetPosition","Turn the strand cross-section with the bend")
plug(inputs["Geometry"],deform.inputs["Geometry"])
plug(selection,deform.inputs["Selection"]);plug(offset,deform.inputs["Offset"])
plug(deform.outputs[0],node("NodeGroupOutput").inputs["Geometry"])
# Arrange by dependency depth so the correction remains editable.
columns={}
depth={}
for n in group.nodes:
    col=1+max((depth[l.from_node] for inp in n.inputs for l in inp.links),default=-1)
    n.location=(210*col,-180*columns.get(col,0))
    depth[n]=col;columns[col]=columns.get(col,0)+1

s=bpy.context.scene
for i in range(1,7):
    obj=s.objects[f"WF sequence event {i}"]
    pulse=obj.modifiers[0]
    fx=obj.modifiers.new("Bend weight | follow strand direction","NODES")
    fx.node_group=group
    for label,key in [("Travel direction","Route axis"),("Amplitude direction","Up axis")]:
        set_input(fx,label,tuple(get_input(pulse,key)))
s.render.filepath="//../Cache/v036-bend/S02_"
bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
bpy.ops.wm.open_mainfile(filepath=str(target))
assert all(Path(bpy.path.abspath(l.filepath)).is_file() for l in bpy.data.libraries)
