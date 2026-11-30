"""Build the isolated shared diaphragm candidate and its review fixture."""
import math
import sys
import time
from pathlib import Path
import bpy
from mathutils import Vector

diaphragm = "--diaphragm" in sys.argv
version = "v006" if diaphragm else "v005"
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
segments, rings = 144, 110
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
controls = [
    ("Flex start frame", 1, -100000, 100000, "Frame when the sensor begins to move"),
    ("Duration frames", 36, 1, 1000, "Frames from first motion until the surface settles"),
    ("Travel radius mm", 20, 0, 20, "Distance from the center to the end of the moving region"),
    ("Ripple width mm", 3.2, 0.8, 20, "Width of each crest and trough pair, limited by spacing"),
    ("Ring spacing mm", 4.4, 1.5, 20, "Distance between consecutive crests"),
    ("Visual frequency Hz", 6, 0.3, 12, "Illustrative cycles per second at playback speed"),
    ("Rebound strength", .58, 0, 1, "Fraction of the preceding crest carried into each rebound"),
    ("Lift mm", .72, 0, 5, "Maximum illustrative surface displacement"),
]
if diaphragm:
    controls.append(("Broad flex mix", .72, 0, 1, "Blend the outward ripple with the broad damped face motion"))
for label, default, low, high, hint in controls:
    sock = group.interface.new_socket(name=label, in_out="INPUT", socket_type="NodeSocketFloat")
    sock.default_value, sock.min_value, sock.max_value = default, low, high
    sock.description = hint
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
r = op("MULTIPLY", length.outputs["Value"], 1000)
reach = inp.outputs["Travel radius mm"]
width = inp.outputs["Ripple width mm"]
clock = group.nodes.new("GeometryNodeInputSceneTime")
phase = op("DIVIDE", op("SUBTRACT", clock.outputs["Frame"], inp.outputs["Flex start frame"]), inp.outputs["Duration frames"])
# The carrier phase sets cadence and spacing. Local age gates the first arrival.
spacing = inp.outputs["Ring spacing mm"]
frequency = inp.outputs["Visual frequency Hz"]
elapsed_frames = op("SUBTRACT",clock.outputs["Frame"],inp.outputs["Flex start frame"])
seconds_per_frame = op("DIVIDE",clock.outputs["Seconds"],clock.outputs["Frame"])
cycles = op("SUBTRACT",op("MULTIPLY",frequency,op("MULTIPLY",elapsed_frames,seconds_per_frame)),op("DIVIDE",r,spacing))
def unit(value):
    return op("MINIMUM",1,op("MAXIMUM",0,value))

# One finite disturbance passes each point. The slower second rebound is also broader.
duty = op("MINIMUM",1,op("DIVIDE",width,spacing))
def crest(delay, breadth):
    t = unit(op("DIVIDE",op("SUBTRACT",cycles,delay),op("MULTIPLY",duty,breadth)))
    return op("MULTIPLY",op("SINE",op("MULTIPLY",math.tau,t)),op("POWER",op("SINE",op("MULTIPLY",math.pi,t)),2))

bounce = inp.outputs["Rebound strength"]
first = crest(0,1)
second = op("MULTIPLY",bounce,crest(1.04,1.10))
third = op("MULTIPLY",op("MULTIPLY",bounce,bounce),crest(2.29,1.22))
profile = op("ADD",first,op("ADD",second,third))
edge = unit(op("SUBTRACT",reach,r))
attenuation = op("DIVIDE",1,op("ADD",1,op("MULTIPLY",.035,r)))
# Only a shortened shot window needs the duration limiter. The default packet expires locally.
limit = unit(op("MULTIPLY",op("SUBTRACT",1,phase),7))
amplitude = op("MULTIPLY",limit,op("MULTIPLY",edge,attenuation))
height = op("MULTIPLY",op("DIVIDE",inp.outputs["Lift mm"],649.519),op("MULTIPLY",amplitude,profile))
if diaphragm:
    # Fundamental-like circular deflection, with zero displacement and slope at the rim.
    radial_fraction = unit(op("DIVIDE",r,op("MAXIMUM",.01,reach)))
    dome = op("POWER",op("SUBTRACT",1,op("MULTIPLY",radial_fraction,radial_fraction)),2)
    age = op("MAXIMUM",0,op("MULTIPLY",frequency,op("MULTIPLY",elapsed_frames,seconds_per_frame)))
    oscillation = op("SINE",op("MULTIPLY",math.tau,age))
    decay = op("POWER",op("MAXIMUM",.001,bounce),age)
    motion = op("MULTIPLY",oscillation,op("MULTIPLY",decay,limit))
    broad = op("MULTIPLY",op("DIVIDE",inp.outputs["Lift mm"],1000),op("MULTIPLY",dome,motion))
    mix = inp.outputs["Broad flex mix"]
    height = op("ADD",op("MULTIPLY",mix,broad),op("MULTIPLY",op("SUBTRACT",1,mix),height))
xyz=group.nodes.new("ShaderNodeCombineXYZ"); wire(height,xyz.inputs["Z"])
deform=group.nodes.new("GeometryNodeSetPosition")
wire(inp.outputs["Geometry"],deform.inputs["Geometry"]); wire(xyz.outputs[0],deform.inputs["Offset"])
wire(deform.outputs[0],out.inputs["Geometry"])
from collections import defaultdict
columns = defaultdict(int)
depths = {}
def depth(node):
    if node not in depths:
        depths[node] = 1 + max((depth(link.from_node) for socket in node.inputs for link in socket.links), default=-1)
    return depths[node]
for node in group.nodes:
    column = depth(node)
    node.location = (column * 205, -columns[column] * 225)
    columns[column] += 1
mod=face.modifiers.new("Sensor flex","NODES");mod.node_group=group
bpy.ops.wm.save_as_mainfile(filepath=str(master))
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
bpy.context.preferences.filepaths.save_version=0
def linked(path,names):
    with bpy.data.libraries.load(str(path),link=True) as (src,dst): dst.objects=names
    return dst.objects
template,=linked(master,["ECCO sensor diaphragm"])
cap=duplicate_instance(template,s.collection,"Sensor face | review",{"Flex start frame":10.,"Duration frames":36.})
if diaphragm:
    for key,value in {"Duration frames":41., "Visual frequency Hz":2.4, "Ripple width mm":6.,
                      "Ring spacing mm":8.5, "Rebound strength":.24, "Lift mm":2.3}.items():
        set_input(cap.modifiers[0],key,value)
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
m=event.modifiers[0];apply_approved_preset(m,7 if diaphragm else 19)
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
    patch.scale=(scale,scale,scale);patch.keyframe_insert("scale",frame=frame-(12 if diaphragm else 0))
bpy.ops.object.camera_add(location=(.079,-.15,.048))
cam=bpy.context.object;cam.rotation_euler=(Vector((.016,0,0))-cam.location).to_track_quat("-Z","Y").to_euler();cam.data.type="ORTHO";cam.data.ortho_scale=.097;cam.data.clip_start=.0001;s.camera=cam
s.render.engine="BLENDER_WORKBENCH";s.display.render_aa="FXAA"
shade=s.display.shading;shade.color_type="MATERIAL";shade.light="STUDIO";shade.show_specular_highlight=True;shade.show_shadows=False
shade.background_type="WORLD";s.world=bpy.data.worlds.new("Dark studio");s.world.color=(.024,.031,.041)
s.render.resolution_x=640;s.render.resolution_y=360;s.render.resolution_percentage=100;s.render.fps=24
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









