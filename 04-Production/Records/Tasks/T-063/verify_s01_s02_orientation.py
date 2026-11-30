"""Compare installed mounting candidate against the released S01-S02 acquisition."""
import hashlib
import json
import sys
from array import array
from pathlib import Path

import bpy
from mathutils import Vector

root = Path.cwd()
shot = root / '04-Production/Shots/S01-S02'
source = shot / 'Scenes/S01-S02_production_v027_clean.blend'
candidate = shot / 'Scenes/S01-S02_orientation_ecco063_v028.blend'
output = root / '04-Production/Records/Tasks/T-063/s01-s02-orientation-verification.json'
waveform_scripts = root / '04-Production/Shared/Assets/Effects/Waveform/Scripts'
sys.path.insert(0, str(waveform_scripts))
from pulse_asset_api import arrival_readouts, get_input

starts = (300,360,420,480,540,600)
visual_frames = [1,238,240,283,295,305,313,322,333,360,420,480,520,540,600,640,660,670,720,756]
motion_frames = list(range(237,289))
cap_name = 'TEMP | Imaging port 2 | removable acoustic cap'


def mesh_history(obj):
    data = obj.data
    xyz = array('f',[0]) * (3 * len(data.vertices))
    data.vertices.foreach_get('co',xyz)
    material_indexes = array('i',[0]) * len(data.polygons)
    data.polygons.foreach_get('material_index',material_indexes)
    attrs = {}
    for attr in data.attributes:
        if attr.name.startswith('ecco_') and attr.data_type == 'FLOAT':
            vals = array('f',[0.0]) * len(attr.data)
            attr.data.foreach_get('value',vals)
            attrs[attr.name] = hashlib.sha256(vals.tobytes()).hexdigest()
    return {
        'vertex_count': len(data.vertices),
        'polygon_count': len(data.polygons),
        'coordinate_hash': hashlib.sha256(xyz.tobytes()).hexdigest(),
        'material_index_hash': hashlib.sha256(material_indexes.tobytes()).hexdigest(),
        'attributes':attrs,
        'modifiers': [(m.name,m.node_group.name if m.type=='NODES' else m.type) for m in obj.modifiers],
    }


def as_plain(v):
    if isinstance(v, bpy.types.ID):
        return v.name
    if hasattr(v, '__len__') and not isinstance(v,str):
        return list(v)
    return v


def capture(path):
    bpy.ops.wm.open_mainfile(filepath=str(path), use_scripts=False)
    scene = bpy.context.scene
    assembly = scene.objects['BHA sequence assembly']
    wall = scene.objects['ONE WALL - old history and current cells share topology']
    result = {
        'frame_range': (scene.frame_start,scene.frame_end),
        'fps': scene.render.fps,
        'wall':mesh_history(wall),
        'camera':[],
        'contact_cues':[],
        'wall_materials':[],
        'motion':[],
        'events':[],
    }
    for f in visual_frames:
        scene.frame_set(f)
        result['camera'].append((f, tuple(tuple(r) for r in scene.camera.matrix_world),scene.camera.data.lens))
        result['wall_materials'].append((f,[(m.name,tuple(m.diffuse_color)) for m in wall.data.materials]))
        result['contact_cues'].append((f, [
            (o.name,tuple(tuple(r) for r in o.matrix_world),o.hide_render)
            for o in scene.objects if o.name.startswith('Contact patch event ')
        ]))
    for f in motion_frames:
        scene.frame_set(f)
        result['motion'].append((f,assembly.matrix_world.translation.z))
    for i,f in enumerate(starts,1):
        scene.frame_set(f)
        event = scene.objects[f'WF sequence event {i}']
        mod = event.modifiers[0]
        controls = {}
        for item in mod.node_group.interface.items_tree:
            if getattr(item,'in_out',None)=='INPUT' and item.socket_type!='NodeSocketGeometry':
                controls[item.name]=as_plain(get_input(mod,item.name))
        for inst in bpy.context.evaluated_depsgraph_get().object_instances:
            if not inst.is_instance or not inst.parent or inst.parent.original != assembly:
                continue
            cap = inst.object
            if cap.name == cap_name:
                face_z = max(v.co.z for v in cap.data.vertices)
                cap_center = inst.matrix_world @ Vector((0,0,face_z))
                break
        else:
            raise RuntimeError('missing pressure cap in camera acquisition')
        result['events'].append({
            'frame':f,'controls':controls,'readouts':arrival_readouts(event),
            'gap_between_field_origin_and_cap_m':(cap_center-event.matrix_world.translation).length,
        })
    return result

before, after = capture(source), capture(candidate)
for key in ('frame_range','fps','wall','camera','contact_cues','wall_materials'):
    assert before[key] == after[key], key
for old,new in zip(before['events'],after['events']):
    assert old['frame']==new['frame'] and old['controls']==new['controls']
    assert old['readouts']==new['readouts']
    assert new['gap_between_field_origin_and_cap_m']<.00015, new
offsets = [(f, z1-z0) for (f,z0),(_,z1) in zip(before['motion'],after['motion'])]
steps = [(f1,x1-x0) for (f0,x0),(f1,x1) in zip(offsets,offsets[1:])]
assert all(step>=-.0001 for _,step in steps)
assert all(abs(value)<.0001 for f,value in offsets if f <= 241)
assert all(abs(value-.94)<.00015 for f,value in offsets if f >= 283)
assert max(d for _,d in steps) < .034
assert max(d for f,d in steps if f in (242,283)) < .002
result = {
    'source':str(source.relative_to(root)),
    'candidate':str(candidate.relative_to(root)),
    'frames':after['frame_range'],
    'fps':after['fps'],
    'timeline_scene_cut_frames':{'S01':[1,238],'S02':[240,670]},
    'checked_camera_contact_material_frames':visual_frames,
    'camera_contact_cues_and_wall_materials_match':True,
    'wall_measurement_history_matches':after['wall'],
    'tool_lift':{'sample_frames':motion_frames,'measured_offsets':offsets,
                 'max_speed_m_per_s':max(d for _,d in steps)*after['fps'],
                 'first_last_step_m':[d for f,d in steps if f in (242,283)]},
    'six_events_match_control_and_handoff_timing':True,
    'events': [{'frame':e['frame'],'landmarks':e['readouts'],
                'gap_between_origin_and_real_cap_m':e['gap_between_field_origin_and_cap_m']} for e in after['events']],
}
output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
print('S01–S02 history and ramp verified:',output,flush=True)
