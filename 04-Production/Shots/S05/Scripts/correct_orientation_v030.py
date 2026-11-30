"""Remount ECCO and carry its authored hydraulic paths into the corrected pose."""

from hashlib import file_digest
import json
from math import hypot
from pathlib import Path
from time import perf_counter

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree


shot = Path(__file__).resolve().parents[1]
source = shot / 'Scenes/S05_establishing-opening_v029.blend'
destination = shot / 'Scenes/S05_corrected-orientation_v030.blend'
shared = shot.parents[1] / 'Shared/Assets/Hardware/BHA/BHA_film_v009_ecco063.blend'
evidence = shot / 'Notes/v030-orientation.json'
frames = (3, 56, 110, 175, 205, 270, 304, 333)
first, last = 1, 432
opposite_frame = first + last
housing = 'ECCO_HOUSING_SOURCE_MESH'
cap_prefix = 'TEMP | Imaging port'
assembly_name = 'S05 Shared BHA v008'
joint_name = 'S05 Shared uphole joint'


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def matrix_error(a, b):
    return max(abs(left - right) for row_a, row_b in zip(a, b) for left, right in zip(row_a, row_b))


def evaluated_instances(parent):
    return {
        instance.object.name: (instance.object.original, instance.matrix_world.copy())
        for instance in bpy.context.evaluated_depsgraph_get().object_instances
        if instance.is_instance and instance.parent.original == parent and instance.show_self
    }


def action_curves(owner):
    animation = owner.animation_data
    action = animation.action
    return action.layers[0].strips[0].channelbag(animation.action_slot).fcurves


def reverse_key_times(owner):
    for curve in action_curves(owner):
        keys = tuple((point.co.x, point.co.y) for point in curve.keyframe_points)
        assert all(point.interpolation == 'LINEAR' for point in curve.keyframe_points)
        for point, (frame, value) in zip(curve.keyframe_points, reversed(keys)):
            point.co = (opposite_frame - frame, value)
        curve.update()


def camera_state(scene):
    camera = scene.camera
    return camera.matrix_world.copy(), tuple(getattr(camera.data, x) for x in ('lens', 'shift_x', 'shift_y'))


def library_path(library):
    assert library.filepath.startswith('//'), library.filepath
    # Blender normalizes loaded libraries to paths relative to the open file.
    return Path(bpy.path.abspath(library.filepath)).resolve()


def mesh_center(obj, world):
    return sum((world @ Vector(v) for v in obj.bound_box), Vector()) / 8


def mesh_tree(objects):
    vertices, faces, labels = [], [], []
    for obj, matrix in objects:
        if obj.type != 'MESH' or obj.hide_render:
            continue
        offset = len(vertices)
        vertices.extend(matrix @ v.co for v in obj.data.vertices)
        faces.extend(tuple(offset + index for index in p.vertices) for p in obj.data.polygons)
        labels.extend([obj.name] * len(obj.data.polygons))
    return BVHTree.FromPolygons(vertices, faces), labels


def retarget_volume_shader(material, mapping):
    tree = material.node_tree
    position = tree.nodes['Geometry'].outputs['Position']
    targets = [link.to_socket for link in tree.links if link.from_socket == position]
    assert len(targets) == 2
    offset = tree.nodes.new('ShaderNodeVectorMath')
    offset.operation = 'SUBTRACT'
    offset.label = 'Corrected flow origin'
    offset.location = (-1040, 80)
    offset.inputs[1].default_value = mapping.translation
    inverse = tree.nodes.new('ShaderNodeVectorRotate')
    inverse.rotation_type = 'EULER_XYZ'
    inverse.label = 'Map into the original flow coordinates'
    inverse.location = (-850, 80)
    inverse.inputs['Rotation'].default_value = mapping.to_quaternion().inverted().to_euler()
    tree.links.new(position, offset.inputs[0])
    tree.links.new(offset.outputs['Vector'], inverse.inputs['Vector'])
    for socket in targets:
        tree.links.new(inverse.outputs['Vector'], socket)
    reverse_key_times(tree)


