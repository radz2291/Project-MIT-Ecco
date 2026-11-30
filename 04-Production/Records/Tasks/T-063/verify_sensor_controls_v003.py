import bpy
import json
import math
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root/"Shared/Assets/Effects/Waveform/Scripts"))
from pulse_asset_api import duplicate_instance, set_input
scene = bpy.context.scene
primary = bpy.data.objects["Sensor face | review"]
other = duplicate_instance(primary, scene.collection, "Temporary consumer", {"Travel radius mm":8.})
assert other.modifiers[0].node_group == primary.modifiers[0].node_group and primary.modifiers[0].node_group.library

def sample(obj,frame):
    scene.frame_set(frame)
    mesh=obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    vertices=[(math.hypot(v.co.x,v.co.y)*1000,abs(v.co.z)*1000) for v in mesh.vertices]
    active=[r for r,h in vertices if h>.05]
    return (min(active,default=0),max(active,default=0),max(h for r,h in vertices))

first=sample(primary,16)
outer=sample(primary,28)
short=sample(other,28)
assert first[1]<outer[0] and outer[1]>19 and short[1]<=8
original=sample(primary,21)
for label,value in [("Ripple width mm",12.),("Travel radius mm",20.)]:
    set_input(other.modifiers[0],label,value)
wide=sample(other,21)
assert wide[1]-wide[0]>original[1]-original[0]+2
set_input(other.modifiers[0],"Lift mm",.65)
half=sample(other,21)
assert abs(half[2]*2-wide[2])<.001
set_input(other.modifiers[0],"Flex start frame",40.)
assert sample(other,21)[2]<.001 and sample(primary,21)==original
set_input(other.modifiers[0],"Duration frames",44.)
assert abs(sample(other,62)[2]-half[2])<.001
assert sample(primary,33)[2]<.001
print("VERIFIED",json.dumps(dict(first=first,outer=outer,short=short,original=original,wide=wide,half=half)))
