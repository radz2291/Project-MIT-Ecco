"""Build the opening measurement bottom-up and add a local steel casing section."""
from hashlib import sha256
import json
import sys
from math import cos, sin, radians
from pathlib import Path
from time import perf_counter

import bpy
from mathutils import Matrix

source = Path(bpy.data.filepath)
shot = source.parents[1]
target = shot / "Scenes/S06_wrap_and_casing_v019.blend"
cache = shot / "Cache/v019/opening-preview"
cache.mkdir(parents=True, exist_ok=True)
scene = bpy.context.scene
first, rejoin = 24, 135
width, height = 800, 450
marks = (25, 49, 56, 66, 77, 93, 112, 134)
casing_name = "Scene 6 | Cutaway steel casing"
reference = shot.parent / "S04/Scenes/S04_clear_gap_first_glitch_v076.blend"
steel_name = "Matte steel section - reaction readability proposal"


swipe_keys = ((1, -1.40), (48, -1.40), (49, -1.202), (54, -1.02),
              (65, -.30), (77, .79), (85, 1.43), (134, 1.43), (135, 100.0))


def reveal_control():
    origin = bpy.data.objects.new("S06 | Measurement axis reference", None)
    scene.collection.objects.link(origin)
    origin.empty_display_size = .025
    tree = bpy.data.node_groups.new("S06 | Axial measurement reveal", "ShaderNodeTree")
    tree.interface.new_socket(name="Height", in_out="INPUT", socket_type="NodeSocketFloat")
    tree.interface.new_socket(name="Visible", in_out="OUTPUT", socket_type="NodeSocketFloat")
    pos = tree.nodes.new("ShaderNodeTexCoord")
    pos.object = origin
    axis = tree.nodes.new("ShaderNodeSeparateXYZ")
    head = tree.nodes.new("NodeGroupInput")
    delta = tree.nodes.new("ShaderNodeMath")
    delta.operation = "SUBTRACT"
    ramp = tree.nodes.new("ShaderNodeMath")
    ramp.operation = "MULTIPLY"
    ramp.use_clamp = True
    ramp.inputs[1].default_value = 1 / .13
    out = tree.nodes.new("NodeGroupOutput")
    tree.links.new(pos.outputs["Object"], axis.inputs[0])
    tree.links.new(head.outputs["Height"], delta.inputs[0])
    tree.links.new(axis.outputs["Z"], delta.inputs[1])
    tree.links.new(delta.outputs[0], ramp.inputs[0])
    tree.links.new(ramp.outputs[0], out.inputs["Visible"])
    for idx, node in enumerate((pos, axis, head, delta, ramp, out)):
        node.location.x = idx * 180
    return tree


def show_from(obj, frame):
    for prop in ("hide_render", "hide_viewport"):
        for when, hidden in ((1, True), (frame, False)):
            setattr(obj, prop, hidden)
            obj.keyframe_insert(prop, frame=when)


def opacity_layer(material, label):
    tree = material.node_tree
    out = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
    socket = out.inputs["Surface"]
    previous, = socket.links
    shader = previous.from_socket
    position = out.location.copy()
    out.location.x += 460
    transparent = tree.nodes.new("ShaderNodeBsdfTransparent")
    transparent.location = (position.x, position.y + 150)
    mix = tree.nodes.new("ShaderNodeMixShader")
    mix.label = label
    mix.location = (position.x + 230, position.y)
    tree.links.new(transparent.outputs[0], mix.inputs[1])
    tree.links.new(shader, mix.inputs[2])
    tree.links.new(mix.outputs[0], socket)
    return tree, mix


def key_fade(material, label, stops):
    _, mix = opacity_layer(material, label)
    factor = mix.inputs[0]
    for frame, amount in stops:
        factor.default_value = amount
        factor.keyframe_insert("default_value", frame=frame)


def side_rail(template, material, angle, name):
    spline = template.data.splines[0]
    rotation = Matrix.Rotation(radians(angle), 3, "Z")
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = .00105
    curve.bevel_resolution = 1
    poly = curve.splines.new("POLY")
    poly.points.add(len(spline.points) - 1)
    for point, original in zip(poly.points, spline.points):
        v = rotation @ original.co.xyz
        v.x *= 1.012
        v.y *= 1.012
        point.co = (*v, 1)
    curve.materials.append(material)
    obj = bpy.data.objects.new(name, curve)
    template.users_collection[0].objects.link(obj)
    return obj


