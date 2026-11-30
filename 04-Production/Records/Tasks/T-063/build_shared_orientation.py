"""Create and reopen the ECCO-063 versioned BHA mounting candidate."""

from array import array
from hashlib import file_digest, sha256
from math import pi
from pathlib import Path
import json
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector


RECORD = Path(__file__).resolve().parent
PRODUCTION = RECORD.parents[2]
BHA = PRODUCTION / "Shared/Assets/Hardware/BHA"
SOURCE_MASTER = BHA / "BHA_film_v008.blend"
SOURCE_CORE = BHA / "Dependencies/BHA_core_satin_v001.blend"
OUTPUT_MASTER = BHA / "BHA_film_v009_ecco063.blend"
OUTPUT_CORE = BHA / "Dependencies/BHA_core_satin_v002_ecco063.blend"
ECCO_MASTER = BHA.parent / "ECCO/ECCO_film_v003.blend"
REPORT = RECORD / "shared-mount-verification.json"

PIVOT = Vector((1.2, 0.0, 0.0))
RADIAL_AXIS = Vector((0.0, -0.9335804, 0.35836795)).normalized()
FLIP = (Matrix.Translation(PIVOT)
        @ Matrix.Rotation(pi, 4, RADIAL_AXIS)
        @ Matrix.Translation(-PIVOT))
ECCO_OBJECTS = ("ECCO_", "TEMP |")
CAP = "TEMP | Imaging port 2 | removable acoustic cap"
HOUSING = "ECCO_HOUSING_SOURCE_MESH"
ADAPTERS = ("UPHOLE_ADAPTER", "DOWNHOLE_ADAPTER")


def file_hash(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def mesh_hash(mesh):
    vertices = array("f", [0.0]) * (len(mesh.vertices) * 3)
    loops = array("i", [0]) * len(mesh.loops)
    mesh.vertices.foreach_get("co", vertices)
    mesh.loops.foreach_get("vertex_index", loops)
    return sha256(vertices.tobytes() + loops.tobytes()).hexdigest()


def open_blend(path):
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False)


def save_new(path):
    if path.exists():
        raise FileExistsError(path)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(path), relative_remap=True)


def matrices_match(first, second, tolerance=2e-6):
    return max(abs(x - y) for a, b in zip(first, second)
               for x, y in zip(a, b)) < tolerance


def collect_preview_objects():
    records = {}
    for instance in bpy.context.evaluated_depsgraph_get().object_instances:
        obj = instance.object
        if not instance.is_instance:
            continue
        if obj.name in records:
            raise RuntimeError(f"Ambiguous instance name: {obj.name}")
        matrix = instance.matrix_world.copy()
        records[obj.name] = {
            "matrix": matrix,
            "geometry": mesh_hash(obj.data) if obj.type == "MESH" else None,
        }
        if obj.name in (HOUSING, *ADAPTERS):
            coords = np.array([matrix @ vert.co for vert in obj.data.vertices])
            records[obj.name]["ends"] = [
                float(coords[:, 0].min()), float(coords[:, 0].max())
            ]
            records[obj.name]["end_radii"] = []
            for end_x in records[obj.name]["ends"]:
                on_end = np.abs(coords[:, 0] - end_x) < 0.00015
                radii = np.linalg.norm(coords[on_end, 1:], axis=1)
                records[obj.name]["end_radii"].append([float(radii.min()), float(radii.max())])
            if obj.name == HOUSING:
                # Measure radial maxima at the swept pads, using their established x band.
                swept = ((coords[:, 0] >= 1.0) & (coords[:, 0] <= 1.4))
                records[obj.name]["swept_band_peak_radius"] = float(
                    np.linalg.norm(coords[swept, 1:], axis=1).max()
                )
    return records


