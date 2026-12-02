"""Two full-cadence camera excerpts for the S02 angle decision."""
import bpy
import json
import sys
import time
import traceback
from pathlib import Path

native=Path(bpy.data.filepath)
assert native.name in {"S01-S02_wave-angle-study_v033.blend","S01-S02_wave-roll-study_v035.blend","S01-S02_soft-bend_v037.blend","S01-S02_original-thickness_v038.blend","S01-S02_camera-handoff_v039.blend","S01-S02_fixed-sensing-depth_v040.blend","S01-S02_fine-inner-grid_v041.blend","S01-S02_scan-perimeter_v042.blend","S01-S02_thicker-scan-perimeter_v043.blend"}
shot=native.parent.parent
sys.path.insert(0,str(shot/"Scripts"))
from stable_full_export_v026 import Exporter
out=shot/"Previews"/native.stem
out.mkdir(exist_ok=True)
def run():
    try:
        s=bpy.context.scene
        ex=Exporter(960,540)
        s.frame_set(313)
        ex.export(out/"warm.png")
        times={}
        frames = (238, 260, 283, *range(209, 310)) if native.stem.endswith("handoff_v039") else (313,343,553,581,*range(295,355),*range(535,595))
        if native.stem.endswith("sensing-depth_v040"):
            frames = (151, 205, 238, 240, 260, 283, *range(151, 310))
        if native.stem.endswith(("inner-grid_v041","scan-perimeter_v042","thicker-scan-perimeter_v043")):
            frames = (344, 565, *range(324, 372), *range(550, 574))
        for f in dict.fromkeys(frames):
            start=time.perf_counter()
            s.frame_set(f)
            ex.export(out/f"f{f:04}.png")
            sec=time.perf_counter()-start
            if sec >= 5:
                start=time.perf_counter()
                ex.export(out/f"f{f:04}.png")
                sec=time.perf_counter()-start
            assert sec<5,(f,sec)
            times[f]=sec
        ex.close()
        (out/"times.json").write_text(json.dumps(times))
    except Exception:
        (out/"error.txt").write_text(traceback.format_exc())
    finally:
        bpy.ops.wm.quit_blender()
bpy.app.timers.register(run,first_interval=1)








