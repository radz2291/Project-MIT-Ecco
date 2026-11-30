"""Version the shared downhole adapter and verify its four shot consumers."""

import json
import sys
from hashlib import file_digest
from math import cos, hypot, pi, sin, tau
from pathlib import Path

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from mathutils.bvhtree import BVHTree


base_record = Path(__file__).resolve().parent
straight = '--straight-sub' in sys.argv
continuous = straight or '--continuous-sub' in sys.argv
record = base_record.with_name('T-066' if straight else 'T-065') if continuous else base_record
record.mkdir(exist_ok=True)
production = base_record.parents[2]
bha = production / 'Shared/Assets/Hardware/BHA'
old_master = bha / 'BHA_film_v009_ecco063.blend'
new_master = bha / 'BHA_film_v010_tapered-adapter.blend'
old_core = bha / 'Dependencies/BHA_core_satin_v002_ecco063.blend'
new_core = bha / 'Dependencies/BHA_core_satin_v003_tapered-adapter.blend'
if continuous:
    old_master, new_master = new_master, bha / 'BHA_film_v011_continuous-sub.blend'
    old_core, new_core = new_core, bha / 'Dependencies/BHA_core_satin_v004_continuous-sub.blend'
if straight:
    old_master, new_master = new_master, bha / 'BHA_film_v012_straight-sub.blend'
    old_core, new_core = new_core, bha / 'Dependencies/BHA_core_satin_v005_straight-sub.blend'
part = 'DOWNHOLE_ADAPTER'
edge = 'DOWNHOLE_ADAPTER design edges v033'
segments = 64
checks = {}


def digest(path):
    with path.open('rb') as file:
        return file_digest(file, 'sha256').hexdigest()


def open_file(path):
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    return bpy.context.scene


def save_new(path):
    assert not path.exists(), path
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(path), relative_remap=True, compress=True)


def library_path(lib):
    return Path(bpy.path.abspath(lib.filepath)).resolve()


def replace_pin(previous, replacement):
    lib = next(link for link in bpy.data.libraries if library_path(link) == previous)
    lib.filepath = bpy.path.relpath(str(replacement))
    lib.reload()


def end_ring(points, side):
    x = side(v.x for v in points)
    radii = sorted(hypot(v.y, v.z) for v in points if abs(v.x - x) < 0.0001)
    return x, radii[0], radii[-1]


def points(obj, pose):
    return [pose @ v.co for v in obj.data.vertices]


def instance(name, parent=None):
    for item in bpy.context.evaluated_depsgraph_get().object_instances:
        if item.is_instance and item.object.name == name and (parent is None or item.parent.original.name == parent):
            return item.object.original, item.matrix_world.copy()
    raise LookupError(name)


def build_mesh(mesh, profile, bore):
    rings = [*profile, (profile[-1][0], bore), (profile[0][0], bore)]
    vertices = [(x, r * cos(tau * i / segments), r * sin(tau * i / segments))
                for x, r in rings for i in range(segments)]
    faces = []
    for j in range(len(rings)):
        following = (j + 1) % len(rings)
        for i in range(segments):
            next_i = (i + 1) % segments
            faces.append((j * segments + i, j * segments + next_i,
                          following * segments + next_i, following * segments + i))
    mesh.clear_geometry()
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    assert not mesh.validate()
    for face in mesh.polygons:
        ring = face.index // segments
        face.use_smooth = ring < len(profile) - 1 or ring == len(profile)


open_file(old_master)
tool, tool_pose = instance('ECCO_HOUSING_SOURCE_MESH')
tool_end = end_ring(points(tool, tool_pose), max)
collar, collar_pose = instance('DOWNHOLE_COLLAR')
collar_end = end_ring(points(collar, collar_pose), min)
start, _, narrow = tool_end
end, bore, wide = collar_end
assert abs(start - 2.4) < 1e-5 and abs(end - 2.52) < 1e-5

# Short axial lands and tangent bevels surround the single machined taper.
profile = [(start, narrow), (start + .002, narrow), (start + .006, narrow + .0012),
           (end - .009, wide - .0019), (end - .004, wide), (end, wide)]
if continuous:
    # The marked silhouette covers the lower part of the source neck and the
    # visible collar. The shared mesh represents their joined exterior for film.
    collar_end_x = end_ring(points(collar, collar_pose), max)[0]
    start, end = 2.29, collar_end_x
    profile = [(start, .088), (start + .006, .091), (start + .016, .092),
               (2.40, .097), (2.50, wide - .0008), (2.535, wide), (end, wide)]
    if straight:
        profile = [(start, wide - .0015), (start + .003, wide), (end, wide)]
    narrow = profile[0][1]
    neck = [v for v in points(tool, tool_pose) if start <= v.x <= 2.4]
    for vertex in neck:
        earlier, later = next((a, b) for a, b in zip(profile, profile[1:]) if a[0] <= vertex.x <= b[0])
        u = (vertex.x - earlier[0]) / (later[0] - earlier[0])
        assert hypot(vertex.y, vertex.z) < earlier[1] + u * (later[1] - earlier[1]) + 1e-6