before_hashes = {p: file_hash(p) for p in (SOURCE_MASTER, SOURCE_CORE, ECCO_MASTER)}
open_blend(SOURCE_MASTER)
before = collect_preview_objects()
if "--verify-existing" not in sys.argv:
    open_blend(SOURCE_CORE)
    mount = bpy.data.objects["ECCO_FILM_LINK"]
    assert mount.library is None and mount.instance_collection.name == "ECCO_FILM"
    assert matrices_match(mount.matrix_world, Matrix.Identity(4))
    mount.matrix_world = FLIP @ mount.matrix_world
    mount["ECCO-063 mount"] = "180 degree turn about the housing midpoint and imaging port 2 radial"
    bpy.context.scene["ECCO-063"] = "Illustrative mounting correction. Housing and adapters are unchanged meshes."
    save_new(OUTPUT_CORE)

    open_blend(SOURCE_MASTER)
    core_library = next(lib for lib in bpy.data.libraries
                        if Path(bpy.path.abspath(lib.filepath)).resolve() == SOURCE_CORE)
    core_library.filepath = bpy.path.relpath(str(OUTPUT_CORE))
    core_library.reload()
    bpy.context.scene["ECCO-063"] = "Versioned BHA with sensor pads downhole of shorter swept pads."
    save_new(OUTPUT_MASTER)

open_blend(OUTPUT_MASTER)
after = collect_preview_objects()
assert before.keys() == after.keys()
moved, retained = [], []
for name, prior in before.items():
    current = after[name]
    assert prior["geometry"] == current["geometry"], name
    corrected = name.startswith(ECCO_OBJECTS)
    expected = FLIP @ prior["matrix"] if corrected else prior["matrix"]
    assert matrices_match(expected, current["matrix"]), name
    (moved if corrected else retained).append(name)

assert HOUSING in moved and CAP in moved
assert all(name in retained for name in (*ADAPTERS, "PDC_WEB_AND_SHANK"))
old_cap_x = float(before[CAP]["matrix"].translation.x)
new_cap_x = float(after[CAP]["matrix"].translation.x)
assert abs(old_cap_x - 0.73) < 1e-6 and abs(new_cap_x - 1.67) < 1e-6
assert (before[CAP]["matrix"].translation.yz - after[CAP]["matrix"].translation.yz).length < 1e-6
assert after[HOUSING]["swept_band_peak_radius"] > 0.150
assert abs(after[HOUSING]["ends"][0] - after[ADAPTERS[0]]["ends"][1]) < 2e-6
assert abs(after[HOUSING]["ends"][1] - after[ADAPTERS[1]]["ends"][0]) < 2e-6

libraries = {}
for lib in bpy.data.libraries:
    path = Path(bpy.path.abspath(lib.filepath)).resolve()
    assert lib.filepath.startswith("//") and path.is_file(), (lib.filepath, path)
    libraries[lib.filepath] = str(path.relative_to(PRODUCTION))
assert any(str(OUTPUT_CORE.relative_to(PRODUCTION)) == p for p in libraries.values())
assert before_hashes == {p: file_hash(p) for p in before_hashes}

def readable(records, names):
    return {name: {k: value for k, value in records[name].items()
                   if k in ("ends", "end_radii", "swept_band_peak_radius")}
            for name in names}


evidence = {
    "source_hashes": {str(p.relative_to(PRODUCTION)): h for p, h in before_hashes.items()},
    "output_hashes": {str(p.relative_to(PRODUCTION)): file_hash(p)
                      for p in (OUTPUT_MASTER, OUTPUT_CORE)},
    "mount_matrix_bha_local": [list(row) for row in FLIP],
    "local_axis_convention": "Positive X points downhole toward the bit.",
    "sensor_cap_x_m": {"before": old_cap_x, "after": new_cap_x},
    "swept_pad_band_x_m": {"before": [1.0, 1.35], "after": [1.05, 1.4]},
    "ecco_objects_moved": moved,
    "unmoved_instance_count": len(retained),
    "source_mesh_hashes_matched": True,
    "connection_surfaces_before": readable(before, (HOUSING, *ADAPTERS)),
    "connection_surfaces_after": readable(after, (HOUSING, *ADAPTERS)),
    "connection_limit": "Both housing end planes meet their original adapter planes. "
                        "Different source-end radii exchange sides. Visual mounting only.",
    "resolved_relative_libraries": libraries,
}
REPORT.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
print(f"ECCO-063 verified {len(moved)} reoriented and {len(retained)} retained instances")
