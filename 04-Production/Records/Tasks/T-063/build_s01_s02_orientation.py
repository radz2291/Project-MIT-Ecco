"""Correct the installed sensor-pad order while retaining S02 acquisition geometry."""
import hashlib
import json
import time
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

root = Path.cwd()
shot = root / "04-Production" / "Shots" / "S01-S02"
source = shot / "Scenes" / "S01-S02_production_v027_clean.blend"
destination = shot / "Scenes" / "S01-S02_orientation_ecco063_v028.blend"
shared = root / "04-Production/Shared/Assets/Hardware/BHA/BHA_film_v009_ecco063.blend"
proofs = shot / "Previews" / "ECCO-063_Orientation_v028"

assert Path(bpy.data.filepath) == source, bpy.data.filepath
assert shared.is_file(),shared

proofs.mkdir(parents=True, exist_ok=True)

scene = bpy.context.scene
assembly = scene.objects["BHA sequence assembly"]
drill_string = scene.objects["Sequence string connected above BHA"]
sensor_port = "TEMP | Imaging port 2 | removable acoustic cap"
start_frames = [300, 360, 420, 480, 540, 600]
samples = [1, 180, 215, 238, 240, 241, 260, 282, 283, 295, 305, 313, 333, 670, 756]
source_sha = hashlib.sha256(source.read_bytes()).hexdigest()

def measured_hardware():
    graph = bpy.context.evaluated_depsgraph_get()
    records = {}
    for instance in graph.object_instances:
        if not instance.is_instance or not instance.parent or instance.parent.original != assembly:
            continue
        obj = instance.object
        matrix = instance.matrix_world
        if obj.name == sensor_port:
            face_z = max(vertex.co.z for vertex in obj.data.vertices)
            records[obj.name] = matrix @ Vector((0,0,face_z))
        elif obj.name in ("UPHOLE_ADAPTER", "DOWNHOLE_ADAPTER", "UPHOLE_COLLAR"):
            points = [matrix @ vertex.co for vertex in obj.data.vertices]
            records[obj.name] = Vector([(min(p[i] for p in points)+max(p[i] for p in points))/2 for i in range(3)])
            if obj.name == "UPHOLE_COLLAR":
                records["string_join_z"] = max(p.z for p in points)
        elif obj.name == "ECCO_HOUSING_SOURCE_MESH":
            # The shared mount verification measured the exact housing extent 0-2.4m.
            coordinate_units_per_meter = 1/(matrix.to_3x3() @ Vector((1,0,0))).length
            records[obj.name] = matrix @ Vector((1.2*coordinate_units_per_meter,0,0))
            records["swept_band"] = [matrix @ Vector((x*coordinate_units_per_meter,0,0)) for x in (1.0,1.35)]
    return records

def local_rigid_state(frame):
    scene.frame_set(frame)
    graph = bpy.context.evaluated_depsgraph_get()
    return {
        "camera": tuple(tuple(r) for r in scene.camera.matrix_world),
        "lens": scene.camera.data.lens,
        "tool": assembly.matrix_world.translation.copy(),
        "string_base_z": drill_string.evaluated_get(graph).matrix_world.translation.z
    }

before = {f:local_rigid_state(f) for f in sorted(set(samples+start_frames))}
baseline_ports = {}
for f in start_frames:
    scene.frame_set(f)
    baseline_ports[f] = measured_hardware()[sensor_port]
scene.frame_set(300)
with bpy.data.libraries.load(str(shared), link=True, relative=True) as (library, linked):
    assert "WORLD_HARDWARE" in library.collections
    linked.collections = ["WORLD_HARDWARE"]
(new_collection,) = linked.collections
assembly.instance_collection = new_collection
bpy.context.view_layer.update()
advance = baseline_ports[300].z - measured_hardware()[sensor_port].z
assert abs(advance - .94) < .001, advance

# The source camera looks at a fixed wall tile at the first S02 exchange.
# Lift the already connected assembly during its approach so the newly downhole
# cap arrives at the original acquisition depth. The existing string stays
# joined to its uphole collar through the original drivers.
for frame, offset in ((241,0.0),(283,advance),(756,advance)):
    assembly.delta_location.z = offset
    assembly.keyframe_insert("delta_location",index=2,frame=frame,group="ECCO-063 sensing depth")
for layer in assembly.animation_data.action.layers:
    for strip in layer.strips:
        for bag in strip.channelbags:
            for curve in bag.fcurves:
                if curve.data_path == "delta_location" and curve.array_index == 2:
                    for key in curve.keyframe_points:
                        key.interpolation = "BEZIER"
                        key.handle_left_type = key.handle_right_type = "AUTO_CLAMPED"

assembly["ECCO-063 mounting"] = "BHA v009 corrected shared ECCO mounting. Uphole string remains joined."
assembly["ECCO-063 approach lift m"] = advance

