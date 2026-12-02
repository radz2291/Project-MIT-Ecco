"""Keep the original scan-shell boundary radius and use fine interior lines."""
from pathlib import Path
import bpy

source = Path(bpy.data.filepath)
assert source.name == "S01-S02_fine-inner-grid_v041.blend"
target = source.with_name("S01-S02_scan-perimeter_v042.blend")
assert not target.exists()

def style_group():
    wrapper = bpy.data.objects["Shared fine measurement display"].modifiers[0].node_group
    style = next(node for node in wrapper.nodes if node.type == "GROUP")
    return style, style.node_tree

style, group = style_group()
assert group.library is None and group.users == 1
nodes, links = group.nodes, group.links
grid = nodes["Mesh to Curve"]
mesh = grid.inputs["Mesh"].links[0].from_socket
grid_selection = grid.inputs["Selection"].links[0].from_socket
neighbors = nodes.new("GeometryNodeInputMeshEdgeNeighbors")
is_boundary = nodes.new("FunctionNodeCompare")
is_boundary.data_type = "INT"
is_boundary.operation = "EQUAL"
links.new(neighbors.outputs["Face Count"], is_boundary.inputs["A"])
is_boundary.inputs["B"].default_value = 1
invert = nodes.new("FunctionNodeBooleanMath")
invert.operation = "NOT"
links.new(is_boundary.outputs[0], invert.inputs[0])

def intersect(mask, label):
    node = nodes.new("FunctionNodeBooleanMath")
    node.label = label
    node.operation = "AND"
    links.new(grid_selection, node.inputs[0])
    links.new(mask, node.inputs[1])
    return node.outputs[0]

links.new(intersect(invert.outputs[0], "Interior grid only"), grid.inputs["Selection"])
perimeter = nodes.new("GeometryNodeMeshToCurve")
perimeter.label = "Scan box perimeter"
links.new(mesh, perimeter.inputs["Mesh"])
links.new(intersect(is_boundary.outputs[0], "Original outline edges"), perimeter.inputs["Selection"])
profile = nodes.new("GeometryNodeCurvePrimitiveCircle")
profile.name = "Scan perimeter profile"
profile.inputs["Resolution"].default_value = nodes["Curve Circle"].inputs["Resolution"].default_value
profile.inputs["Radius"].default_value = .00012
tube = nodes.new("GeometryNodeCurveToMesh")
links.new(perimeter.outputs["Curve"], tube.inputs["Curve"])
links.new(profile.outputs["Curve"], tube.inputs["Profile Curve"])
color = nodes.new("GeometryNodeSetMaterial")
color.inputs["Material"].default_value = nodes["Set Material"].inputs["Material"].default_value
links.new(tube.outputs["Mesh"], color.inputs["Geometry"])
join = nodes["Set Material"].outputs["Geometry"].links[0].to_node
links.new(color.outputs["Geometry"], join.inputs["Geometry"])
bpy.context.scene.render.filepath = "//../Cache/v042-scan-perimeter/S02_"
bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
bpy.ops.wm.open_mainfile(filepath=str(target))
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
style, group = style_group()
assert abs(style.inputs["Line radius"].default_value - .000035) < 1e-9
assert abs(group.nodes["Scan perimeter profile"].inputs["Radius"].default_value - .00012) < 1e-9
print("VERIFIED original perimeter and fine interior", flush=True)