assert all(a[0] < b[0] and a[1] <= b[1] for a, b in zip(profile, profile[1:]))
open_file(old_core)
adapter = bpy.data.objects[part]
mesh_name = adapter.data.name
assert adapter.library is None and adapter.matrix_world.is_identity
build_mesh(adapter.data, profile, bore)
if continuous:
    bpy.data.objects['DOWNHOLE_COLLAR'].hide_render = True
save_new(new_core)

open_file(old_master)
replace_pin(old_core, new_core)
save_new(new_master)
open_file(new_master)
adapter, pose = instance(part)
assert library_path(adapter.data.library) == new_core
assert abs(end_ring(points(adapter, pose), min)[2] - narrow) < 1e-6
assert abs(end_ring(points(adapter, pose), max)[2] - wide) < 1e-6
checks['profile_m'] = profile
checks['bore_radius_m'] = bore


def replace_technical_adapter():
    # S04 uses its own transparent material and edge layer over the shared shape.
    obj = bpy.data.objects[part]
    assert obj.library is None
    material = obj.material_slots[0].material
    if any(library_path(lib) == old_core for lib in bpy.data.libraries):
        replace_pin(old_core, new_core)
    with bpy.data.libraries.load(str(new_core), link=True) as (_, incoming):
        incoming.meshes = [mesh_name]
    obj.data = incoming.meshes[0]
    obj.material_slots[0].link = 'OBJECT'
    obj.material_slots[0].material = material
    curve = bpy.data.objects[edge].data
    assert not curve.library
    curve.splines.clear()
    for x, r in (profile[0], profile[-1]):
        spline = curve.splines.new('POLY')
        spline.points.add(segments - 1)
        for i, point in enumerate(spline.points):
            angle = tau * i / segments
            point.co = (x, r * cos(angle), r * sin(angle), 1)
        spline.use_cyclic_u = True
    for i in range(4):
        spline = curve.splines.new('POLY')
        spline.points.add(len(profile) - 1)
        for point, (x, r) in zip(spline.points, profile):
            angle = pi * i / 2
            point.co = (x, r * cos(angle), r * sin(angle), 1)
    if continuous:
        bpy.data.objects['DOWNHOLE_COLLAR'].hide_render = True
        bpy.data.objects['DOWNHOLE_COLLAR design edges v033'].hide_render = True


def signature(scene, frame):
    scene.frame_set(frame)
    camera = scene.camera
    tracked = (part, 'DOWNHOLE_COLLAR', 'UPHOLE_ADAPTER', 'PDC_WEB_AND_SHANK',
               'TEMP | Imaging port 2 | removable acoustic cap')
    return [camera.matrix_world.copy(), camera.data.lens, camera.data.shift_x, camera.data.shift_y,
            *(instance(name)[1] for name in tracked)]


def clear_straight_sub(scene):
    """Keep the existing uphole tracks outside the enlarged S05 exterior."""
    frame = scene.frame_current
    world, pose = instance(part, 'S05 Shared BHA v008')
    limits = [v.z for v in points(world, pose)]
    parent = scene.objects['S05 corrected hydraulic path placement']
    local_ends = sorted((parent.matrix_world.inverted() @ Vector((0, 0, z))).z
                         for z in (min(limits), max(limits)))

    def weight(z, padding):
        distance = np.maximum(0, np.maximum(local_ends[0] - z, z - local_ends[1]) - padding)
        t = np.clip(1 - distance / .025, 0, 1)
        return t * t * (3 - 2 * t)

    effects = bpy.data.collections['S05_v018_ContinuousHydraulics']
    amended = 0
    for obj in effects.objects:
        assert obj.parent == parent
        if 'Cutting' in obj.name:
            animation = obj.animation_data
            curves = animation.action.layers[0].strips[0].channelbag(animation.action_slot).fcurves
            x, y, z = [next(curve for curve in curves if curve.data_path == 'location' and curve.array_index == axis)
                       for axis in range(3)]
            support = max(v.co.length for v in obj.data.vertices)
            for kx, ky, kz in zip(x.keyframe_points, y.keyframe_points, z.keyframe_points):
                radius = hypot(kx.co.y, ky.co.y)
                correction = max(0, wide + support + .002 - radius) * weight(kz.co.y, support + .004)
                if correction:
                    kx.co.y *= 1 + correction / radius
                    ky.co.y *= 1 + correction / radius
                    amended += 1
            x.update()
            y.update()
        else:
            for key in obj.data.shape_keys.key_blocks:
                coords = np.empty((len(key.data), 3), dtype=np.float32)
                key.data.foreach_get('co', coords.ravel())
                radius = np.linalg.norm(coords[:, :2], axis=1)
                correction = np.maximum(0, wide + .002 - radius) * weight(coords[:, 2], .006)
                if np.any(correction):
                    coords[:, :2] *= (1 + correction / radius)[:, None]
                    key.data.foreach_set('co', coords.ravel())
                    amended += 1
    scene.frame_set(frame)
    return amended


