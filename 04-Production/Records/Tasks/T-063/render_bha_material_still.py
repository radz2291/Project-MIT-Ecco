"""Render the actual linked fitting and ECCO housing side by side under one studio light rig."""
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from time import perf_counter

import bpy
from mathutils import Quaternion, Vector

native = Path(bpy.data.filepath)
assert native.name == "S01-S02_clear-collar_v044.blend"
source = bpy.context.scene
source.frame_set(696)
hardware = [(i.object.original, i.matrix_world.copy())
            for i in bpy.context.evaluated_depsgraph_get().object_instances
            if i.is_instance and i.parent.original.name == "BHA sequence assembly"
            and i.object.type == "MESH" and not i.object.hide_render]
fitting_pose, = [pose for obj, pose in hardware if obj.name == "DOWNHOLE_ADAPTER"]
assert not any(obj.name == "DOWNHOLE_COLLAR" for obj, _ in hardware)
basis = fitting_pose.inverted()
scene = bpy.data.scenes.new("Linked BHA material comparison")
bpy.context.window.scene = scene
for obj, pose in hardware:
    local_pose = basis @ pose
    if not obj.name.startswith(("ECCO", "TEMP", "Active", "DOWNHOLE_ADAPTER", "PDC_")):
        continue
    copy = bpy.data.objects.new(obj.name + " | material review", obj.data)
    scene.collection.objects.link(copy)
    copy.matrix_world = local_pose

world = bpy.data.worlds.new("Neutral material review world")
world.use_nodes = True
world.node_tree.nodes.get("Background").inputs[0].default_value = (.036, .042, .051, 1)
world.node_tree.nodes.get("Background").inputs[1].default_value = .45
scene.world = world

target = Vector((2.43, 0, 0))
view = Vector((-.13, -1.50, 1.35))
camera_data = bpy.data.cameras.new("Review camera")
camera = bpy.data.objects.new(camera_data.name, camera_data)
scene.collection.objects.link(camera)
camera.location = target + view
camera.rotation_mode = "QUATERNION"
camera.rotation_quaternion = (-view).to_track_quat("-Z", "Y") @ Quaternion((0, 0, 1), 2.84)
camera_data.type = "ORTHO"
camera_data.ortho_scale = 2.04
scene.camera = camera


def softbox(name, location, power, width, height):
    data = bpy.data.lights.new(name, "AREA")
    data.shape = "RECTANGLE"
    data.energy, data.size, data.size_y = power * .62, width, height
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = location
    aim = Vector((location[0], 0, 0)) - obj.location
    obj.rotation_euler = aim.to_track_quat("-Z", "X").to_euler()


softbox("Upper softbox", (2.42, -.45, 1.16), 190, 2.7, .65)
softbox("Lower fill", (2.42, -1.02, -.26), 90, 2.7, .42)
softbox("Rim strip", (2.42, .74, .35), 170, 2.7, .24)
scene.render.engine = "BLENDER_EEVEE"
scene.eevee.taa_render_samples = 8
scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
output = native.parent.parent / "Previews/S02_clear-collar_material_v044.png"
with TemporaryDirectory(prefix="ecco-collar-material-") as scratch:
    benchmark = Path(scratch) / "benchmark.png"
    scene.render.filepath = str(benchmark)
    bpy.ops.render.render(write_still=True)
    started = perf_counter()
    bpy.ops.render.render(write_still=True)
    elapsed = perf_counter() - started
    assert elapsed < 5, ("material render cap", elapsed)

    copyfile(benchmark, output)
print("MATERIAL_SECONDS", elapsed, flush=True)
