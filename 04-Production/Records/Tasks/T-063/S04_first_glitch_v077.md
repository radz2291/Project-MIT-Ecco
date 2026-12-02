# Scene 4 v077 first-glitch review

Radzi flagged the missing two-beat quality of the first glitch and asked for a check of the actual v067 project. Both v067 and the v076 baseline reopened. V067 uses per-tile constant visibility gates tied to driven opacity. Tile coverage peaks at frame 82, drops, and briefly builds again around frame 87. The v076 revision sampled, interpolated and stretched these values inside a single common visibility window. This reduced the separation between the beats.

V077 restores the original object visibility keys, including the fractional frame positions, for the 96 tiles, 24 casing bands and 24 thickness strips in the cement-backed hit. It restores the original opacity drivers and uses the v070 tile contrast gain of 2.55 with the existing cyan and grazing light. Reopening v077 verified the undistorted v067 opacity samples before gain at every frame for all 144 objects, for 62,208 comparisons, as well as the resolving linked Blender libraries. The second hit, sensor, waveform, wear geometry and approved clean internal gap are inherited from v076. The original response timing affects frames 82–99. The preview rerenders frames 80–105 and reuses the other 406 v076 frames.

- [Scene 4 full review MP4](../../../Shots/S04/Previews/S04_original_first_glitch_v077.mp4)
- [Editable review native](../../../Shots/S04/Scenes/S04_original_first_glitch_v077.blend)
- [Render timings](../../../Shots/S04/Cache/Original_first_glitch_v077/render-times.json)

Both review assets remain local. V076 remains the approved baseline while v077 is in owner review.
The final 960 × 540 review decoded all 432 frames at 24 fps with consecutive timestamps. Peak accepted render time was 2.97 seconds. MP4 SHA-256 is `832945df529b006c79a4f9b7e57060a3860b4a42312b01b976789b42b7ba1db9`.
