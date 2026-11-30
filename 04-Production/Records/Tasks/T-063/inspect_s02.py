import bpy,json,sys
from pathlib import Path
from mathutils import Vector
R=Path('C:/Users/RZ1/Desktop/RZ/261013-MIT-Ecco')
sys.path.insert(0,str(R/'04-Production/Shared/Assets/Effects/Waveform/Scripts'))
from pulse_asset_api import get_input
s=bpy.context.scene
s.frame_set(306)
out={'file':bpy.data.filepath,'engine':s.render.engine,'size':[s.render.resolution_x,s.render.resolution_y],'camera':s.camera.name,'caps':[],'controls':[],'objects':[]}
for i in bpy.context.evaluated_depsgraph_get().object_instances:
 if 'Imaging port' in i.object.name:
  o=i.object
  out['caps'].append({'name':o.name,'matrix':[list(r) for r in i.matrix_world],'vertices':len(o.data.vertices),'bounds':[list(v) for v in o.bound_box],'materials':[m.name for m in o.data.materials]})
for o in s.objects:
 if o.name.startswith(('WF sequence event','Contact patch')):
  out['objects'].append({'name':o.name,'loc':list(o.location),'hide':o.hide_render})
  if o.name=='WF sequence event 1':
   for x in o.modifiers[0].node_group.interface.items_tree:
    if getattr(x,'in_out','')=='INPUT':
     try:
      v=get_input(o.modifiers[0],x.name)
      out['controls'].append([x.name, list(v) if hasattr(v,'__len__') and not isinstance(v,str) else v.name if isinstance(v,bpy.types.ID) else v])
     except:pass
out['libs']=[l.filepath for l in bpy.data.libraries]
out['camera_matrix']=[list(r) for r in s.camera.matrix_world]
out['camera_lens']=s.camera.data.lens
out['contacts']=[(o.name,list(o.location)) for o in s.objects if o.name.startswith('Contact patch')]
(R/'04-Production/Records/Tasks/T-063/S02_inspection.json').write_text(json.dumps(out,indent=2))
print('INSPECTED')