def hydraulic_clearance(scene, frames):
    effects = bpy.data.collections['S05_v018_ContinuousHydraulics']
    tests = 0
    for frame in frames:
        scene.frame_set(frame)
        a, pose = instance(part, 'S05 Shared BHA v008')
        bounds = [v.z for v in points(a, pose)]
        steel = BVHTree.FromPolygons(points(a, pose), [tuple(p.vertices) for p in a.data.polygons])
        dg = bpy.context.evaluated_depsgraph_get()
        for obj in effects.objects:
            obj_eval = obj.evaluated_get(dg)
            box_z = [(obj_eval.matrix_world @ Vector(v)).z for v in obj_eval.bound_box]
            if min(box_z) > max(bounds) or max(box_z) < min(bounds):
                continue
            vertices = points(obj_eval, obj_eval.matrix_world)
            poly = [tuple(p.vertices) for p in obj_eval.data.polygons]
            if poly:
                tests += 1
                assert not steel.overlap(BVHTree.FromPolygons(vertices, poly)), (frame, obj.name)
    assert tests
    return tests


consumers = {
    'S01-S02': ('S01-S02_orientation_ecco063_v028.blend', 'S01-S02_tapered-adapter_v029.blend',
                (180, 238, 240, 265, 313, 333, 640, 670)),
    'S04': ('S04_corrected-ecco-orientation_v046.blend', 'S04_tapered-adapter_v047.blend',
            (1, 80, 215, 350, 380, 402)),
    'S05': ('S05_corrected-orientation_v030.blend', 'S05_tapered-adapter_v031.blend',
            (3, 10, 20, 56, 110, 175, 205, 270, 333)),
}
if continuous:
    consumers = {
        'S01-S02': ('S01-S02_tapered-adapter_v029.blend', 'S01-S02_continuous-sub_v030.blend', consumers['S01-S02'][2]),
        'S04': ('S04_tapered-adapter_v047.blend', 'S04_continuous-sub_v048.blend', consumers['S04'][2]),
        'S05': ('S05_tapered-adapter_v031.blend', 'S05_continuous-sub_v032.blend', consumers['S05'][2]),
    }
if straight:
    consumers = {
        'S01-S02': ('S01-S02_continuous-sub_v030.blend', 'S01-S02_straight-sub_v031.blend', consumers['S01-S02'][2]),
        'S04': ('S04_continuous-sub_v048.blend', 'S04_straight-sub_v049.blend', consumers['S04'][2]),
        'S05': ('S05_continuous-sub_v032.blend', 'S05_straight-sub_v033.blend', consumers['S05'][2]),
    }
for shot, (original, candidate, frames) in consumers.items():
    directory = production / 'Shots' / shot / 'Scenes'
    source, output = directory / original, directory / candidate
    before_hash = digest(source)
    scene = open_file(source)
    before = {f: signature(scene, f) for f in frames}
    if shot == 'S04':
        replace_technical_adapter()
    else:
        replace_pin(old_master, new_master)
    scene.frame_set(frames[0])
    changed_paths = clear_straight_sub(scene) if straight and shot == 'S05' else 0
    scene.render.filepath = f'//../Cache/{candidate.removesuffix(".blend")}/{shot}_'
    save_new(output)
    scene = open_file(output)
    result = {}
    for frame in frames:
        after = signature(scene, frame)
        for prior, current in zip(before[frame], after):
            if isinstance(prior, float):
                assert prior == current
            else:
                assert max(abs(a-b) for row1, row2 in zip(prior, current) for a,b in zip(row1, row2)) < 2e-6
        obj, pose = instance(part)
        assert library_path(obj.data.library) == new_core
        projected = [world_to_camera_view(scene, scene.camera, v) for v in points(obj, pose)]
        front = [point for point in projected if point.z > .01]
        if front:
            bounds = [min(p.x for p in front), min(1-p.y for p in front),
                      max(p.x for p in front), max(1-p.y for p in front)]
            if bounds[0] <= 1 and bounds[1] <= 1 and bounds[2] >= 0 and bounds[3] >= 0:
                result[frame] = [round(v, 4) for v in bounds]
    assert all(link.filepath.startswith('//') and library_path(link).is_file() for link in bpy.data.libraries)
    assert digest(source) == before_hash
    checks[shot] = {'source': original, 'source_sha256': before_hash, 'native': candidate,
                    'native_sha256': digest(output), 'checked_frames': list(frames),
                    'on_screen_bounds': result, 'camera_and_component_transforms_match': True}
    if shot == 'S05':
        checks[shot]['effect_mesh_checks_with_no_overlap'] = hydraulic_clearance(scene, range(3, 334, 10))
        if straight:
            checks[shot]['radially_adjusted_cutting_keys_and_wisp_shapes'] = changed_paths
    if shot == 'S04':
        assert len(bpy.data.objects[edge].data.splines) == 6

checks['shared_file_sha256'] = {path.name: digest(path) for path in (old_core, old_master, new_core, new_master)}
(record / 'adapter-verification.json').write_text(json.dumps(checks, indent=2) + '\n', encoding='utf-8')
print('ADAPTER_VERIFIED', flush=True)
