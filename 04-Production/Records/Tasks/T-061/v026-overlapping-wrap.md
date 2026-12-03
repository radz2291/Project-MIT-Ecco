# Scene 6 v026 overlapping wrap

The 26 ring opacity curves match v025. The 13 lengthwise guides keep their order around the cylinder and now ease in over 23 frames each. Neighboring guides build together.

The texture and dots sweep from the lower end over frames 72–111, extending the prior 23-frame pass to 39 frames. The shared sweep has a wider fade edge and eased endpoints. The texture is already appearing as the lengthwise guides build. The tube stays closed through frame 117, then follows the v025 unwrap. The camera and physical context timing carry forward.

- [Opening motion preview](../../../Shots/S06/Previews/S06_overlapping_measurement_wrap_v026_opening.mp4)
- [Editable Scene 6](../../../Shots/S06/Scenes/S06_overlapping_measurement_wrap_v026.blend)
- [Native timing and checks](../../../Shots/S06/Notes/v026-overlapping-wrap.json)
- [Preview render and decode checks](../../../Shots/S06/Notes/v026-preview-verification.json)

All six relative libraries resolved when the Blender file reopened. The editable scene and preview are retained locally. Off-machine backup is unverified.

The 6.125-second proof decoded all 147 frames at 384 × 216 and 24 fps. Eight decoded frames were inspected from the first rings through the unwrap. All accepted frames rendered under five seconds, with a peak of 4.75 seconds.