def trim_wisps_at_fixed_bit(wisps, mapping):
    # Only the shoe-side wisp extension can enter the unchanged fixed bit. Fade
    # it out before trimming; the corrected housing and pad interaction are well
    # above this boundary. Original wisp geometry and shape keys stay editable.
    start, end = -1.43, -1.32
    group = bpy.data.node_groups.new('S05 external wisps clear of fixed bit', 'GeometryNodeTree')
    group.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    group.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    source = group.nodes.new('NodeGroupInput')
    output = group.nodes.new('NodeGroupOutput')
    position = group.nodes.new('GeometryNodeInputPosition')
    separate = group.nodes.new('ShaderNodeSeparateXYZ')
    compare = group.nodes.new('ShaderNodeMath')
    compare.operation = 'GREATER_THAN'
    compare.inputs[1].default_value = mapping.translation.z - start
    delete = group.nodes.new('GeometryNodeDeleteGeometry')
    delete.domain = 'POINT'
    group.links.new(position.outputs['Position'], separate.inputs['Vector'])
    group.links.new(separate.outputs['Z'], compare.inputs[0])
    group.links.new(compare.outputs[0], delete.inputs['Selection'])
    group.links.new(source.outputs['Geometry'], delete.inputs['Geometry'])
    group.links.new(delete.outputs['Geometry'], output.inputs['Geometry'])
    for obj in wisps:
        modifier = obj.modifiers.new('Keep wisps outside fixed bit', 'NODES')
        modifier.node_group = group

    tree = wisps[0].data.materials[0].node_tree
    mix = tree.nodes['Mix Shader']
    fac = mix.inputs[0].links[0].from_socket
    coordinate = tree.nodes.new('ShaderNodeSeparateXYZ')
    fade = tree.nodes.new('ShaderNodeMapRange')
    fade.interpolation_type = 'SMOOTHERSTEP'
    fade.inputs['From Min'].default_value = start
    fade.inputs['From Max'].default_value = end
    opacity = tree.nodes.new('ShaderNodeMath')
    opacity.operation = 'MULTIPLY'
    tree.links.new(tree.nodes['Geometry'].outputs['Position'], coordinate.inputs['Vector'])
    tree.links.new(coordinate.outputs['Z'], fade.inputs['Value'])
    tree.links.new(fac, opacity.inputs[0])
    tree.links.new(fade.outputs['Result'], opacity.inputs[1])
    tree.links.new(opacity.outputs[0], mix.inputs[0])
    return [start, end]


assert Path(bpy.data.filepath).resolve() == source
assert not destination.exists()
assert shared.is_file()
source_hash = digest(source)
scene = bpy.context.scene
assembly = scene.objects[assembly_name]
joint = scene.objects[joint_name]
spin = assembly.parent
fluid = scene.objects['S05_v018_AnnularFluidDomain']
effects = bpy.data.collections['S05_v018_ContinuousHydraulics']
cuttings = sorted((obj for obj in effects.objects if 'Cutting' in obj.name), key=lambda obj: obj.name)
wisps = sorted((obj for obj in effects.objects if 'Wisp' in obj.name), key=lambda obj: obj.name)
assert len(cuttings) == 9 and len(wisps) == 70
baseline = {}
for frame in (*frames, first, last):
    scene.frame_set(frame)
    baseline[frame] = (camera_state(scene), joint.matrix_world.copy(), spin.matrix_world.copy())

original_tracks = {}
for obj in cuttings:
    axes = [curve for curve in action_curves(obj) if curve.data_path == 'location']
    original_tracks[obj.name] = [Vector([curve.evaluate(frame) for curve in axes])
                                 for frame in range(first, last + 1)]

scene.frame_set(first)
old_parts = evaluated_instances(assembly)
old_housing = old_parts[housing][1]
with bpy.data.libraries.load(str(shared), link=True) as (_, linked):
    linked.collections = ['WORLD_HARDWARE']
assembly.instance_collection = linked.collections[0]
bpy.context.view_layer.update()
new_parts = evaluated_instances(assembly)
new_housing = new_parts[housing][1]
spin_first = baseline[first][2]
spin_last = baseline[last][2]
rig_flip = spin_first.inverted() @ (new_housing @ old_housing.inverted()) @ spin_first
assert abs(rig_flip.determinant() - 1.0) < 1e-5
assert (rig_flip.to_3x3() @ Vector((0, 0, 1))).z < -0.99999
assert matrix_error(old_parts['UPHOLE_ADAPTER'][1], new_parts['UPHOLE_ADAPTER'][1]) < 1e-6
assert matrix_error(old_parts['DOWNHOLE_ADAPTER'][1], new_parts['DOWNHOLE_ADAPTER'][1]) < 1e-6

# Spin is linear about the tube axis. Flipping the tube reverses that axis,
# so pairing f with 433-f produces one constant transform for the old paths.
mapping = spin_first @ rig_flip @ spin_last.inverted()
midpoint = rig_flip.translation.z / 2
parent = bpy.data.objects.new('S05 corrected hydraulic path placement', None)
scene.collection.objects.link(parent)
parent.matrix_basis = mapping
for obj in cuttings:
    assert obj.parent is None
    obj.parent = parent
    reverse_key_times(obj)
for obj in wisps:
    assert obj.parent is None and matrix_error(obj.matrix_basis, Matrix.Identity(4)) < 1e-6
    obj.parent = parent
    reverse_key_times(obj.data.shape_keys)
bit_wisp_fade = trim_wisps_at_fixed_bit(wisps, mapping)

fluid.animation_data_clear()
fluid.parent = spin
fluid.matrix_basis = rig_flip
retarget_volume_shader(fluid.data.materials[0], mapping)

# Leave the old uphole joint library in the original scene for its unchanged
# connection. The corrected master owns the tool assembly instance alone.
for library in bpy.data.libraries:
    if library.parent is None and not library.filepath.startswith('//'):
        library.filepath = bpy.path.relpath(library.filepath)

