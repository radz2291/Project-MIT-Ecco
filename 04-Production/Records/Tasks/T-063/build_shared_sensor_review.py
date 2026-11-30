"""Build the isolated shared diaphragm candidate and its review fixture."""
import math
import sys
import time
from pathlib import Path
import bpy
from mathutils import Vector

soft_tail = "--soft-tail" in sys.argv
extra_ripple = soft_tail or "--extra-ripple" in sys.argv
version = "v008" if soft_tail else ("v007" if extra_ripple else "v001")
root = Path(__file__).resolve().parents[3]
master_dir = root / "Shared/Assets/Effects/SensorFace"
demo = root / f"Demos/SensorFace_{version}"
master_dir.mkdir(parents=True, exist_ok=True)
demo.mkdir(parents=True, exist_ok=True)
master = master_dir / f"SensorFace_shared_{version}.blend"
fixture = demo / f"SensorFace_exchange_{version}.blend"
if master.exists() or fixture.exists():
    raise FileExistsError("Use a new version or rebuild in a clean checkout.")
wave = root / "Shared/Assets/Effects/Waveform"
sys.path.insert(0, str(wave / "Scripts"))
from pulse_asset_api import duplicate_instance, set_input
from approved_exchange_api import apply_approved_preset
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
s = bpy.context.scene

def material(name, color):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    return m

# Native 40 mm face, with enough radial topology for the advancing crest.
segments, rings = 96, 48
verts = [(0,0,0)]
faces = []
for i in range(1,rings+1):
    r = .02*i/rings
    for j in range(segments):
        angle = math.tau*j/segments
        verts.append((r*math.cos(angle), r*math.sin(angle), 0))
    for j in range(segments):
        a = 1+(i-1)*segments+j
        b = 1+(i-1)*segments+(j+1)%segments
        faces.append((0,a,b) if i==1 else (a-segments,a,b,b-segments))
mesh = bpy.data.meshes.new("40 mm diaphragm")
mesh.from_pydata(verts, [], faces)
mesh.update()
for poly in mesh.polygons: poly.use_smooth=True
face = bpy.data.objects.new("ECCO sensor diaphragm",mesh)
s.collection.objects.link(face)
mesh.materials.append(material("Diaphragm | satin",(.47,.54,.58)))
group = bpy.data.node_groups.new(f"ECCO | radial diaphragm displacement {version}","GeometryNodeTree")
for direction in ("INPUT","OUTPUT"):
    group.interface.new_socket(name="Geometry",in_out=direction,socket_type="NodeSocketGeometry")
for label, default in [("Flex start frame",1.),("Duration frames",18.),("Peak scale m",.0035)]:
    sock=group.interface.new_socket(name=label,in_out="INPUT",socket_type="NodeSocketFloat")
    sock.default_value=default
if extra_ripple:
    count=group.interface.new_socket(name="Ripple cycles",in_out="INPUT",socket_type="NodeSocketFloat")
    count.min_value=0.5
    count.max_value=4
    count.default_value=1.4
    count.description="Oscillations within the original V001 settling envelope"
if soft_tail:
    tail = group.interface.new_socket(name="Tail cycles",in_out="INPUT",socket_type="NodeSocketFloat")
    tail.min_value, tail.max_value, tail.default_value = 0, 4, 2
    tail.description = "Additional decaying cycles after the main ripple"
inp=group.nodes.new("NodeGroupInput")
out=group.nodes.new("NodeGroupOutput")
def wire(value, socket):
    if isinstance(value,bpy.types.NodeSocket): group.links.new(value,socket)
    else: socket.default_value=value
def op(kind,a,b=0):
    node=group.nodes.new("ShaderNodeMath")
    node.operation=kind
    wire(a,node.inputs[0]); wire(b,node.inputs[1])
    return node.outputs[0]
