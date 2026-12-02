"""Increase the local scan perimeter radius for Scene 2."""
from pathlib import Path
import bpy

source = Path(bpy.data.filepath)
assert source.name == "S01-S02_scan-perimeter_v042.blend"
target = source.with_name("S01-S02_thicker-scan-perimeter_v043.blend")
assert not target.exists()

def radii():
    display = bpy.data.objects["Shared fine measurement display"]
    wrapper = display.modifiers[0].node_group
    style = next(node for node in wrapper.nodes if node.type == "GROUP")
    assert style.node_tree.library is None and style.node_tree.users == 1
    return style.inputs["Line radius"], style.node_tree.nodes["Scan perimeter profile"].inputs["Radius"]

inner, perimeter = radii()
inner_radius = inner.default_value
assert abs(perimeter.default_value - .00012) < 1e-9
perimeter.default_value = .00022
bpy.context.scene.render.filepath = "//../Cache/v043-thicker-scan-perimeter/S02_"
bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
bpy.ops.wm.open_mainfile(filepath=str(target))
inner, perimeter = radii()
assert inner.default_value == inner_radius
assert abs(perimeter.default_value - .00022) < 1e-9
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
print("Verified thicker outer perimeter", flush=True)
