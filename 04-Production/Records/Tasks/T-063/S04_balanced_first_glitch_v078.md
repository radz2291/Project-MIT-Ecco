# Scene 4 v078 first-glitch opacity review

Radzi asked to make the second beat of the first, cement-backed glitch as readable as the first. The source is `S04_original_first_glitch_v077.blend`. V078 preserves the restored v067 tile visibility gates. A shot-local shader group adjusts the second beat's tile opacity only, across frames 87–91. At the two peaks the mean opacity of visible tiles is 0.631 and 0.571, compared with 0.142 for the second peak in v077. The dip at f86, the first peak at f82 and the existing fade from f92 match v077. Reopening the candidate verified resolving libraries and matched visible tile memberships for all 26 sampled frames.

The 18-second preview uses five new frames and 427 v077 frames. All 432 frames decoded at 960 × 540 and 24 fps with consecutive timestamps. Peak accepted render time was 2.68 seconds. MP4 SHA-256 is `e667fdd41cb0dedd08ac2f82ef23278701f67815b3374818602ee17d056e4175`.

- [Scene 4 v078 full preview](../../../Shots/S04/Previews/S04_balanced_first_glitch_beats_v078.mp4)
- [Scene 4 v078 editable review native](../../../Shots/S04/Scenes/S04_balanced_first_glitch_beats_v078.blend)

The video and Blender file are local. V078 is for owner review.
