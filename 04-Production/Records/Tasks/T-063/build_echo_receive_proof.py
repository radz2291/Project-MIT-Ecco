"""Add a linkable receive-only modifier to a copy of Radzi's approved V007 demo."""
from pathlib import Path
import sys, time, math, json
import bpy

root=Path(__file__).resolve().parents[3]
source=root/"Demos/SensorFace_v007/SensorFace_exchange_v007.blend"
assert Path(bpy.data.filepath).resolve()==source.resolve()
drum = "--drum" in sys.argv
wide = drum or "--wide" in sys.argv
revision = "v004" if drum else ("v003" if wide else "v002")
lib=root/f"Shared/Assets/Effects/SensorFace/SensorFace_receive_{revision}.blend"
out=root/f"Demos/SensorFace_v007/Receive_{revision}"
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
g=bpy.data.node_groups.new(f"ECCO | echo receive {revision}","GeometryNodeTree")
for direction in ("INPUT","OUTPUT"):
    g.interface.new_socket(name="Geometry",in_out=direction,socket_type="NodeSocketGeometry")
for name,value,minimum in [("Echo arrival frame",head,-10000),("Response frames",tail-head+4,1),("Receive depth mm",1.55,0)]:
    socket=g.interface.new_socket(name=name,in_out="INPUT",socket_type="NodeSocketFloat")
    socket.default_value=value
    socket.min_value=minimum
if wide:
    footprint=g.interface.new_socket(name="Peak footprint fraction",in_out="INPUT",socket_type="NodeSocketFloat")
    footprint.min_value,footprint.max_value,footprint.default_value=.05,.85,1/3
    footprint.description="Diameter at half depth, relative to sensor diameter"
if drum:
    bounce=g.interface.new_socket(name="Rebound strength",in_out="INPUT",socket_type="NodeSocketFloat")
    bounce.min_value,bounce.max_value,bounce.default_value=0,1,.70
    bounce.description="First outward rebound relative to the incoming indentation"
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
if wide:
    def unit(x):
        return calc("MINIMUM",1,calc("MAXIMUM",0,x))
    # Incoming pressure builds across the packet, with one smaller lobe after passage.
    ingress=unit(calc("DIVIDE",u,.6))
    recoil=unit(calc("DIVIDE",calc("SUBTRACT",u,.6),.4))
    def lobe(t):
        return calc("POWER",calc("SINE",calc("MULTIPLY",math.pi,t)),2)
    cycle=calc("SUBTRACT",lobe(ingress),calc("MULTIPLY",.28,lobe(recoil)))
    if drum:
        def ease(start,end):
            t=unit(calc("DIVIDE",calc("SUBTRACT",u,start),end-start))
            return calc("MULTIPLY",.5,calc("SUBTRACT",1,calc("COSINE",calc("MULTIPLY",math.pi,t))))
        spring=inputs.outputs["Rebound strength"]
        residual=calc("MULTIPLY",.30,spring)
        cycle=ease(0,.28)
        cycle=calc("SUBTRACT",cycle,calc("MULTIPLY",calc("ADD",1,spring),ease(.28,.56)))
        cycle=calc("ADD",cycle,calc("MULTIPLY",calc("ADD",spring,residual),ease(.56,.79)))
        cycle=calc("SUBTRACT",cycle,calc("MULTIPLY",residual,ease(.79,1)))
        cycle=calc("MULTIPLY",cycle,calc("LESS_THAN",u,1))
    decay=1
    growth=unit(calc("MULTIPLY",ingress,2))
    smooth=calc("MULTIPLY",calc("POWER",growth,2),calc("SUBTRACT",3,calc("MULTIPLY",2,growth)))
    width=calc("MULTIPLY",inputs.outputs["Peak footprint fraction"],calc("ADD",.55,calc("MULTIPLY",.45,smooth)))
    exponent=calc("DIVIDE",math.log(.5),calc("LOGARITHM",calc("SUBTRACT",1,calc("POWER",width,2)),math.e))
    shape=calc("POWER",calc("SUBTRACT",1,calc("POWER",r,2)),exponent)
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
if wide:
    set_input(m,"Response frames",(tail-head)/.6)
    set_input(m,"Receive depth mm",2.)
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
if wide:
    centers=[surface(int(head)+i)[0] for i in range(16)]
    assert centers.index(min(centers)) in (4,5)
    if drum:
        assert centers[8]>.0012 and centers[12]<-.0003
    else:
        assert centers[12]>.0005
    def half_radius(f):
        z=surface(f)
        return max(i/48 for i in range(1,49) if z[1+(i-1)*96]<z[0]/2)
    assert half_radius(60)<half_radius(63) and .30<=half_radius(64)<=.35
else:
    assert surface(int(head)+2)[0]<-.0003 and surface(int(head)+6)[0]>0
assert surface(75)==baseline[75]
s.render.resolution_percentage=1;bpy.ops.render.render();s.render.resolution_percentage=100
times={}
for f in [int(head)+2,18,48]+[f for f in range(1,76) if f not in (int(head)+2,18,48)]:
    s.frame_set(f);s.render.filepath=str(frames/f"f{f:04d}.png")
    start=time.perf_counter();bpy.ops.render.render(write_still=True);times[f]=time.perf_counter()-start
    assert times[f]<5,(f,times[f])
(out/"verification.json").write_text(json.dumps(dict(waveform=marks,transmit_matches_through=head,peak_frame_seconds=max(times.values())),indent=2))




