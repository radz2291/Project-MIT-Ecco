# Scene 6 v025 bottom-up texture sweep

The grid starts one second into the edit and settles by native frame 89. The indexed dots and translucent reconstructed surface then sweep together from the lower end to the upper end over frames 91–114. Their soft edge follows the cylinder's original depth coordinates. The tool remains visible throughout the sweep, and the casing and surrounding ground begin their fades near the end of it.

The reconstructed tube stays closed through frame 117. Its existing opening shapes then resume together and return to their original timing at frame 192. The camera, 12-second scene length and report handoff retain their timing. All six linked libraries resolved when the new scene reopened.

- [Motion preview](../../../Shots/S06/Previews/S06_bottom_up_texture_wrap_v025_opening.mp4)
- [Editable Scene 6](../../../Shots/S06/Scenes/S06_bottom_up_texture_wrap_v025.blend)
- [Native changes and checks](../../../Shots/S06/Notes/v025-texture-sweep.json)
- [Preview render and decode checks](../../../Shots/S06/Notes/v025-preview-verification.json)

The preview uses the v024 pre-reveal frames 25–47. The next frame was rendered anew and decoded to identical pixels in both versions. The Blender file and MP4 are retained locally for owner review. Off-machine backup is unverified.

The 6.125-second preview decoded all 147 frames at 480 × 270 and 24 fps. Eight decoded frames were inspected across the grid, progressive texture sweep, closed tube and unfolding map. The slowest accepted frame took 4.92 seconds at two EEVEE samples.
