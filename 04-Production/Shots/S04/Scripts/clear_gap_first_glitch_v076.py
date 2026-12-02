"""Restore the v067 first acquisition pattern; clear the interior mud display."""
from pathlib import Path
import json
import os
from time import perf_counter
import bpy

source=Path(bpy.data.filepath)
shot=source.parent.parent
target=shot/"Scenes/S04_clear_gap_first_glitch_v076.blend"
cache=shot/"Cache/P03_continuity_v076"
cache.mkdir(exist_ok=True)
scene=bpy.context.scene
if source!=target:
    assert source.name=="S04_cylinder_and_wire_continuity_v075.blend" and not target.exists()
    ref=shot/"Scenes/S04_original_glitch_style_v067.blend"
    bpy.ops.wm.open_mainfile(filepath=str(ref))
    scene=bpy.context.scene
    names=[f"STEEL-BOUND acquisition segment ({k}, {j})" for k in range(24) for j in range(4)]
    names += [f"STEEL-ATTACHED resonance band {k}" for k in range(24)]
    samples={n:[] for n in names}
    # Read the original per-cell visibility in its actual timeline, including tile gating.
    for frame in range(81,101):
        scene.frame_set(frame)
        for n in names:
            obj=scene.objects[n]
            sock=obj.active_material.node_tree.nodes["Mix Shader"].inputs[0]
            samples[n].append(0 if obj.hide_render else sock.default_value)
    bpy.ops.wm.open_mainfile(filepath=str(source))
    scene=bpy.context.scene
    bpy.data.objects.remove(scene.objects["Internal fluid visibility volume"],do_unlink=True)
    for n,values in samples.items():
        obj=scene.objects[n]
        tile=n.startswith("STEEL-BOUND")
        tree=obj.active_material.node_tree
        opacity=tree.nodes["Mix Shader"].inputs[0]
        control=tree.nodes.new("ShaderNodeValue")
        control.label="First hit | v067 recorded pattern"
        if opacity.is_linked:
            tree.links.remove(opacity.links[0])
        tree.links.new(control.outputs[0],opacity)
        # Preserve the impact, spread four extra frames across the original release.
        for f,value in zip(range(81,101),values):
            at=f if f<=82 else 82+(f-82)*22/18
            control.outputs[0].default_value=min(1,value*(2.55 if tile else 1))
            control.outputs[0].keyframe_insert("default_value",frame=at)
        for f,hide in [(81,True), (82,False), (104,True)]:
            obj.hide_render=hide
            obj.hide_viewport=hide
            obj.keyframe_insert("hide_render",frame=f)
            obj.keyframe_insert("hide_viewport",frame=f)
    scene.frame_set(82)
    scene.render.filepath="//../Cache/P03_continuity_v076/f"
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target))
    scene=bpy.context.scene
assert "Internal fluid visibility volume" not in scene.objects
assert "Stationary organic fluid-filled channel volume" in scene.objects
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
scene.frame_set(82)
bpy.ops.render.render()
times={}
for f in dict.fromkeys((82,87,91,201,313,335,*range(1,336))):
    scene.frame_set(f)
    scene.render.filepath=str(cache/f"f{f:04}.png")
    for attempt in range(2):
        start=perf_counter()
        bpy.ops.render.render(write_still=True)
        seconds=perf_counter()-start
        if seconds<5:break
    assert seconds<5,(f,seconds)
    times[f]=seconds
for f in range(336,433):
    name=f"f{f:04}.png"
    if not (cache/name).exists():
        os.link(shot/"Cache/P03_continuity_v075"/name,cache/name)
(cache/"render-times.json").write_text(json.dumps(times))
