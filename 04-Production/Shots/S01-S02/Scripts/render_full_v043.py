"""Render all 756 frames from the v043 camera with the production pixel guides."""
from pathlib import Path
import json
import sys
import time
import traceback
import bpy

native = Path(bpy.data.filepath)
assert native.name == "S01-S02_thicker-scan-perimeter_v043.blend"
shot = native.parent.parent
sys.path.insert(0, str(shot / "Scripts"))
from stable_full_export_v026 import Exporter

width, height = 1920, 1080
out = shot / "Previews/Full-v043"
out.mkdir(exist_ok=True)
timings_path = out / "timings.json"
status = out / "status.txt"
scenes = bpy.context.scene
assert (scenes.frame_start, scenes.frame_end, scenes.render.fps) == (1, 756, 24)
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
frames = {}
if timings_path.exists():
    record = json.loads(timings_path.read_text())
    assert record["source"] == native.name and record["size"] == [width, height]
    frames = {int(frame): seconds for frame, seconds in record["seconds"].items()}

def write_timings():
    temp = timings_path.with_suffix(".tmp")
    temp.write_text(json.dumps({"source":native.name,"size":[width,height],"seconds":frames}))
    temp.replace(timings_path)

def run():
    status.write_text("running")
    exporter = None
    try:
        exporter = Exporter(width, height)
        scenes.frame_set(1)
        exporter.export(out / "warm.png")
        for frame in dict.fromkeys((1, 95, 141, 238, 240, 283, 313, 344, 474, 565, 650, 720, 756,
                                    *range(1, 757))):
            path = out / f"f{frame:04}.png"
            if frame in frames and path.exists():
                continue
            scenes.frame_set(frame)
            start = time.perf_counter()
            exporter.export(path)
            duration = time.perf_counter() - start
            if duration >= 5:
                start = time.perf_counter()
                exporter.export(path)
                duration = time.perf_counter() - start
            assert duration < 5, (frame, duration)
            frames[frame] = duration
            write_timings()
        assert len(frames) == 756
        status.write_text("complete")
    except Exception:
        status.write_text(traceback.format_exc())
    finally:
        if exporter:
            exporter.close()
        bpy.ops.wm.quit_blender()

bpy.app.timers.register(run, first_interval=1)
