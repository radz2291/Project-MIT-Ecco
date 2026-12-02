"""Reduce the interior grid line radius on the Scene 2 scan shell."""
import bpy
from pathlib import Path

source = Path(bpy.data.filepath)
assert source.name == "S01-S02_fixed-sensing-depth_v040.blend"
target = source.with_name("S01-S02_fine-inner-grid_v041.blend")
assert not target.exists()

def profiles():
    display = bpy.data.objects["Shared fine measurement display"]
    wrapper = display.modifiers[0].node_group
    assert wrapper.library is None and wrapper.users == 1
    style = next(node for node in wrapper.nodes if node.type == "GROUP")
    return style.inputs["Line radius"], style.node_tree.nodes["Curve Circle.001"].inputs["Radius"]

inner, outer = profiles()
assert not inner.is_linked and abs(inner.default_value - 0.00012) < 1e-8
outer_radius = outer.default_value
inner.default_value = 0.000035
bpy.context.scene.render.filepath = "//../Cache/v041-fine-inner-grid/S02_"
bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
bpy.ops.wm.open_mainfile(filepath=str(target))
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
inner, outer = profiles()
assert abs(inner.default_value - 0.000035) < 1e-9
assert outer.default_value == outer_radius
print("VERIFIED inner and outer line radii", inner.default_value, outer.default_value, flush=True)
