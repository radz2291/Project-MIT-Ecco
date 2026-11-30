import bpy,json,hashlib,sys
from pathlib import Path
R=Path('C:/Users/RZ1/Desktop/RZ/261013-MIT-Ecco')
P=R/'04-Production/Shots/S02/ECCO-063_Cap-Exchange-Proof_v001'
sys.path.insert(0,str(R/'04-Production/Shared/Assets/Effects/Waveform/Scripts'))
from pulse_asset_api import arrival_readouts
def snap():
 s=bpy.context.scene;rows=[]
 for f in [300,305,306,313,318,322,327,328,333,340,349,354]:
  s.frame_set(f)
  dg=bpy.context.evaluated_depsgraph_get()
  caps=[]
  for i in dg.object_instances:
   if 'Imaging port 2' in i.object.name:
    o=i.object;cap=o.data
    caps.append({'name':o.name,'vertices':len(cap.vertices),'z_extent':[min(v.co.z for v in cap.vertices),max(v.co.z for v in cap.vertices)],'transform':[list(r) for r in i.matrix_world]})
  contact=bpy.data.objects['Contact patch event 1']
  w=bpy.data.objects['ONE WALL - old history and current cells share topology']
  faces=json.loads((R/'04-Production/Shots/S01-S02/Notes/approved_v016_integration.json').read_text())['events'][0]['faces']
  mats=[w.data.materials[w.data.polygons[i].material_index] for i in faces]
  rows.append({'frame':f,'camera':[list(r) for r in s.camera.matrix_world],'lens':s.camera.data.lens,'hardware':[list(r) for r in bpy.data.objects['BHA sequence assembly'].matrix_world],'caps':caps,'wall_receipt':sorted(set(w.data.attributes['ecco_receipt_frame'].data[i].value for i in faces)),'sector_colors':sorted(set(tuple(m.diffuse_color) for m in mats)),'contact_scale':list(contact.scale),'contact_visible':not contact.hide_render,'contact_location':list(contact.location),'readouts':arrival_readouts(bpy.data.objects['WF sequence event 1'])})
 return rows
proof=snap()
bpy.ops.wm.open_mainfile(filepath=str(R/'04-Production/Shots/S01-S02/Scenes/S01-S02_production_v027_clean.blend'),use_scripts=False)
base=snap()
for a,b in zip(proof,base):
 for key in ['camera','lens','hardware','wall_receipt','sector_colors','contact_scale','contact_visible','contact_location','readouts']:
  assert a[key]==b[key],(a['frame'],key)
 assert a['caps'][0]['transform']==b['caps'][0]['transform']
assert max(x['caps'][0]['z_extent'][1] for x in proof)>.0039
result={'camera_hardware_contact_sector_waveform_match_baseline_at_frames':[x['frame'] for x in proof],'proof':proof,'baseline':base,'masters_sha256':{l.filepath:hashlib.sha256(Path(bpy.path.abspath(l.filepath)).read_bytes()).hexdigest() for l in bpy.data.libraries if Path(bpy.path.abspath(l.filepath)).is_file()}}
(R/'04-Production/Records/Tasks/T-063/native-verification.json').write_text(json.dumps(result,indent=2))
print('NATIVE_VERIFICATION_OK')