pos=group.nodes.new("GeometryNodeInputPosition")
length=group.nodes.new("ShaderNodeVectorMath")
length.operation="LENGTH"
wire(pos.outputs[0],length.inputs[0])
radius=op("MINIMUM",1,op("DIVIDE",length.outputs["Value"],.02))
clock=group.nodes.new("GeometryNodeInputSceneTime")
phase=op("DIVIDE",op("SUBTRACT",clock.outputs["Frame"],inp.outputs["Flex start frame"]),op("MAXIMUM",1,inp.outputs["Duration frames"]))
# Compact, damped wave train propagates outward and vanishes at the perimeter.
age=op("SUBTRACT",phase,op("MULTIPLY",radius,.43))
u=op("MINIMUM",1,op("MAXIMUM",0,op("DIVIDE",age,.57)))
envelope=op("MULTIPLY",op("SINE",op("MULTIPLY",u,math.pi)),op("SUBTRACT",1,op("POWER",radius,4)))
angular_span=op("MULTIPLY",math.tau,inp.outputs["Ripple cycles"]) if extra_ripple else math.tau*1.4
if soft_tail:
    # Blend into an exponential release during the final part of the main packet.
    cycles = inp.outputs["Ripple cycles"]
    tails = inp.outputs["Tail cycles"]
    progress = op("MAXIMUM",0,op("DIVIDE",age,.57))
    late = op("MAXIMUM",0,op("SUBTRACT",progress,.80))
    blend = op("MINIMUM",1,op("MULTIPLY",late,8))
    blend = op("MULTIPLY",op("POWER",blend,2),op("SUBTRACT",3,op("MULTIPLY",2,blend)))
    release = op("MULTIPLY",math.sin(.80*math.pi),op("EXPONENT",op("MULTIPLY",-2.9,late)))
    main = op("SINE",op("MULTIPLY",math.pi,u))
    env = op("ADD",main,op("MULTIPLY",blend,op("SUBTRACT",release,main)))
    left = op("ADD",tails,op("MULTIPLY",cycles,op("SUBTRACT",1,progress)))
    taper = op("MINIMUM",1,op("MAXIMUM",0,op("MULTIPLY",left,2)))
    taper = op("MULTIPLY",op("POWER",taper,2),op("SUBTRACT",3,op("MULTIPLY",2,taper)))
    envelope = op("MULTIPLY",op("MULTIPLY",env,taper),op("SUBTRACT",1,op("POWER",radius,4)))
    u = progress
height=op("MULTIPLY",inp.outputs["Peak scale m"],op("MULTIPLY",envelope,op("SINE",op("MULTIPLY",u,angular_span))))
xyz=group.nodes.new("ShaderNodeCombineXYZ"); wire(height,xyz.inputs["Z"])
deform=group.nodes.new("GeometryNodeSetPosition")
wire(inp.outputs["Geometry"],deform.inputs["Geometry"]); wire(xyz.outputs[0],deform.inputs["Offset"])
wire(deform.outputs[0],out.inputs["Geometry"])
for index,node in enumerate(group.nodes):
    node.location=(index*180,0 if index%2==0 else -160)
mod=face.modifiers.new("Sensor flex","NODES");mod.node_group=group
bpy.ops.wm.save_as_mainfile(filepath=str(master))
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
bpy.context.preferences.filepaths.save_version=0
def linked(path,names):
    with bpy.data.libraries.load(str(path),link=True) as (src,dst): dst.objects=names
    return dst.objects
template,=linked(master,["ECCO sensor diaphragm"])
cap=duplicate_instance(template,s.collection,"Sensor face | review",{"Flex start frame":10.,"Duration frames":22.})
if extra_ripple:
    set_input(cap.modifiers[0],"Ripple cycles",2.4)
    set_input(cap.modifiers[0],"Peak scale m",.00175)
cap.rotation_euler.y=math.pi/2
def cylinder(name,x,r,depth,mat):
    bpy.ops.mesh.primitive_cylinder_add(vertices=96,radius=r,depth=depth,location=(x,0,0),rotation=(0,math.pi/2,0))
    obj=bpy.context.object;obj.name=name;obj.data.materials.append(mat)
    bevel=obj.modifiers.new("Rounded edges","BEVEL");bevel.width=.0006;bevel.segments=3
    return obj
