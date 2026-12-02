"""P03: reshape the existing fixed wear and read it with the existing axial acquisition."""
from pathlib import Path
import math
import json
import os
import sys
from time import perf_counter
import bpy
from mathutils import Vector

scene = bpy.context.scene
source = Path(bpy.data.filepath)
shot = source.parent.parent
target = shot / "Scenes/S04_inner_wall_groove_v074.blend"
cache = shot / "Cache/P03_wear_v074"
cache.mkdir(exist_ok=True)
def shape(x,angle):
    dx=(x+3.28)/.60
    if abs(dx)>=1:
        return 0
    window=(1-dx**2)**2
    center=-.072+.040*dx
    side=(angle-center)/(.224 if angle>center else .185)
    # A rounded trough floor blends into two steeper, smoothly rolled shoulders.
    return .004*window*math.exp(-1.42*abs(side)**2.85)
if source!=target:
    assert source.name=="S04_intro_light_hold_v070.blend" and not target.exists()
    wall=scene.objects["STEEL - capped true source section"]
    mesh=wall.data
    depth=mesh.attributes["ComputedWearDepth_m"]
    edits=0
    for v,old in zip(mesh.vertices,depth.data):
        x,y,z=v.co
        radius=math.hypot(y,z)
        if radius>.165 or not -4.05<x<-2.1:
            continue
        nominal=radius-old.value
        angle=math.atan2(z,y)
        amount=shape(x,angle)
        nr=nominal+amount
        if abs(nr-radius)>1e-7:
            edits+=1
        v.co.y=y*nr/radius
        v.co.z=z*nr/radius
        old.value=amount
    mesh.update()
    bpy.context.view_layer.update()
    assert edits>50 and max(p.value for p in depth.data)<.00401
    # The cyan actual-radius arcs sample the physical inner wall, including its new floor.
    for o in scene.objects:
        if not (o.name.startswith("Station ") and "blue actual worn-sector" in o.name):
            continue
        inverse=o.matrix_world.inverted()
        for spline in o.data.splines:
            for pt in spline.points:
                loc=o.matrix_world@pt.co.to_3d()
                radial=Vector((0,loc.y,loc.z)).normalized()
                hit,pos,_,_=wall.ray_cast(Vector((loc.x,0,0)),radial)
                if hit:
                    p=inverse@(pos-radial*.00012)
                    pt.co=(*p,1)
    tree=mesh.materials[0].node_tree
    nodes=tree.nodes
    def connect(socket,target):
        tree.links.new(socket,target)
    def op(kind,a,b):
        n=nodes.new("ShaderNodeMath")
        n.operation=kind
        for i,value in enumerate((a,b)):
            if isinstance(value,bpy.types.NodeSocket):
                connect(value,n.inputs[i])
            else:
                n.inputs[i].default_value=value
        return n.outputs[0]
    depth_node=nodes["Attribute.001"].outputs["Fac"]
    depth_unit=op("MULTIPLY",depth_node,250)
    bsdf=nodes["Principled BSDF"]
    # Abrasion polishes the recessed metal. Keep the nominal steel shader at zero loss.
    rough=bsdf.inputs["Roughness"].links[0].from_socket
    connect(op("MAXIMUM",.19,op("SUBTRACT",rough,op("MULTIPLY",depth_unit,.18))),bsdf.inputs["Roughness"])
    steel=tuple(bsdf.inputs["Base Color"].default_value)
    polished=nodes.new("ShaderNodeMixRGB")
    polished.inputs[1].default_value=steel
    polished.inputs[2].default_value=tuple(min(1,q*.90) for q in steel[:3])+(1,)
    connect(depth_unit,polished.inputs[0])
    # Directional abrasion follows the two flanks of the physical recess.
    # Modulate the underlying satin colour with a signed cross-wall slope.
    z=nodes["Separate XYZ"].outputs["Z"]
    across=op("MULTIPLY",op("ADD",z,.0115),47)
    slope=op("MULTIPLY",depth_unit,across)
    shade=nodes.new("ShaderNodeVectorMath")
    shade.operation="SCALE"
    connect(polished.outputs[0],shade.inputs[0])
    connect(op("MAXIMUM",.42,op("ADD",1,op("MULTIPLY",slope,-1.32))),shade.inputs["Scale"])
    connect(shade.outputs[0],bsdf.inputs["Base Color"])
    # Slight lengthwise abrasion breaks up the specular reflection inside the groove.
    grain_space=nodes.new("ShaderNodeVectorMath")
    grain_space.operation="MULTIPLY"
    connect(nodes["Geometry"].outputs["Position"],grain_space.inputs[0])
    grain_space.inputs[1].default_value=(48,1900,1900)
    grain=nodes.new("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value=1
    grain.inputs["Detail"].default_value=1
    connect(grain_space.outputs[0],grain.inputs["Vector"])
    texture=op("MULTIPLY",depth_unit,op("MULTIPLY",.045,op("SUBTRACT",grain.outputs["Fac"],.5)))
    roughness=bsdf.inputs["Roughness"]
    connect(op("ADD",roughness.links[0].from_socket,texture),roughness)
    nodes["Map Range.002"].inputs["To Max"].default_value=.46
    # Soft registered contours appear only inside the existing recorded sector.
    x=nodes["Separate XYZ"].outputs["X"]
    front=nodes["ECCO axial acquisition front"].outputs[0]
    def feather(distance):
        ramp=nodes.new("ShaderNodeMapRange")
        ramp.interpolation_type="SMOOTHSTEP"
        ramp.inputs["From Max"].default_value=.070
        connect(distance,ramp.inputs["Value"])
        return ramp.outputs["Result"]
    mask=op("MULTIPLY",feather(op("SUBTRACT",x,front)),feather(op("SUBTRACT",-3.02,x)))
    gated=op("MULTIPLY",mask,nodes["Expose fixed recorded depth"].outputs[0])
    connect(op("MULTIPLY",nodes["Math.003"].outputs[0],mask),nodes["Mix Shader"].inputs[0])
    def contour(level,width):
        delta=op("DIVIDE",op("SUBTRACT",depth_node,level),width)
        return op("EXPONENT",op("MULTIPLY",-1,op("MULTIPLY",delta,delta)),0)
    ink=op("MULTIPLY",contour(.00165,.00018),.30)
    glow=nodes.new("ShaderNodeEmission")
    glow.inputs[0].default_value=(.12,.82,.83,1)
    connect(op("MULTIPLY",gated,ink),glow.inputs[1])
    output=nodes["Material Output"].inputs["Surface"]
    base=output.links[0].from_socket
    add=nodes.new("ShaderNodeAddShader")
    connect(base,add.inputs[0]);connect(glow.outputs[0],add.inputs[1]);connect(add.outputs[0],output)
    scene.frame_set(400)
    scene.render.filepath="//../Cache/P03_wear_v074/f"
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target))
    scene=bpy.context.scene
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
times={}
scene.frame_set(400)
bpy.ops.render.render()
for f in dict.fromkeys((400,345,370,313,432,82,201,261,*range(262,433))):
    scene.frame_set(f)
    scene.render.filepath=str(cache/f"f{f:04}.png")
    for attempt in range(2):
        start=perf_counter()
        bpy.ops.render.render(write_still=True)
        elapsed=perf_counter()-start
        if elapsed<5:break
    assert elapsed<5,(f,elapsed)
    times[f]=elapsed
for f in set(range(1,262))-times.keys():
    name=f"f{f:04}.png"
    if not (cache/name).exists():
        os.link(shot/"Cache/P01-P04_glitch_v070"/name,cache/name)
(cache/"render-times.json").write_text(json.dumps(times))