min_step = float('inf')
for obj in cuttings:
    curve = next(curve for curve in action_curves(obj) if curve.data_path == 'location' and curve.array_index == 2)
    native_z = [rig_flip.translation.z - curve.evaluate(frame) for frame in range(first, last + 1)]
    min_step = min(min_step, *(end - start for start, end in zip(native_z, native_z[1:])))
assert min_step > 0, min_step

steel_clearance = float('inf')
borehole_clearance = float('inf')
old_track_error = 0.0
overlaps = []
samples = {}
for frame in frames:
    scene.frame_set(frame)
    assert camera_state(scene) == baseline[frame][0]
    assert matrix_error(joint.matrix_world, baseline[frame][1]) < 1e-6
    parts = evaluated_instances(assembly)
    dg = bpy.context.evaluated_depsgraph_get()
    current_steel, steel_labels = mesh_tree([*parts.values(), *evaluated_instances(joint).values()])
    bounds = [mesh_center(obj, matrix) for name, (obj, matrix) in parts.items() if name.startswith(cap_prefix)]
    cap_z = sum(v.z for v in bounds) / len(bounds)
    sweep_upper = rig_flip.translation.z - 0.15
    sweep_lower = rig_flip.translation.z - 0.50
    assert cap_z < sweep_lower < sweep_upper < parts['UPHOLE_ADAPTER'][1].translation.z
    for obj in cuttings:
        world = obj.matrix_world
        expected = mapping @ original_tracks[obj.name][last - frame]
        old_track_error = max(old_track_error, (world.translation - expected).length)
    for obj in [*cuttings, *wisps]:
        evaluated = obj.evaluated_get(dg)
        mesh = evaluated.to_mesh()
        if not mesh.polygons:
            evaluated.to_mesh_clear()
            continue
        points = [evaluated.matrix_world @ vertex.co for vertex in mesh.vertices]
        effect_tree = BVHTree.FromPolygons(points, [tuple(p.vertices) for p in mesh.polygons])
        intersection = current_steel.overlap(effect_tree)
        if intersection:
            names = sorted({steel_labels[a] for a, _ in intersection})
            z_values = [points[i].z for _, b in intersection for i in mesh.polygons[b].vertices]
            overlaps.append((frame, obj.name, names, min(z_values), max(z_values)))
        for point in (points if obj in cuttings else points[::5]):
            borehole_clearance = min(borehole_clearance, .155575 - hypot(point.x, point.y))
            steel_clearance = min(steel_clearance, current_steel.find_nearest(point)[3])
        evaluated.to_mesh_clear()
    samples[frame] = {
        'cap_z_m': cap_z, 'swept_pad_z_m': [sweep_lower, sweep_upper],
        'cap_in_camera': [list(world_to_camera_view(scene, scene.camera, v)) for v in bounds],
        'short_pad_band_in_camera': [list(world_to_camera_view(scene, scene.camera, Vector((0, 0, z))))
                                     for z in (sweep_lower, sweep_upper)],
        'cutting_1_z_m': cuttings[0].matrix_world.translation.z,
    }
assert old_track_error < 1e-5, old_track_error
assert borehole_clearance > 0, borehole_clearance
assert steel_clearance > 0, steel_clearance
assert not overlaps, overlaps

scene.frame_set(304)
scene.render.filepath = '//../Cache/v030/S05_'
scene['ecc063_hydraulics'] = 'Illustrative pad flow remapped from the checked S05 routes. Positive Z remains uphole.'
bpy.ops.wm.save_as_mainfile(filepath=str(destination), relative_remap=False)
bpy.ops.wm.open_mainfile(filepath=str(destination), load_ui=False)
scene = bpy.context.scene
assert Path(bpy.data.filepath) == destination
paths = {lib.filepath: str(library_path(lib)) for lib in bpy.data.libraries}
assert all(Path(path).is_file() for path in paths.values()), paths
assert library_path(scene.objects[assembly_name].instance_collection.library) == shared
assert digest(source) == source_hash
record = {
    'source': source.name, 'source_sha256': source_hash, 'native': destination.name,
    'native_sha256': digest(destination), 'shared': shared.name,
    'reopened_relative_links': {key: str(Path(path).relative_to(shot.parents[2])) for key, path in paths.items()},
    'correction_center_z_m': midpoint, 'min_cutting_axial_step_m': min_step,
    'remapped_cuttings': len(original_tracks), 'remapped_wisps': 70, 'camera_and_joint_sampled_unchanged': True,
    'max_cutting_position_equivalence_error_m': old_track_error,
    'min_sampled_point_to_steel_m': steel_clearance, 'min_sampled_point_to_borehole_m': borehole_clearance,
    'sampled_steel_mesh_intersections': overlaps,
    'wisp_fade_near_fixed_bit_z_m': bit_wisp_fade,
    'native_frame_samples': samples,
    'scope': 'Illustrative flow. Native frame checks and still review only.',
}
evidence.write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
print('S05 BUILD COMPLETE', destination, flush=True)
