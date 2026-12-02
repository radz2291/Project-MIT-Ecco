"""An additive, surface-registered sensing grid with independently timed hits."""
from pathlib import Path
import json
import os
import sys
from time import perf_counter
import math
import bpy
import numpy as np
from mathutils import Vector

scene = bpy.context.scene
source = Path(bpy.data.filepath)
shot = source.parent.parent
native = shot / "Scenes/S04_casing_sensing_patch_v072.blend"
cache = shot / "Cache/P01-P04_glitch_v072"
cache.mkdir(exist_ok=True)
assert source.name == "S04_prismatic_glitch_v071.blend" and not native.exists()
sys.path.insert(0,str(shot.parents[1]/'Shared/Assets/Effects/Waveform/Scripts'))
from pulse_asset_api import get_input

# A continuous mask in surface coordinates keeps the underlying metal visible
# in the gaps. The two Gaussian falloffs extinguish every line near the ends.
w,h = 1024,512
u,v = np.meshgrid((np.arange(w)+.5)/w-.5,(np.arange(h)+.5)/h-.5)
gx,gy = (u+.49)*17,(v+.49)*8
def line(x,width):
    return np.exp(-(np.abs(x-np.round(x))/width)**2)
grid = np.maximum(.58*line(gx,.059), .72*line(gy,.065))
rng = np.random.default_rng(7202)
cells = rng.choice([.012,.053,.16,.38,.65], (10,19), p=[.54,.22,.12,.09,.03])
cells[5,9], cells[6,10], cells[4,8], cells[5,7] = .84,.71,.62,.58
fill = cells[np.clip(np.floor(gy).astype(int)+1,0,9),np.clip(np.floor(gx).astype(int)+1,0,18)]
core = np.exp(-((u/.28)**2+(v/.32)**2)*1.8)
edge = np.maximum(0,1-(2*u)**2)**2 * np.maximum(0,1-(2*v)**2)**2
ink = edge*(grid + core*(.11+.85*fill))
white = edge*core*(grid*.18+fill*.50)**2
rgba = np.ones((h,w,4),dtype=np.float32)
rgba[:,:,:3] = np.clip(ink[:,:,None]*np.array([.016,.85,.92]) + white[:,:,None]*[1.4,.45,.42],0,1)
atlas = bpy.data.images.new("Casing | feathered sensing grid",width=w,height=h,alpha=False)
atlas.colorspace_settings.name = "Non-Color"
atlas.pixels.foreach_set(rgba.ravel())
atlas.pack()
# A selective translucent teal tint keeps a few illuminated cells legible on silver.
cellmask = bpy.data.images.new("Sensing | cell accents",width=w,height=h,alpha=False)
cellmask.colorspace_settings.name = "Non-Color"
rgba[:,:,:3] = (edge*core*np.clip((fill-.10)*1.55,0,1))[:,:,None]
cellmask.pixels.foreach_set(rgba.ravel())
cellmask.pack()

# Project on the actual casing shader, following the exposed lip into the section.
wall=scene.objects["STEEL - capped true source section"]
hits=[]
for f,name,keys in [
    (82,"Supported | shared v021 waveform",[(81,0),(82,1),(84,.76),(87,.32),(91,.12),(97,0)]),
    (201,"Reduced support | shared v021 waveform",[(193,0),(198,.46),(204,1),(211,.83),(218,.61),(225,.65),(235,.25),(246,0)])]:
    scene.frame_set(f)
    wave=scene.objects[name]
    route=wave.modifiers[0]
    axis=Vector(get_input(route,"Route axis")).normalized()
    contact=wave.matrix_world @ (axis*get_input(route,"Gap length m"))
    hits.append((contact,keys))
for obj in list(scene.objects):
    if obj.name.startswith(("STEEL-BOUND acquisition segment (","STEEL-ATTACHED resonance band ","STEEL THICKNESS response ")):
        bpy.data.objects.remove(obj,do_unlink=True)

