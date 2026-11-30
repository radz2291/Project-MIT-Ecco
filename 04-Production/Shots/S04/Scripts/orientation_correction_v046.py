"""Apply the ECCO-063 mounting revision to the S04 technical display."""
import json
import math
import sys
from hashlib import sha256
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

source = Path(bpy.data.filepath)
source_hash = sha256(source.read_bytes()).hexdigest()
assert source.name == "S04_connected-decay_v045.blend"
shot = source.parent.parent
production = shot.parents[1]
shared = production / "Shared/Assets/Hardware/BHA/BHA_film_v009_ecco063.blend"
shared_core = shared.parent / "Dependencies/BHA_core_satin_v002_ecco063.blend"
shared_transform_name = "ECCO_FILM_LINK"
output = source.with_name("S04_corrected-ecco-orientation_v046.blend")
proof = shot / "Previews/ECCO-063_Orientation"
eyeline_frames = (1, 24, 63, 73, 82, 96, 140, 175, 185, 194, 220, 261, 320, 350, 402)
selected = set(eyeline_frames)
scene = bpy.context.scene
fields = ("Supported | shared v021 waveform", "Reduced support | shared v021 waveform")
body_name = "ECCO unchanged source housing - D technical transparency.001"
sensor_old = "ECCO_SENSOR_REF_01"
sensor_new = "ECCO_SENSOR_REF_03"
cap_old = "TEMP | Imaging port 1 | removable acoustic cap"
cap_new = "TEMP | Imaging port 3 | removable acoustic cap"
anchors = (body_name, sensor_old, sensor_new, cap_old, cap_new,
           "UPHOLE_ADAPTER", "DOWNHOLE_ADAPTER", "UPHOLE_COLLAR", "DOWNHOLE_COLLAR",
           "UPHOLE_UNIT_COLLAR_EXTENSION", "UPHOLE_SIMPLIFIED_CONNECTION", "PDC_WEB_AND_SHANK",
           body_name + " design edges v033")
wave_dir = production / "Shared" / "Assets" / "Effects" / "Waveform"
sys.path.insert(0, str(wave_dir / "Scripts"))
from pulse_asset_api import arrival_readouts, get_input, set_input


def matrix_difference(a, b):
    return max(abs(x - y) for r, s in zip(a, b) for x, y in zip(r, s))


def instances():
    result = {}
    for item in bpy.context.evaluated_depsgraph_get().object_instances:
        name = item.object.name
        if name in anchors and name not in result:
            result[name] = (item.object.original, item.matrix_world.copy())
    return result


def eye():
    c = scene.camera
    return tuple(value for row in c.matrix_world for value in row) + (
        c.data.lens, c.data.shift_x, c.data.shift_y)


def frame_states():
    result = {}
    steel_material = scene.objects["STEEL - capped true source section"].data.materials[0]
    front = steel_material.node_tree.nodes["ECCO axial acquisition front"].outputs[0]
    for f in range(scene.frame_start, scene.frame_end + 1):
        scene.frame_set(f)
        state = (eye(), front.default_value, scene.objects["WORLD_HARDWARE_INSTANCE"].hide_render)
        result[f] = (state, instances() if f in selected else None)
    return result


def surface(obj, pose):
    return BVHTree.FromPolygons([pose @ v.co for v in obj.data.vertices],
                                [tuple(p.vertices) for p in obj.data.polygons])


def ray_route(marker, cap, steel_tree):
    sensor_obj, sensor_pose = marker
    cap_obj, cap_pose = cap
    direction = (sensor_pose.to_3x3() @ Vector((0, 0, 1))).normalized()
    cap_tree = surface(cap_obj, cap_pose)
    start, _, _, _ = cap_tree.ray_cast(sensor_pose.translation + direction * .025,
                                      -direction, .05)
    assert start is not None, sensor_obj.name
    end, _, _, _ = steel_tree.ray_cast(start, direction, .075)
    assert end is not None, (sensor_obj.name, tuple(start), tuple(direction))
    return start, end, direction


before = frame_states()
steel = scene.objects["STEEL - capped true source section"]
steel_tree = surface(steel, steel.matrix_world)
launches = (73, 185)
timing_frames = (82, 194, 220)
before_readouts = {}
for frame in timing_frames:
    scene.frame_set(frame)
    before_readouts[frame] = [arrival_readouts(scene.objects[name], scene) for name in fields]

# Confirm the expected source arrangement before inserting the shared mounting correction.
hardware = scene.objects["WORLD_HARDWARE_INSTANCE"]
assert hardware.delta_location.length == 0
assembly = hardware.instance_collection.objects["ACCEPTED_BHA_v006_LINK.001"].instance_collection
mount = assembly.objects["ECCO_FILM_LINK.001"]
assert mount.matrix_basis == Matrix.Identity(4)
with bpy.data.libraries.load(str(shared_core), link=True) as (remote, linked):
    assert shared_transform_name in remote.objects, (shared_transform_name, remote.objects)
    linked.objects = [shared_transform_name]
