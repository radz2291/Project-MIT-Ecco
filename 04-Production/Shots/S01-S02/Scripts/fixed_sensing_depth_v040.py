"""Stage the stopped BHA at sensing depth and fit the continuous camera to it."""
import json
from pathlib import Path
import bpy

source = Path(bpy.data.filepath)
assert source.name == "S01-S02_original-thickness_v038.blend"
target = source.with_name("S01-S02_fixed-sensing-depth_v040.blend")
assert not target.exists()
scene = bpy.context.scene
camera = scene.camera
assembly = scene.objects["BHA sequence assembly"]
saved_frame = scene.frame_current

def ease(progress):
    t = min(1.0, max(0.0, progress))
    return t ** 3 * (10 + t * (-15 + 6 * t))

def matrix_error(a, b):
    return max(abs(x-y) for row_a, row_b in zip(a, b) for x, y in zip(row_a, row_b))

def state(frame):
    scene.frame_set(frame)
    cam = camera.matrix_world.copy()
    bha = assembly.matrix_world.copy()
    return cam, bha, scene.camera.data.lens

samples = (1, 95, 140, 169, 205, 238, 240, 289, 300, 354, 420, 474, 540, 600, 670, 756)
before = {frame: state(frame) for frame in samples}
scene.frame_set(283)
depth_offset = assembly.delta_location.z
assert abs(depth_offset - 0.94) < 1e-5
for frame in (241, 283, 756):
    assert assembly.keyframe_delete("delta_location", index=2, frame=frame)
assembly.delta_location.z = depth_offset
assembly["ECCO-063 approach lift m"] = 0.0
assembly["Fixed sensing depth offset m"] = depth_offset
assert abs(camera.delta_location.z) < 1e-8
for frame in range(141, 290):
    descent = ease((frame - 141) / 28)
    push = ease((frame - 240) / 49)
    camera.delta_location.z = depth_offset * descent * (1 - push)
    camera.keyframe_insert("delta_location", index=2, frame=frame)

scene.frame_set(saved_frame)
scene.render.filepath = "//../Cache/v040-fixed-sensing-depth/S02_"
bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
bpy.ops.wm.open_mainfile(filepath=str(target))
scene = bpy.context.scene
camera = scene.camera
assembly = scene.objects["BHA sequence assembly"]
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
fixed = state(300)[1]
max_drift = max(matrix_error(state(frame)[1], fixed) for frame in range(1, 355))
assert max_drift < .0001, max_drift
for frame in samples:
    new_cam, new_bha, lens = state(frame)
    old_cam, old_bha, old_lens = before[frame]
    assert lens == old_lens, frame
    if frame >= 289:
        assert matrix_error(new_cam, old_cam) < .0001, frame
        assert matrix_error(new_bha, old_bha) < .0001, frame
    elif 169 <= frame <= 240:
        assert matrix_error(new_cam.inverted() @ new_bha, old_cam.inverted() @ old_bha) < .0002, frame
    elif frame <= 140:
        assert matrix_error(new_cam, old_cam) < .0001, frame

proof = dict(fixed_depth_z_m=fixed.translation.z, static_depth_offset_m=depth_offset,
             stationary_frames_verified=[1, 354], maximum_stationary_matrix_delta=max_drift,
             scene1_camera_adjustment=[141, 169], adjusted_push=[240, 289], checked_frames=samples)
(target.parent.parent/"Notes/v040-fixed-sensing-depth.json").write_text(json.dumps(proof, indent=2))
print("VERIFIED fixed sensing depth from frame 1 through first acquisition", flush=True)
