"""Install the approved shared sensor on the active port of each production shot."""
import json
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix

root = Path.cwd() / "04-Production"
source = Path(bpy.data.filepath)
open_hole = source.name == "S01-S02_straight-sub_v031.blend"
assert open_hole or source.name == "S04_straight-sub_v049.blend"
target = source.with_name("S01-S02_sensor-exchange_v032.blend" if open_hole else "S04_sensor-exchange_v050.blend")
assert not target.exists(), target
s = bpy.context.scene
original_frame = s.frame_current
sys.path.insert(0, str(root / "Shared/Assets/Effects/Waveform/Scripts"))
from pulse_asset_api import arrival_readouts, get_input, set_input

masters = root / "Shared/Assets/Effects/SensorFace"
with bpy.data.libraries.load(str(masters / "SensorFace_shared_v007.blend"), link=True) as (src, dst):
    dst.objects = ["ECCO sensor diaphragm"]
template = dst.objects[0]
with bpy.data.libraries.load(str(masters / "SensorFace_receive_v004.blend"), link=True) as (src, dst):
    dst.node_groups = [g for g in src.node_groups if "echo receive" in g]
receiver, = dst.node_groups
fields = ([f"WF sequence event {i}" for i in range(1, 7)] if open_hole else
          ["Supported | shared v021 waveform", "Reduced support | shared v021 waveform"])
events = []
for name in fields:
    field = s.objects[name]
    start = get_input(field.modifiers[0], "Start frame")
    s.frame_set(int(start) + 6)
    marks = arrival_readouts(field)
    head, tail = marks["Return head arrival"], marks["Return tail arrival"]
    events.append(dict(field=name, send=start-9, echo=head, duration=(tail-head)/.6))

port = 2 if open_hole else 3
cap_name = f"TEMP | Imaging port {port} | removable acoustic cap"
face_name = "Active sensor diaphragm | port " + str(port)

def install(cap):
    rim = cap.copy()
    rim.name = f"Active port {port} | cap edge"
    rim.data = cap.data.copy()
    bm = bmesh.new()
    bm.from_mesh(rim.data)
    bmesh.ops.delete(bm, geom=[p for p in bm.faces if abs(p.normal.z) > .95], context="FACES")
    bm.to_mesh(rim.data)
    bm.free()
    face = cap.copy()
    face.name = face_name
    face.modifiers.clear()
    face.data = template.data
    face.material_slots[0].link = "OBJECT"
    face.material_slots[0].material = cap.material_slots[0].material
    z = max(v.co.z for v in cap.data.vertices)
    face.matrix_basis = cap.matrix_basis @ Matrix.Translation((0, 0, z))
    for i, event in enumerate(events, 1):
        tx = face.modifiers.new(f"{i} Send | surface ripple", "NODES")
        tx.node_group = template.modifiers[0].node_group
        for key, value in {"Flex start frame":event["send"], "Duration frames":22.,
                           "Ripple cycles":2.4, "Peak scale m":.00175}.items():
            set_input(tx, key, value)
        rx = face.modifiers.new(f"{i} Echo | pressure and rebound", "NODES")
        rx.node_group = receiver
        for key, value in {"Echo arrival frame":event["echo"], "Response frames":event["duration"],
                           "Receive depth mm":2., "Peak footprint fraction":1/3, "Rebound strength":.7}.items():
            set_input(rx, key, value)
    return [rim, face]

def with_sensor(collection):
    replacements = {}
    for obj in collection.objects:
        if obj.name == cap_name:
            replacements[obj] = install(obj)
        elif obj.instance_collection:
            nested = with_sensor(obj.instance_collection)
            if nested:
                inst = obj.copy()
                inst.instance_collection = nested
                replacements[obj] = [inst]
    children = {child:with_sensor(child) for child in collection.children}
    if not replacements and not any(children.values()):
        return None
    copy = collection.copy()
    copy.name = "Sensor exchange | " + collection.name
    for obj, parts in replacements.items():
        copy.objects.unlink(obj)
        for part in parts:
            copy.objects.link(part)
    for child, replacement in children.items():
        if replacement:
            copy.children.unlink(child)
            copy.children.link(replacement)
    return copy

hardware = s.objects["BHA sequence assembly" if open_hole else "WORLD_HARDWARE_INSTANCE"]
updated = with_sensor(hardware.instance_collection)
assert updated
hardware.instance_collection = updated
s.frame_set(original_frame)
s.render.filepath = "//../Cache/" + target.stem + "/f"
bpy.ops.wm.save_as_mainfile(filepath=str(target),relative_remap=True,compress=True)
bpy.ops.file.make_paths_relative()
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
bpy.ops.wm.open_mainfile(filepath=str(target))
s = bpy.context.scene
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
face = bpy.data.objects[face_name]
for event in events:
    def sample(frame):
        s.frame_set(int(frame))
        dg = bpy.context.evaluated_depsgraph_get()
        position = next(tuple(i.matrix_world.translation) for i in dg.object_instances if i.object.original == face)
        verts = face.evaluated_get(dg).data.vertices
        return verts[0].co.z, max(abs(v.co.z) for v in verts), position
    assert sample(event["send"]+5)[1] > .0005
    pressure = sample(round(event["echo"] + event["duration"]*.23))
    rebound = sample(round(event["echo"] + event["duration"]*.48))
    assert pressure[0] < -.0001 and rebound[0] > .0001, (event, pressure,rebound)
    event.update(pressure_mm=pressure[0]*1000,rebound_mm=rebound[0]*1000)
print("VERIFIED",target,json.dumps(events),flush=True)
(target.parent.parent / "Notes").mkdir(exist_ok=True)
(target.parent.parent / "Notes" / (target.stem+".json")).write_text(json.dumps(events,indent=2))