states = []
for f in sorted(set(samples+start_frames)):
    measured = local_rigid_state(f)
    original = before[f]
    assert measured["camera"] == original["camera"] and measured["lens"] == original["lens"]
    offset_z = measured["tool"].z - original["tool"].z
    string_move = measured["string_base_z"] - original["string_base_z"]
    assert abs(string_move - offset_z) < .0002, (f,string_move,offset_z)
    if f <= 241:
        assert abs(offset_z) < .0002, (f,offset_z)
    if f >= 283:
        assert abs(offset_z-advance) < .0002, (f,offset_z)
    records = measured_hardware()
    cap = records[sensor_port]
    up = records["UPHOLE_ADAPTER"]
    down = records["DOWNHOLE_ADAPTER"]
    assert up.z > cap.z > down.z, (f,tuple(up),tuple(cap),tuple(down))
    body_center_z = records["ECCO_HOUSING_SOURCE_MESH"].z
    assert cap.z < body_center_z - .46, (f,cap.z,body_center_z,[tuple(p) for p in records["swept_band"]])
    assert cap.z < min(point.z for point in records["swept_band"]) - .25
    assert abs(records["string_join_z"]-measured["string_base_z"]) < .001
    row = {"frame":f,"surface_side_adapter_z":up.z,"depth_side_adapter_z":down.z,
           "tool_center_z":body_center_z,"sensor_face":list(cap),"lift_m":offset_z,
           "string_shift_m":string_move}
    if f in start_frames:
        origin = scene.objects[f"WF sequence event {start_frames.index(f)+1}"].matrix_world.translation
        error = (origin-cap).length
        shift = (baseline_ports[f]-cap).length
        assert shift < .0003, (f,shift)
        assert error < .001, (f,error)
        row["cap_displacement_from_original_acquisition_m"] = shift
        row["wave_origin_to_cap_face_m"] = error
    states.append(row)

assert len([o for o in bpy.data.objects if o.name=="WF_MASTER_CONTROLS" and o.library])==1

scene.frame_set(238)
if not destination.exists():
    bpy.ops.wm.save_as_mainfile(filepath=str(destination), relative_remap=True, compress=True)
assert hashlib.sha256(source.read_bytes()).hexdigest() == source_sha

bpy.ops.wm.open_mainfile(filepath=str(destination),use_scripts=False)
scene = bpy.context.scene
assembly = scene.objects["BHA sequence assembly"]
assert Path(bpy.path.abspath(assembly.instance_collection.library.filepath)).resolve() == shared
missing = [lib.filepath for lib in bpy.data.libraries if not Path(bpy.path.abspath(lib.filepath)).is_file()]
assert not missing, missing
for f in start_frames:
    scene.frame_set(f)
    assert (measured_hardware()[sensor_port]-baseline_ports[f]).length < .0003

scene.render.engine = "BLENDER_WORKBENCH"
scene.render.resolution_x = 960
scene.render.resolution_y = 540
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.use_compositing = False
scene.render.use_sequencer = False
scene.display.render_aa = "8"
exports = []
for frame, name in ((238,"01_S01_oriented_tool_f0238"),(313,"02_S02_outgoing_f0313"),(333,"03_S02_wall_and_echo_f0333")):
    scene.frame_set(frame)
    scene.render.filepath = str(proofs / (name+".png"))
    started = time.perf_counter()
    bpy.ops.render.render(write_still=True)
    seconds = time.perf_counter()-started
    print("PROOF",frame,seconds,flush=True)
    assert seconds < 5, (frame,seconds)
    in_view = {}
    hardware = measured_hardware()
    for case in (sensor_port, "UPHOLE_ADAPTER", "DOWNHOLE_ADAPTER"):
        p=world_to_camera_view(scene,scene.camera,hardware[case])
        in_view[case]=list(p)
    in_view["short swept pad center axis"] = list(world_to_camera_view(scene,scene.camera,sum(hardware["swept_band"],Vector())/2))
    exports.append({"frame":frame,"path":scene.render.filepath,"seconds":seconds,"projection":in_view})

(proofs/"orientation_evidence.json").write_text(json.dumps({
    "source":str(source),"source_sha256":source_sha,"candidate":str(destination),
    "shared":str(shared),"lift_begin":241,"lift_end":283,"lift_m":advance,
    "camera_and_lens_unchanged_at_sample_frames":True,"string_follows_existing_driver":True,
    "cap_measured_in_scene":states,"native_reopened":True,"missing_libraries":missing,
    "still_exports":exports,"still_export_mode":"Workbench 960x540, 8x AA; source-playblast pixel guides are viewport overlays"
},indent=2))
print("S01S02_DONE",destination,flush=True)
