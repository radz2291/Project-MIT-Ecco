"""S02 camera-relative waveform study based on the S04 v052 close-ups."""
import bpy
import math
import json
import sys
from pathlib import Path
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

source=Path(bpy.data.filepath)
assert source.name=="S01-S02_sensor-exchange_v032.blend"
shot=source.parent.parent
target=source.with_name("S01-S02_wave-angle-study_v033.blend")
assert not target.exists()
sys.path.insert(0,str(shot.parents[1]/"Shared/Assets/Effects/Waveform/Scripts"))
from pulse_asset_api import get_input,set_input
scene=bpy.context.scene
old_frame=scene.frame_current
base=scene.camera
camera=bpy.data.objects.new("S02 camera | waveform angle study",base.data)
scene.collection.objects.link(camera)
camera.parent=base
# Camera-local roll follows the established lens and camera animation.
for frame,degrees in [(1,0),(252,0),(293,-28.5),(478,-28.5),(540,0),(756,0)]:
    camera.rotation_euler.z=math.radians(degrees)
    camera.keyframe_insert("rotation_euler",index=2,frame=frame)
for layer in camera.animation_data.action.layers:
    for strip in layer.strips:
        for bag in strip.channelbags:
            for curve in bag.fcurves:
                for key in curve.keyframe_points:
                    key.interpolation="BEZIER"
                    key.handle_left_type=key.handle_right_type="AUTO_CLAMPED"
scene.camera=camera
evidence=[]
for i in range(1,7):
    field=scene.objects[f"WF sequence event {i}"]
    mod=field.modifiers[0]
    midpoint=int(get_input(mod,"Start frame"))+25
    scene.frame_set(midpoint)
    assert scene.camera==camera
    axis=Vector(get_input(mod,"Route axis")).normalized()
    gap=get_input(mod,"Gap length m")
    mat=field.matrix_world
    p=mat@(axis*gap/2)
    view=(mat.to_3x3().inverted()@(camera.matrix_world.translation-p)).normalized()
    amplitude=axis.cross(view).normalized()
    old_up=Vector(get_input(mod,"Up axis"))
    set_input(mod,"Up axis",tuple(amplitude))
    set_input(mod,"Transverse axis",tuple(axis.cross(amplitude).normalized()))
    def angle(cam):
        a,b=[world_to_camera_view(scene,cam,x) for x in (mat.translation,mat@(axis*gap))]
        return (math.degrees(math.atan2((b.y-a.y)*540,(b.x-a.x)*960))+90)%180-90
    evidence.append(dict(event=i,frame=midpoint,before_degrees=angle(base),after_degrees=angle(camera),
                         crest_projection_before=old_up.dot(amplitude),crest_projection_after=1.0))
assert 27<evidence[0]["after_degrees"]<31,evidence
scene.frame_set(old_frame)
scene.render.filepath="//../Cache/v033-angle/S02_"
bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
bpy.ops.wm.open_mainfile(filepath=str(target))
assert all(Path(bpy.path.abspath(l.filepath)).is_file() for l in bpy.data.libraries)
for f in [1,238,540,670,756]:
    bpy.context.scene.frame_set(f)
    cam=bpy.context.scene.camera
    assert max(abs(a-b) for row1,row2 in zip(cam.matrix_world,cam.parent.matrix_world) for a,b in zip(row1,row2))<1e-6
(shot/"Notes/v033-wave-angle-study.json").write_text(json.dumps(evidence,indent=2))
