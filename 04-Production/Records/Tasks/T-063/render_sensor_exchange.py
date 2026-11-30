"""Render production camera review clips, retaining the S02 pixel guides."""
import json
import sys
import time
import traceback
from pathlib import Path

import bpy
native = Path(bpy.data.filepath)
shot = native.parent.parent
s02 = native.stem in {"S01-S02_sensor-exchange_v032", "S01-S02_wave-thickness_v034"}
assert s02 or native.stem in {"S04_sensor-exchange_v050", "S04_wave-and-camera_v051"}
out = shot / "Previews" / native.stem
out.mkdir(exist_ok=True, parents=True)
first, last = (240,670) if s02 else (1,432)
bench = (305,344,645,660) if s02 else (52,53,80,102,220,285,330,370)
s = bpy.context.scene
times = {}
timings = out / "times.json"
if timings.exists():
    times = {int(k):v for k,v in json.loads(timings.read_text()).items()}
def run():
    try:
        s.render.image_settings.file_format = "PNG"
        s.render.image_settings.compression = 12
        s.render.resolution_percentage = 100
        s.render.resolution_x, s.render.resolution_y = 960,540
        if s02:
            sys.path.insert(0,str(shot/"Scripts"))
            from stable_full_export_v026 import Exporter
            exporter = Exporter(960,540)
            output = exporter.export
        else:
            s.eevee.taa_render_samples = 4
            def output(path):
                s.render.filepath = str(path)
                bpy.ops.render.render(write_still=True)
        for warm_frame in ([bench[0]] if s02 else [1,80,195,285,330,370]):
            s.frame_set(warm_frame)
            output(out / "warm.png")
        for f in dict.fromkeys((*bench,*range(first,last+1))):
            path = out/f"f{f:04}.png"
            if f in times and path.exists():
                continue
            t = time.perf_counter()
            s.frame_set(f)
            output(path)
            sec = time.perf_counter()-t
            if sec >= 5:
                with (out/"slow-attempts.txt").open("a") as log:
                    print(f, sec, file=log)
                t = time.perf_counter()
                output(path)
                sec = time.perf_counter()-t
            assert sec < 5, (f,sec)
            times[f] = sec
            timings.write_text(json.dumps(times))
        if s02:
            exporter.close()
        (out/"status.txt").write_text("complete")
    except Exception:
        (out/"status.txt").write_text(traceback.format_exc())
    finally:
        bpy.ops.wm.quit_blender()
if s02:
    bpy.app.timers.register(run,first_interval=1)
else:
    run()