cylinder("Section of sensor housing",-.008,.022,.010,material("Steel",(.15,.20,.24)))
bpy.ops.mesh.primitive_torus_add(location=(0,0,0),rotation=(0,math.pi/2,0),major_radius=.0202,minor_radius=.00095,major_segments=96)
bpy.context.object.data.materials.append(material("Fixed steel rim",(.35,.43,.47)))
ctrl,field=linked(wave/"Waveform_shared_v021.blend",["WF_MASTER_CONTROLS","WF_PULSE_FIELD"])
s.collection.objects.link(ctrl)
event=duplicate_instance(field,s.collection,"Linked exchange")
m=event.modifiers[0];apply_approved_preset(m,19)
gap=.041
for k,v in {"Gap length m":gap,"Origin":(0,0,0),"Route axis":(1,0,0),"Up axis":(0,0,1),"Transverse axis":(0,1,0)}.items(): set_input(m,k,v)
wall=material("Formation",(.16,.125,.095))
bpy.ops.mesh.primitive_cube_add(size=1,location=(gap+.003,0,0))
target=bpy.context.object;target.name="Formation section | illustrative";target.dimensions=(.006,.040,.041);target.data.materials.append(wall)
patch=cylinder("Local sector | receipt",gap-.00015,.008,.00025,material("Sector",(.10,.54,.57)))
# Angle the illustrative section about the hit point so both surfaces are visible.
from mathutils import Matrix
pivot=Vector((gap,0,0))
turn=Matrix.Rotation(math.radians(58),4,"Z")
bpy.context.view_layer.update()
for obj in (target,patch):
    obj.matrix_world=Matrix.Translation(pivot) @ turn @ Matrix.Translation(-pivot) @ obj.matrix_world
for frame,scale in [(36,.001),(37,.24),(42,1),(75,1)]:
    patch.scale=(scale,scale,scale);patch.keyframe_insert("scale",frame=frame)
bpy.ops.object.camera_add(location=(.079,-.15,.048))
cam=bpy.context.object;cam.rotation_euler=(Vector((.016,0,0))-cam.location).to_track_quat("-Z","Y").to_euler();cam.data.type="ORTHO";cam.data.ortho_scale=.097;cam.data.clip_start=.0001;s.camera=cam
s.render.engine="BLENDER_WORKBENCH";s.display.render_aa="FXAA"
shade=s.display.shading;shade.color_type="MATERIAL";shade.light="STUDIO";shade.show_specular_highlight=True;shade.show_shadows=False
shade.background_type="WORLD";s.world=bpy.data.worlds.new("Dark studio");s.world.color=(.024,.031,.041)
s.render.resolution_x=800;s.render.resolution_y=450;s.render.resolution_percentage=100;s.render.fps=24
s.frame_start=1;s.frame_end=75;s.frame_set(1)
s.render.image_settings.file_format="PNG"
s.render.filepath="//frames/f"
bpy.ops.wm.save_as_mainfile(filepath=str(fixture),relative_remap=True)
bpy.ops.file.make_paths_relative()
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(fixture))
bpy.ops.wm.open_mainfile(filepath=str(fixture))
s=bpy.context.scene
assert all(Path(bpy.path.abspath(lib.filepath)).exists() and lib.filepath.startswith("//") for lib in bpy.data.libraries)
frames=demo/"frames";frames.mkdir(exist_ok=True)
import json
timings={}
s.render.resolution_percentage=1
bpy.ops.render.render()
s.render.resolution_percentage=100
for frame in [18,30,48]+[i for i in range(1,76) if i not in (18,30,48)]:
    s.frame_set(frame);s.render.filepath=str(frames/f"f{frame:04d}.png")
    tic=time.perf_counter();bpy.ops.render.render(write_still=True);elapsed=time.perf_counter()-tic
    timings[frame]=round(elapsed,4)
    assert elapsed<5,(frame,elapsed)
(demo/"render-times.json").write_text(json.dumps(timings,indent=2))