def casing(material):
    inner, outer = .196, .2069
    axial = (.035, 1.48)
    angle0, angle1, count = radians(-17), radians(197), 108
    points = []
    faces = []
    bevel = .001
    profile = [(inner, axial[0]), (inner, axial[1]), (outer, axial[1]), (outer, axial[0])]
    stride = count + 1
    for radius, z in profile:
        for idx in range(stride):
            angle = angle0 + (angle1 - angle0) * idx / count
            points.append((radius*cos(angle), radius*sin(angle), z))
    for idx in range(4):
        link = (idx + 1) % 4
        for step in range(count):
            faces.append((idx*stride+step, idx*stride+step+1, link*stride+step+1, link*stride+step))
    for index in (0, count):
        cap = tuple(i*stride+index for i in range(4))
        faces.append(cap if index else cap[::-1])
    mesh = bpy.data.meshes.new(casing_name)
    mesh.from_pydata(points, [], [face[::-1] for face in faces])
    mesh.update()
    for poly in mesh.polygons:
        poly.use_smooth = poly.index < 4*count and poly.index // count in (0, 2)
    obj = bpy.data.objects.new(casing_name, mesh)
    scene.collection.objects.link(obj)
    obj.data.materials.append(material)
    modifier = obj.modifiers.new("Soft machined lip", "BEVEL")
    modifier.width = bevel
    modifier.segments = 2
    return obj


if "--finalize-swipe" in sys.argv:
    assert source == target
    for material in bpy.data.materials:
        if not material.node_tree:
            continue
        for node in material.node_tree.nodes:
            if node.type == "GROUP" and node.node_tree and node.node_tree.name == "S06 | Axial measurement reveal":
                for frame, height_value in swipe_keys[-2:]:
                    node.inputs["Height"].default_value = height_value
                    node.inputs["Height"].keyframe_insert("default_value", frame=frame)
    scene.frame_set(25)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_mainfile()
    note = shot / "Notes/v019-wrap-and-casing.json"
    check = json.loads(note.read_text())
    check["native_sha256"] = sha256(target.read_bytes()).hexdigest()
    check["swipe_fully_bypassed_from"] = 135
    note.write_text(json.dumps(check, indent=2))
    raise SystemExit(0)

if source != target:
    assert source.name == "S06_quick_opening_glide_v018.blend" and (not target.exists() or "--refresh-preview" in sys.argv)
    original_hash = sha256(source.read_bytes()).hexdigest()
    expected_hash = json.loads((shot / "Notes/v018-opening-pace.json").read_text())["native_sha256"]
    assert original_hash == expected_hash
    front = reveal_control()
    assets = ("A guide color", "A seam", "A | indexed reconstruction samples material",
              "A | reconstructed wall beginning to open material")
    for name in assets:
        material = bpy.data.materials[name]
        tree, mix = opacity_layer(material, "Bottom-up opening swipe")
        gate = tree.nodes.new("ShaderNodeGroup")
        gate.node_tree = front
        gate.location = (mix.location.x - 190, mix.location.y + 320)
        tree.links.new(gate.outputs["Visible"], mix.inputs[0])
        for frame, height_value in swipe_keys:
            gate.inputs["Height"].default_value = height_value
            gate.inputs["Height"].keyframe_insert("default_value", frame=frame)
    for obj in scene.objects:
        if obj.name.startswith(("A depth contour", "A visible end contour")):
            spline_z = obj.data.splines[0].points[0].co.z
            # Stagger the rings by their axial station, independently of shader evaluation.
            frame = 50 + round(33 * (spline_z + 1.2) / 2.4)
            show_from(obj, frame)
        elif obj.name.startswith(("A length contour", "A opening edge", "A | indexed reconstruction",
                                  "A | reconstructed wall")):
            show_from(obj, 50)

    scene.frame_set(49)
    rail_material = bpy.data.materials["A guide color"].copy()
    rail_material.name = "S06 | Visible longitudinal contours"
    key_fade(rail_material, "Hand off to existing unwrap contours", ((49, 1), (77, 1), (93, 0)))
    a = side_rail(scene.objects["A length contour.006"], rail_material, 16,
                  "A | upper-side longitudinal rail")
    b = side_rail(scene.objects["A length contour.001"], rail_material, -23,
                  "A | lower-side longitudinal rail")
    with bpy.data.libraries.load(str(reference), link=False) as (available, loaded):
        assert steel_name in available.materials
        loaded.materials = [steel_name]
    steel, = loaded.materials
    steel.name = "S06 | Steel section from Scene 4"
    steel.surface_render_method = "DITHERED"
    key_fade(steel, "Release with physical context", ((1, 1), (89, 1), (134, 0)))
    casing_obj = casing(steel)
    for obj in (a, b):
        show_from(obj, 50)
    for obj, end in ((a, 93), (b, 93), (casing_obj, 134)):
        for frame, hidden in (((1, False), (end, True)) if obj == casing_obj else ((end, True),)):
            obj.hide_render = hidden
            obj.hide_viewport = hidden
            obj.keyframe_insert("hide_render", frame=frame)
            obj.keyframe_insert("hide_viewport", frame=frame)

    scene.frame_set(25)
    scene.render.filepath = "//../Cache/v019/opening-preview/S06_"
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(target), relative_remap=False, compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target), use_scripts=False)
    scene = bpy.context.scene
    check = next(n for n in bpy.data.materials["A guide color"].node_tree.nodes
                 if n.type == "GROUP" and n.node_tree.name == "S06 | Axial measurement reveal")
    for frame, limit in ((25, -1.4), (49, -1.202), (65, -.3), (85, 1.43)):
        scene.frame_set(frame)
        assert abs(check.inputs["Height"].default_value - limit) < 1e-5
        rings = [o for o in scene.objects if o.name.startswith("A depth contour") and not o.hide_render]
        if frame <= 49:
            assert not rings
        if frame == 65:
            assert 8 < len(rings) < 16
        if frame == 85:
            assert len(rings) == 24
    scene.frame_set(134)
    assert scene.objects[casing_name].hide_render
    (shot / "Notes/v019-wrap-and-casing.json").write_text(json.dumps({
        "source": source.name, "source_sha256": original_hash,
        "native": target.name, "native_sha256": sha256(target.read_bytes()).hexdigest(),
        "edit_in": 25, "swipe_start": 49, "swipe_complete": 85, "swipe_fully_bypassed_from": 135,
        "casing_source_material": steel_name, "casing_hidden_at": 134,
        "casing_axial_extent_m": [.035, 1.48],
        "edited_objects_are_shot_local": True,
    }, indent=2))

