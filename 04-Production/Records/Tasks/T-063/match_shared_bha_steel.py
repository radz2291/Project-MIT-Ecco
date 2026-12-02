"""Match the lower BHA steel to the ECCO housing in the shot and in shaded renders."""
from pathlib import Path
from hashlib import sha256

import bpy

root = Path.cwd() / "04-Production"
bha = root / "Shared/Assets/Hardware/BHA"
old_core = bha / "Dependencies/BHA_core_satin_v006_clear-collar.blend"
new_core = bha / "Dependencies/BHA_core_satin_v007_matched-steel.blend"
old_master = bha / "BHA_film_v013_clear-collar.blend"
new_master = bha / "BHA_film_v014_matched-steel.blend"
scenes = root / "Shots/S01-S02/Scenes"
old_shot = scenes / "S01-S02_clear-collar_v044.blend"
new_shot = scenes / "S01-S02_matched-bha-steel_v045.blend"


def open_scene(path):
    bpy.ops.wm.open_mainfile(filepath=str(path), use_scripts=False)


def save_scene(path):
    assert path in (new_core, new_master, new_shot), path
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(path), relative_remap=True, compress=True)


def absolute(library):
    return Path(bpy.path.abspath(library.filepath)).resolve()


def repin(previous, successor):
    library, = (lib for lib in bpy.data.libraries if absolute(lib) == previous)
    library.filepath = bpy.path.relpath(str(successor))
    library.reload()


def check(path, expected_core, collar_visible):
    open_scene(path)
    assert all(absolute(lib).exists() for lib in bpy.data.libraries)
    scene = bpy.context.scene
    if path.parent == scenes:
        scene.frame_set(696)
    instances = bpy.context.evaluated_depsgraph_get().object_instances
    hardware = [(i.object.original, i.matrix_world.copy()) for i in instances
                if i.object.name in {"DOWNHOLE_ADAPTER", "DOWNHOLE_COLLAR", "PDC_WEB_AND_SHANK",
                                     "ECCO_HOUSING_SOURCE_MESH"}]
    assert len([o for o, _ in hardware if o.name == "DOWNHOLE_COLLAR"]) == int(collar_visible)
    fitting, = [o for o, _ in hardware if o.name == "DOWNHOLE_ADAPTER"]
    assert absolute(fitting.data.library) == expected_core
    return {o.name: (tuple(tuple(row) for row in matrix),
                     sha256(repr([tuple(v.co) for v in o.data.vertices]).encode()).hexdigest())
            for o, matrix in hardware if o.name != "DOWNHOLE_COLLAR"}


baseline = check(old_shot, old_core, False)
open_scene(old_core)
collar = bpy.data.objects["DOWNHOLE_COLLAR"]
assert collar.hide_render and collar.hide_viewport
housing = bpy.data.objects["ECCO_HOUSING_SOURCE_MESH"].data.materials[0]
steel_names = ("WORLD_AdapterSteel", "WORLD_PDC_Steel", "WORLD_PDC_Web")
for name in steel_names:
    material = bpy.data.materials[name]
    material.diffuse_color = housing.diffuse_color
    material.roughness = housing.roughness
    material.metallic = housing.metallic

# Adapter and blade steel already use the shared satin group.
# Bring the bit web onto those same shader controls while keeping its material ID.
adapter = bpy.data.materials[steel_names[0]]
web = bpy.data.materials[steel_names[-1]].node_tree
reference = adapter.node_tree.nodes["Shared satin controls"]
satin = web.nodes.new("ShaderNodeGroup")
satin.node_tree = reference.node_tree
satin.name = reference.name
for source_in, target_in in zip(reference.inputs, satin.inputs):
    target_in.default_value = source_in.default_value
for link in adapter.node_tree.links:
    if link.from_node == reference:
        web.links.new(satin.outputs[link.from_socket.name],
                      web.nodes[link.to_node.name].inputs[link.to_socket.name])
print("MATCHED", tuple(housing.diffuse_color), steel_names, flush=True)
save_scene(new_core)

open_scene(old_master)
repin(old_core, new_core)
save_scene(new_master)
check(new_master, new_core, False)

open_scene(old_shot)
repin(old_core, new_core)
save_scene(new_shot)
assert check(new_shot, new_core, False) == baseline
print("VERIFIED", new_core.name, new_master.name, new_shot.name, flush=True)
