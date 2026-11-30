"""Add a linkable receive-only modifier to a copy of Radzi's approved V007 demo."""
from pathlib import Path
import sys, time, math, json
import bpy

root=Path(__file__).resolve().parents[3]
source=root/"Demos/SensorFace_v007/SensorFace_exchange_v007.blend"
assert Path(bpy.data.filepath).resolve()==source.resolve()
lib=root/"Shared/Assets/Effects/SensorFace/SensorFace_receive_v002.blend"
out=root/"Demos/SensorFace_v007/Receive_v002"
fixture=out/"SensorFace_send_receive.blend"
if lib.exists() or fixture.exists():
    raise FileExistsError("Use a new revision")
out.mkdir(parents=True, exist_ok=True)
sys.path.insert(0,str(root/"Shared/Assets/Effects/Waveform/Scripts"))
from pulse_asset_api import set_input,arrival_readouts
s=bpy.context.scene
s.frame_set(32)
marks=arrival_readouts(s.objects["Linked exchange"])
head=marks["Return head arrival"]
tail=marks["Return tail arrival"]
assert head < tail < s.frame_end
def surface(frame):
    bpy.context.scene.frame_set(frame)
    obj=bpy.data.objects["Sensor face | review"].evaluated_get(bpy.context.evaluated_depsgraph_get())
    return [v.co.z for v in obj.data.vertices]
baseline={f:surface(f) for f in range(1,76)}
g=bpy.data.node_groups.new("ECCO | echo receive v002","GeometryNodeTree")
for direction in ("INPUT","OUTPUT"):
    g.interface.new_socket(name="Geometry",in_out=direction,socket_type="NodeSocketGeometry")
for name,value,minimum in [("Echo arrival frame",head,-10000),("Response frames",tail-head+4,1),("Receive depth mm",1.55,0)]:
    socket=g.interface.new_socket(name=name,in_out="INPUT",socket_type="NodeSocketFloat")
    socket.default_value=value
    socket.min_value=minimum
inputs=g.nodes.new("NodeGroupInput")
def wire(v,d):
    if isinstance(v,bpy.types.NodeSocket):g.links.new(v,d)
    else:d.default_value=v
def calc(op,a,b=0):
    n=g.nodes.new("ShaderNodeMath");n.operation=op
    wire(a,n.inputs[0]);wire(b,n.inputs[1])
    return n.outputs[0]
clock=g.nodes.new("GeometryNodeInputSceneTime")
age=calc("SUBTRACT",clock.outputs["Frame"],inputs.outputs["Echo arrival frame"])
u=calc("MINIMUM",1,calc("MAXIMUM",0,calc("DIVIDE",age,inputs.outputs["Response frames"])))
# Incoming pressure indents the receiver, followed by a progressively weaker recoil.
cycle=calc("SINE",calc("MULTIPLY",u,3*math.tau/2))
decay=calc("MULTIPLY",calc("EXPONENT",calc("MULTIPLY",-2.6,u)),calc("SUBTRACT",1,calc("POWER",u,2)))
position=g.nodes.new("GeometryNodeInputPosition")
length=g.nodes.new("ShaderNodeVectorMath");length.operation="LENGTH";wire(position.outputs[0],length.inputs[0])
r=calc("MINIMUM",1,calc("DIVIDE",length.outputs["Value"],.02))
shape=calc("POWER",calc("SUBTRACT",1,calc("MULTIPLY",r,r)),28)
offset=calc("MULTIPLY",calc("DIVIDE",inputs.outputs["Receive depth mm"],-1000),calc("MULTIPLY",shape,calc("MULTIPLY",cycle,decay)))
xyz=g.nodes.new("ShaderNodeCombineXYZ");wire(offset,xyz.inputs["Z"])
deform=g.nodes.new("GeometryNodeSetPosition");wire(inputs.outputs["Geometry"],deform.inputs["Geometry"]);wire(xyz.outputs[0],deform.inputs["Offset"])
output=g.nodes.new("NodeGroupOutput");wire(deform.outputs[0],output.inputs["Geometry"])
from collections import defaultdict
columns=defaultdict(int)
depth={}
for node in g.nodes:
    col=1+max((depth.get(l.from_node,-1) for i in node.inputs for l in i.links),default=-1)
    depth[node]=col;node.location=(col*195,-columns[col]*210);columns[col]+=1
bpy.data.libraries.write(str(lib),{g},fake_user=True)
name=g.name
bpy.data.node_groups.remove(g)
with bpy.data.libraries.load(str(lib),link=True) as (src,dst):dst.node_groups=[name]
m=s.objects["Sensor face | review"].modifiers.new("Echo received | pressure response","NODES");m.node_group=dst.node_groups[0]
set_input(m,"Echo arrival frame",head);set_input(m,"Response frames",tail-head+4)
s.frame_set(1)
frames=out/"frames";frames.mkdir(exist_ok=True)
s.render.filepath=str(frames/"f")
bpy.ops.wm.save_as_mainfile(filepath=str(fixture),relative_remap=True)
bpy.ops.file.make_paths_relative()
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(fixture))
bpy.ops.wm.open_mainfile(filepath=str(fixture))
s=bpy.context.scene
assert all(l.filepath.startswith("//") and Path(bpy.path.abspath(l.filepath)).exists() for l in bpy.data.libraries)
for f in range(1,int(head)+1):assert surface(f)==baseline[f]
assert surface(int(head)+2)[0]<-.0003 and surface(int(head)+6)[0]>0
assert surface(75)==baseline[75]
s.render.resolution_percentage=1;bpy.ops.render.render();s.render.resolution_percentage=100
times={}
for f in [int(head)+2,18,48]+[f for f in range(1,76) if f not in (int(head)+2,18,48)]:
    s.frame_set(f);s.render.filepath=str(frames/f"f{f:04d}.png")
    start=time.perf_counter();bpy.ops.render.render(write_still=True);times[f]=time.perf_counter()-start
    assert times[f]<5,(f,times[f])
(out/"verification.json").write_text(json.dumps(dict(waveform=marks,transmit_matches_through=head,peak_frame_seconds=max(times.values())),indent=2))


