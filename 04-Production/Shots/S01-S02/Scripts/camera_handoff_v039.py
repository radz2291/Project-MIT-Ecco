"""Lock the BHA for the Scene 2 push and match the preceding camera handoff."""
import json
from pathlib import Path
import bpy

source = Path(bpy.data.filepath)
assert source.name == "S01-S02_original-thickness_v038.blend"
target = source.with_name("S01-S02_camera-handoff_v039.blend")
assert not target.exists()
scene = bpy.context.scene
camera = scene.camera
assembly = scene.objects["BHA sequence assembly"]
initial_frame = scene.frame_current

def smoothstep(progress):
    t = min(1.0, max(0.0, progress))
    return t**3 * (10 + t * (-15 + 6*t))

def state(frame):
    scene.frame_set(frame)
    return (camera.matrix_world.copy(), assembly.matrix_world.copy(), camera.data.lens)

samples = (168, 238, 240, 289, 295, 305, 337, 565, 670, 756)
before = {f: state(f) for f in samples}
scene.frame_set(283)
advance = assembly.delta_location.z
assert abs(advance - 0.94) < 1e-5
for frame in (241, 283, 756):
    assert assembly.keyframe_delete("delta_location", index=2, frame=frame)
for frame in range(169, 229):
    assembly.delta_location.z = advance * smoothstep((frame-169)/59)
    assembly.keyframe_insert("delta_location", index=2, frame=frame)
assert not any(c.data_path == "delta_location" and c.array_index == 2
               for layer in camera.animation_data.action.layers
               for strip in layer.strips for bag in strip.channelbags for c in bag.fcurves)
assert abs(camera.delta_location.z) < 1e-8
for frame in range(169, 290):
    approach = smoothstep((frame-169)/59)
    push = smoothstep((frame-240)/49)
    camera.delta_location.z = advance * approach * (1-push)
    camera.keyframe_insert("delta_location", index=2, frame=frame)

scene.frame_set(initial_frame)
scene.render.filepath = "//../Cache/v039-handoff/S02_"
bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
bpy.ops.wm.open_mainfile(filepath=str(target))
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
scene = bpy.context.scene
camera = scene.camera
assembly = scene.objects["BHA sequence assembly"]
hold = state(228)[1]
def matrix_error(a, b):
    return max(abs(x-y) for row_a,row_b in zip(a,b) for x,y in zip(row_a,row_b))

hold_error = max(matrix_error(state(f)[1], hold) for f in range(228,290))
assert hold_error < .0001, hold_error
for frame in samples:
    cam, bha, lens = state(frame)
    old_cam, old_bha, old_lens = before[frame]
    assert lens == old_lens
    if frame not in (238,240):
        assert matrix_error(cam, old_cam) < .0001 and matrix_error(bha, old_bha) < .0001, frame
    else:
        old_relative = old_cam.inverted() @ old_bha
        relative = cam.inverted() @ bha
        assert max(abs(a-b) for row_a,row_b in zip(relative,old_relative)
                   for a,b in zip(row_a,row_b)) < .0002
proof = dict(handoff_frames=[238,240], bha_position_m=list(hold.translation),
             stationary_frame_range=[228,289], depth_offset_m=advance, max_bha_matrix_error=hold_error,
             checked_original_camera_and_bha_frames=[f for f in samples if f not in (238,240)])
(target.parent.parent/"Notes/v039-camera-handoff.json").write_text(json.dumps(proof,indent=2))
print("VERIFIED handoff", flush=True)

