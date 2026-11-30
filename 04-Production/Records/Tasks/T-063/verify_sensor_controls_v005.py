from pathlib import Path
import sys
import bpy
root=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(root/"Shared/Assets/Effects/Waveform/Scripts"))
from pulse_asset_api import duplicate_instance,set_input,get_input
s=bpy.context.scene
a=bpy.data.objects["Sensor face | review"]
b=duplicate_instance(a,s.collection,"Temporary second shot")
m=b.modifiers[0]
assert m.node_group==a.modifiers[0].node_group and m.node_group.library
def radial(obj,frame):
    s.frame_set(frame)
    mesh=obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    return [mesh.vertices[i].co.z*1000 for i in [0]+list(range(1,len(mesh.vertices),144))]
def peaks(z):
    return [i for i in range(1,len(z)-1) if z[i]>.02 and z[i]>z[i-1] and z[i]>z[i+1]]
baseline=radial(a,28)
print("Default positive crest radii mm:",[round(i*20/110,2) for i in peaks(baseline)])
assert len(peaks(baseline))==3 and abs(baseline[-1])<.001
for key,value in [("Ring spacing mm",7.),("Visual frequency Hz",3.),("Lift mm",.36),("Ripple width mm",1.6),("Travel radius mm",8.),("Duration frames",16.),("Flex start frame",40.),("Rebound strength",0.)]:
    before=get_input(m,key)
    set_input(m,key,value)
    z=radial(b,28)
    assert max(abs(x-y) for x,y in zip(z,baseline))>.02,key
    if key=="Ring spacing mm": assert peaks(z)!=peaks(baseline)
    if key=="Lift mm": assert max(abs(x-.5*y) for x,y in zip(z,baseline))<.001
    if key=="Travel radius mm": assert max(map(abs,z[45:]))<.001
    assert radial(a,28)==baseline
    set_input(m,key,before)
assert max(map(abs,radial(a,42)))<.001
assert abs(radial(a,25)[0])<.001 and max(map(abs,radial(a,25)))>.1
def center_peaks():
    heights=[]
    for step in range(113):
        frame=10+step/8
        s.frame_set(int(frame),subframe=frame-int(frame))
        mesh=b.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        heights.append(mesh.vertices[0].co.z*1000)
    return [heights[i] for i in peaks(heights)]
h=center_peaks()
assert len(h)==3 and h[0]>h[1]>h[2],h
set_input(m,"Rebound strength",0.)
assert len(center_peaks())==1
print("Measured three center crest heights in mm",h)
print("All eight per-shot controls verified")