assert (scene.frame_start, scene.frame_end, scene.render.fps) == (1, 288, 24)
assert all(Path(bpy.path.abspath(lib.filepath)).is_file() for lib in bpy.data.libraries)
scene.render.resolution_x, scene.render.resolution_y = width, height
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
timings = cache / "timings.json"
state = json.loads(timings.read_text()) if timings.exists() else {"seconds": {}}


def render(frame, prefix):
    scene.frame_set(frame)
    scene.render.filepath = str(cache / f"{prefix}_{frame:04}.png")
    for _ in range(3):
        started = perf_counter()
        bpy.ops.render.render(write_still=True)
        elapsed = perf_counter() - started
        if elapsed < 5:
            return elapsed
    raise RuntimeError(f"Frame {frame} exceeded the five-second limit")


def checkpoint():
    pending = timings.with_suffix(".tmp")
    pending.write_text(json.dumps(state, indent=2))
    pending.replace(timings)


assert not scene.compositing_node_group
assert not scene.sequence_editor or not scene.sequence_editor.strips
scene.render.use_sequencer = False
scene.render.use_compositing = False
scene.eevee.shadow_pool_size = "256"
scene.render.resolution_percentage = state.get("percentage", 66)
scene.eevee.taa_render_samples = state.get("samples", 4)
scene.frame_set(97)
bpy.ops.render.render()
if "samples" not in state:
    for percentage, samples in ((55, 2), (50, 2)):
        scene.render.resolution_percentage = percentage
        scene.eevee.taa_render_samples = samples
        benchmark = {}
        for frame in marks:
            try:
                benchmark[frame] = render(frame, "benchmark")
                if benchmark[frame] >= 4.95:
                    break
            except RuntimeError:
                break
        print("PULLBACK TEST", percentage, samples, benchmark, flush=True)
        if len(benchmark) == len(marks) and max(benchmark.values()) < 4.95:
            state.update(samples=samples, percentage=percentage, benchmarks=benchmark)
            for frame, seconds in benchmark.items():
                (cache / f"benchmark_{frame:04}.png").replace(cache / f"S06_{frame:04}.png")
                state["seconds"][str(frame)] = seconds
            checkpoint()
            break
    else:
        raise RuntimeError("No responsive review profile met the render limit")

if "--checks-only" in sys.argv:
    raise SystemExit(0)

for frame in range(first + 1, rejoin):
    name = str(frame)
    if name not in state["seconds"] or not (cache / f"S06_{frame:04}.png").is_file():
        state["seconds"][name] = render(frame, "S06")
        checkpoint()
print("PULLBACK COMPLETE", len(state["seconds"]), flush=True)
