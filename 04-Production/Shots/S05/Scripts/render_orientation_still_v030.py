"""Render the S05 mounting and flow proof without altering the saved edit camera."""

import json
from pathlib import Path
from time import perf_counter

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector


shot = Path(__file__).resolve().parents[1]
source = shot / 'Scenes/S05_corrected-orientation_v030.blend'
record_path = shot / 'Notes/v030-orientation.json'
assert Path(bpy.data.filepath).resolve() == source
scene = bpy.context.scene
record = json.loads(record_path.read_text(encoding='utf-8'))
scene.render.resolution_x = 960
scene.render.resolution_y = 540
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.eevee.taa_render_samples = 4

frame = 205
scene.frame_set(frame)
original_camera = scene.camera
camera = original_camera.copy()
camera.data = original_camera.data.copy()
camera.animation_data_clear()
camera.data.animation_data_clear()
scene.collection.objects.link(camera)
scene.camera = camera
camera.name = 'ECCO-063 S05 wider proof view'
camera.data.lens = 42
camera.data.shift_x = 0
camera.data.shift_y = 0
camera.data.dof.use_dof = False

sample = record['native_frame_samples'][str(frame)]
mid_z = (sample['cap_z_m'] + sample['swept_pad_z_m'][1]) / 2
radial = Vector((original_camera.location.x, original_camera.location.y, 0)).normalized()
aim = Vector((0, 0, mid_z))
orientation = original_camera.matrix_world.to_quaternion()
original_forward = orientation @ Vector((0, 0, -1))
camera.location = aim - 2.05 * original_forward
camera.rotation_mode = 'QUATERNION'
camera.rotation_quaternion = orientation
assert radial.dot(camera.location) > 0
bpy.context.view_layer.update()


def project(point):
    point = world_to_camera_view(scene, camera, point)
    return [round(point.x, 5), round(1 - point.y, 5)]


hardware = scene.objects['S05 Shared BHA v008']
caps = []
for instance in bpy.context.evaluated_depsgraph_get().object_instances:
    if instance.is_instance and instance.parent.original == hardware and 'removable acoustic cap' in instance.object.name:
        caps.append(sum((instance.matrix_world @ Vector(p) for p in instance.object.bound_box), Vector()) / 8)
closest_cap = min(caps, key=lambda cap: (cap - camera.location).length)
proof_anchors = {'straight_sensor_pad': project(closest_cap),
                 'twisted_pad_band': project(radial * .13 + Vector((0, 0, sum(sample['swept_pad_z_m']) / 2))),
                 'uphole_axis': [project(Vector((0, 0, z))) for z in (-.25, .48)]}

path = shot / 'Previews/S05_corrected-orientation_v030_f0205.png'
scene.render.filepath = str(path)
# Initialize the renderer once, then measure the retained render through PNG write.
start = perf_counter()
bpy.ops.render.render()
setup_seconds = perf_counter() - start
start = perf_counter()
bpy.ops.render.render(write_still=True)
seconds = perf_counter() - start
assert seconds < 5 and path.is_file(), seconds
record['still'] = {'file': path.name, 'native_frame': frame, 'timeline_tc': '01:01:11:11',
                   'view': 'Wider verification camera at the native frame. Main camera stays in the candidate.',
                   'engine': scene.render.engine, 'resolution': [960, 540], 'eevee_samples': 4,
                   'renderer_initialization_and_warmup_s': setup_seconds, 'render_to_file_s': seconds,
                   'proof_anchors_normalized_from_top_left': proof_anchors}
record_path.write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
print('S05 STILL COMPLETE', path, seconds, flush=True)
