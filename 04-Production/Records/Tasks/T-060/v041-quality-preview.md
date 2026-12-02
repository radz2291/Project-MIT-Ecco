# Scene 5 v041 higher-quality full preview

Radzi requested a cleaner complete preview of Scene 5. The source is the approved `Scenes/S05_offset-trails_v041.blend` under `04-Production/Shots/S05/`. The Blender file was reopened read-only and its SHA-256 matched its recorded approval. The camera, timing, lights, geometry, shared links and hydraulic animation are inherited directly from that file. All 432 frames are freshly rendered.

The accepted profile is 1280 × 720 at 24 fps, with six EEVEE Vulkan render samples and 16-pixel volumetric tiles. Higher-sample 1080p and 900p tests exceeded five seconds on the opening frame. The selected profile passed all seven representative frames with a 3.11-second peak. Ray tracing and compositing remain disabled as on the approved preview. Encoding uses H.264, yuv420p, CRF 15 and no audio. Sample comparison showed cleaner steel edges and amber trail detail than the old 960 × 540 four-sample version.

- [Full 18-second picture preview](../../../Shots/S05/Previews/S05_offset-trails_v041_quality-preview.mp4)
- [Approved editable source](../../../Shots/S05/Scenes/S05_offset-trails_v041.blend)
- [Render script](../../../Shots/S05/Scripts/render_v041_quality_preview.py)

The new MP4 is a separate local review export. The approved source and the previous approved MP4 remain available. Off-machine media backup is unverified.

All 432 encoded images decoded distinctly, with consecutive picture timestamps. Accepted frames peaked at 4.94 seconds. One over-budget attempt on frame 312 was retried successfully. [Decode and timing verification](../../../Shots/S05/Notes/v041-quality-preview.json).
