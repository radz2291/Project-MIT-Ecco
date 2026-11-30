"""Synchronized camera proof for overall line radius and bend-following radius."""
import bpy
from pathlib import Path
import json,time,sys,traceback
native=Path(bpy.data.filepath)
assert native.name=="S01-S02_bend-weight_v036.blend"
shot=native.parent.parent
sys.path[:0]=[str(shot/"Scripts"),str(shot.parents[1]/"Shared/Assets/Effects/Waveform/Scripts")]
from stable_full_export_v026 import Exporter
from pulse_asset_api import set_input
out=shot/"Previews"/native.stem
out.mkdir(exist_ok=True)
def run():
    try:
        s=bpy.context.scene
        ex=Exporter(960,540)
        s.frame_set(313);ex.export(out/'warm.png')
        times={}
        obj=s.objects['WF sequence event 1']
        for treatment in ('bend','overall'):
            if treatment=='overall':
                obj.modifiers[-1].show_viewport=False
                set_input(obj.modifiers[0],"Radius multiplier",2.5)
            for f in dict.fromkeys((313,337,*range(295,355))):
                path=out/f'{treatment}_{f:04}.png'
                start=time.perf_counter()
                s.frame_set(f);ex.export(path)
                seconds=time.perf_counter()-start
                if seconds>=5:
                    start=time.perf_counter();ex.export(path);seconds=time.perf_counter()-start
                assert seconds<5,(f,seconds)
                times[path.name]=seconds
        ex.close()
        (out/'times.json').write_text(json.dumps(times))
    except Exception:
        (out/'error.txt').write_text(traceback.format_exc())
    finally:bpy.ops.wm.quit_blender()
bpy.app.timers.register(run,first_interval=1)
