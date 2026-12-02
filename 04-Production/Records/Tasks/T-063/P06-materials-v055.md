# P06 fluid and cement material review

The source for this study is the isolated P06 v053 geometry. The first material pass, v054, added matte cement grain, a soft wet reflection and an irregular fluid contact. Radzi marked the contact in the close-up and requested simpler edges. V055 uses broader shallow bends and reduces the fine edge disturbance. Both materials use a common world-space contact shader to keep the pattern fixed during the camera move.

[Latest motion preview](../../../Shots/S04/Previews/S04_P06_channel_materials_v055.mp4) · [Matched close-up](../../../Shots/S04/Previews/S04_P06_contact_closeup_v055.png) · [Editable scene](../../../Shots/S04/Scenes/S04_P06_channel_materials_v055.blend)

Native comparison to v053 confirmed the same 469 scene objects, transforms, mesh coordinates and topology at frame 290, and identical camera matrices and focal lengths across frames 241–324. The only changed material assignments were the channel and cement. The excerpt covers scene time 10–13.5 seconds at 960 × 540 and 24 fps. Both versions can be generated from v053 with the shot script. Use the --smooth script argument for v055. Media and editable scenes are local. Awaiting Radzi's review.