def attach(material):
    tree=material.node_tree
    nodes=tree.nodes
    def link(value,socket):
        if isinstance(value,bpy.types.NodeSocket):
            tree.links.new(value,socket)
        else:
            socket.default_value=value
    def op(kind,a,b):
        n=nodes.new("ShaderNodeMath")
        n.operation=kind
        link(a,n.inputs[0]); link(b,n.inputs[1])
        return n.outputs[0]
    pos=nodes.new("ShaderNodeNewGeometry").outputs["Position"]
    def dot(direction):
        n=nodes.new("ShaderNodeVectorMath"); n.operation="DOT_PRODUCT"
        link(pos,n.inputs[0]); n.inputs[1].default_value=direction
        return n.outputs["Value"]
    out=next(n for n in nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output)
    surface=out.inputs["Surface"].links[0].from_socket
    for contact,keys in hits:
        angle=math.atan2(contact.z,contact.y)
        c,s=math.cos(angle),math.sin(angle)
        x=op("SUBTRACT",dot((1,0,0)),contact.x)
        radial=op("SUBTRACT",dot((0,c,s)),math.hypot(contact.y,contact.z))
        tangent=dot((0,-s,c))
        across=op("ADD",radial,tangent)
        coords=nodes.new("ShaderNodeCombineXYZ")
        link(op("ADD",.5,op("MULTIPLY",x,1/.105)),coords.inputs[0])
        link(op("ADD",.5,op("MULTIPLY",across,1/.038)),coords.inputs[1])
        tex=nodes.new("ShaderNodeTexImage"); tex.image=atlas; tex.extension='CLIP'
        link(coords.outputs[0],tex.inputs["Vector"])
        power=nodes.new("ShaderNodeValue"); power.label="Contact response"
        for frame,value in [(1,0),*keys]:
            power.outputs[0].default_value=3.4*value
            power.outputs[0].keyframe_insert("default_value",frame=frame)
        accent=nodes.new("ShaderNodeTexImage"); accent.image=cellmask; accent.extension="CLIP"
        link(coords.outputs[0],accent.inputs["Vector"])
        tint=nodes.new("ShaderNodeEmission"); tint.inputs[0].default_value=(.025,.81,.89,1)
        blend=nodes.new("ShaderNodeMixShader")
        weight=op("MULTIPLY",accent.outputs["Color"],op("MULTIPLY",power.outputs[0],.20))
        link(weight,blend.inputs[0]);link(surface,blend.inputs[1]);link(tint.outputs[0],blend.inputs[2])
        surface=blend.outputs[0]
        emission=nodes.new("ShaderNodeEmission")
        link(tex.outputs["Color"],emission.inputs[0]);link(power.outputs[0],emission.inputs[1])
        n=nodes.new("ShaderNodeAddShader")
        link(surface,n.inputs[0]);link(emission.outputs[0],n.inputs[1])
        surface=n.outputs[0]
    link(surface,out.inputs["Surface"])
materials={}
for slot in wall.material_slots:
    original=slot.material
    if original not in materials:
        copy=original.copy()
        copy.name="Surface sensing | "+original.name
        attach(copy)
        materials[original]=copy
    slot.material=materials[original]
scene.frame_set(82)
scene.render.filepath="//../Cache/P01-P04_glitch_v072/f"
bpy.ops.wm.save_as_mainfile(filepath=str(native),compress=True)
bpy.ops.wm.open_mainfile(filepath=str(native))
scene=bpy.context.scene
assert bpy.data.images["Casing | feathered sensing grid"].packed_file
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
changed = set(range(79,115)) | set(range(193,253))
scene.frame_set(82)
bpy.ops.render.render()
times = {}
for f in dict.fromkeys((82,201,215,*sorted(changed))):
    scene.frame_set(f)
    scene.render.filepath = str(cache / f"f{f:04}.png")
    for attempt in range(2):
        start = perf_counter()
        bpy.ops.render.render(write_still=True)
        elapsed = perf_counter()-start
        if elapsed < 5:
            break
    assert elapsed < 5,(f,elapsed)
    times[f] = elapsed
for f in set(range(1,433))-changed:
    name = f"f{f:04}.png"
    if (cache/name).exists():
        continue
    os.link(shot/"Cache/P01-P04_glitch_v071"/name, cache/name)
(cache/"render-times.json").write_text(json.dumps(times))


