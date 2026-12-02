"""Export the original Scene 2 pullback for a focused collar review."""
import json
from pathlib import Path
import sys
from time import perf_counter
import traceback

import bpy

native = Path(bpy.data.filepath)
assert native.name == "S01-S02_clear-collar_v044.blend"
shot = native.parent.parent
sys.path.insert(0, str(shot / "Scripts"))
from stable_full_export_v026 import Exporter

out = shot / "Previews/Clear-collar-v044"
out.mkdir(exist_ok=True)
status = out / "motion-check.json"
scene = bpy.context.scene
first, last = 654, 725
width, height = 1280, 720


def run():
    report = {"frame_start": first, "frame_end": last, "fps": 24, "size": [width, height],
              "seconds": {}, "benchmark_seconds": {}}
    exporter = None
    try:
        exporter = Exporter(width, height)
        scene.frame_set(696)
        exporter.export(out / "warm.png")
        for frame in (654, 675, 696, 725):
            scene.frame_set(frame)
            start = perf_counter()
            exporter.export(out / f"f{frame:04}.png")
            elapsed = perf_counter() - start
            assert elapsed < 5, (frame, elapsed)
            report["benchmark_seconds"][frame] = elapsed
        for frame in range(first, last + 1):
            target = out / f"f{frame:04}.png"
            if frame in report["benchmark_seconds"]:
                report["seconds"][frame] = report["benchmark_seconds"][frame]
                continue
            scene.frame_set(frame)
            start = perf_counter()
            exporter.export(target)
            elapsed = perf_counter() - start
            assert elapsed < 5, (frame, elapsed)
            report["seconds"][frame] = elapsed
        report["status"] = "complete"
    except Exception:
        report["status"] = "failed"
        report["error"] = traceback.format_exc()
    finally:
        if exporter:
            exporter.close()
        status.write_text(json.dumps(report, indent=2), encoding="utf-8")
        bpy.ops.wm.quit_blender()


bpy.app.timers.register(run, first_interval=1)
