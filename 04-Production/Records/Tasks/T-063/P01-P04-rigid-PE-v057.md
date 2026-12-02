# P01/P04 rigid casing pulse-echo preview

Radzi rejected the flex in v056. This review candidate starts from v055 and uses the original steel and P06 meshes. At each send-head arrival a soft highlight crosses the thickness at the pulse station and returns. The steel brightens along that short path, while weaker illumination falls off into the immediately adjacent cement or fluid at each outer-wall arrival. The visual envelope and transit are common through the first outward pass. Subsequent intensity decays with an illustrative 5.4-frame time constant behind cement and 10.5 frames behind fluid. These artistic timings make the ultrasonic event legible at teaser speed.

[Motion preview](../../../Shots/S04/Previews/S04_P01_P04_rigid_PE_v057.mp4) · [Editable scene](../../../Shots/S04/Scenes/S04_P01_P04_rigid_PE_v057.blend) · [Build and render script](../../../Shots/S04/Scripts/p01_p04_rigid_pe_v057.py)

The shot uses additive shading on the original steel and backing materials. The formation has no response shader. Both legacy acquisition tiles and casing-response graphics were excluded. No full-scene integration or other revision was requested.

Reopened the scene, checked local library paths and compared all 188 preview frames with v055. Camera matrix, lens and shifts, plus evaluated vertex positions and transforms for the two waveforms, sensor face, steel, channel and cement shoulder matched. The preview covers scene frames 61–248 at 960 × 540 and 24 fps. Per-frame render timings are in the local shot cache under P01-P04-v057. Media and editable native are local. Awaiting Radzi’s review.