guide = linked.objects[0]
guide.library.filepath = bpy.path.relpath(str(shared_core))
correction = guide.matrix_basis.copy()
assert abs(correction.to_quaternion().angle - math.pi) < 1e-5
assert (correction.translation - Vector((2.4, 0, 0))).length < 1e-5
# Use a linked, non-instancing transform when available. Local S04 objects retain their
# proprietary masking/opacity animation and edge children through the collection instance.
if not guide.instance_collection and guide.parent is None:
    assembly.objects.link(guide)
    mount.parent = guide
    mount.matrix_parent_inverse = Matrix.Identity(4)
    mount.matrix_basis = Matrix.Identity(4)
else:
    mount.matrix_basis = correction
mount["ECCO-063 mounting asset"] = shared.name
mount["ECCO-063 source transform"] = guide

# The original casing response locations are physically fixed in scene space.
# Reposition the connected assembly along the casing axis so the newly downhole
# cap reaches those same locations at the existing holds.
scene.frame_set(launches[0])
bpy.context.view_layer.update()
reference = before[launches[0]][1][sensor_old][1].translation
delta = reference.x - instances()[sensor_new][1].translation.x
assert abs(delta + .94) < 1e-5, delta
hardware.delta_location.x = delta
bpy.context.view_layer.update()
route_evidence = []
for name, frame in zip(fields, launches):
    scene.frame_set(frame)
    new = instances()
    old = before[frame][1]
    original_start, original_end, _ = ray_route(old[sensor_old], old[cap_old], steel_tree)
    start, end, direction = ray_route(new[sensor_new], new[cap_new], steel_tree)
    gap = (end - start).length
    source_delta = (start - original_start).length
    contact_delta = (end - original_end).length
    assert .02 < gap < .04
    assert contact_delta < .001, (name, contact_delta)
    field = scene.objects[name]
    field.location = start
    modifier = field.modifiers[0]
    side = direction.cross(Vector((0, 0, 1))).normalized()
    up = side.cross(direction).normalized()
    for key, value in {"Gap length m": gap, "Route axis": tuple(direction),
                       "Transverse axis": tuple(side), "Up axis": tuple(up)}.items():
        set_input(modifier, key, value)
    route_evidence.append({"field": name, "launch_frame": frame, "corrected_cap": cap_new,
                           "source": list(start), "contact": list(end), "gap_mm": 1000 * gap,
                           "cap_source_change_mm": 1000 * source_delta,
                           "steel_contact_change_mm": 1000 * contact_delta})

proof.mkdir(exist_ok=True)
scene.frame_set(1)
scene.render.filepath = "//../Cache/v046/S04_"
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(output), relative_remap=True, compress=True)
bpy.ops.wm.open_mainfile(filepath=str(output), use_scripts=False)
scene = bpy.context.scene
after = frame_states()
assert all(before[frame][0] == after[frame][0] for frame in before), "Camera or acquisition drift"
instance_errors = {}
for frame in eyeline_frames:
    a, b = before[frame][1], after[frame][1]
    d = Matrix.Translation((delta, 0, 0))
    protected = ("UPHOLE_ADAPTER", "DOWNHOLE_ADAPTER", "UPHOLE_COLLAR", "DOWNHOLE_COLLAR",
                 "UPHOLE_UNIT_COLLAR_EXTENSION", "UPHOLE_SIMPLIFIED_CONNECTION", "PDC_WEB_AND_SHANK")
    instance_errors[frame] = max(matrix_difference(d @ a[name][1], b[name][1]) for name in protected)
    assert instance_errors[frame] < 1e-5, (frame, instance_errors[frame])
    if body_name + " design edges v033" in b:
        name = body_name + " design edges v033"
        before_edge = a[body_name][1].inverted() @ a[name][1]

        assert matrix_difference(b[body_name][1] @ before_edge, b[name][1]) < 1e-5
    centre = sum((Vector(c) for c in b[body_name][0].bound_box), Vector()) / 8
    body_centre_x = (b[body_name][1] @ centre).x
    assert b[sensor_new][1].translation.x - body_centre_x > .46

for frame in timing_frames:
    scene.frame_set(frame)
    actual = [arrival_readouts(scene.objects[name], scene) for name in fields]
    for old, new in zip(before_readouts[frame], actual):
        for key in ("Send head arrival", "Send tail arrival", "Return start",
                    "Return head arrival", "Return tail arrival"):
            if key in old:
                assert abs(old[key] - new[key]) < 1e-5, (frame, key, old[key], new[key])

libraries = {lib.name: lib.filepath for lib in bpy.data.libraries if lib.users}
assert all(value.startswith("//") and Path(bpy.path.abspath(value)).is_file()
           for value in libraries.values()), libraries
assert sha256(source.read_bytes()).hexdigest() == source_hash
report = {"source": str(source.relative_to(production)), "output": str(output.relative_to(production)),
          "source_sha256": source_hash,
          "mounting_asset": shared.name, "mounting_transform": [list(row) for row in correction],
          "assembly_translation_along_casing_m": delta,
          "cap_transition": [cap_old, cap_new], "routes": route_evidence,
          "camera_and_acquisition_match_frames": [scene.frame_start, scene.frame_end],
          "original_wave_timing_match_samples": timing_frames,
          "maximum_adapter_extension_bit_transform_error_m": max(instance_errors.values()),
          "physical_effect_geometry_samples": eyeline_frames, "relative_libraries": libraries}
(proof / "S04_native_verification.json").write_text(json.dumps(report, indent=2) + "\n")
print("S04_ORIENTATION_READY", json.dumps(report), flush=True)
