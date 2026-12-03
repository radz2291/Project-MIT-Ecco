# Scene 6 v030 720p preview

The 11-second owner edit is encoded at 1280 × 720 and 24 fps. The full render uses the approved v030 timing and actual report. The opening through native frame 144 is scaled from the verified 576 × 324 frame sequence. Native frames 145–288, from the unwrap through the laptop hold, are newly rendered at 1280 × 720.

Repeated native benchmarks missed the five-second budget on the early well frames. A smaller shadow pool passed one timing run but exhausted its shadow buffer. The laptop section was rendered natively with the larger buffer after a separate benchmark.

- [720p local preview](../../../Shots/S06/Previews/S06_earlier_laptop_reveal_v030_720p.mp4)
- [Editable Scene 6](../../../Shots/S06/Scenes/S06_earlier_laptop_reveal_v030.blend)
- [Render and decode verification](../../../Shots/S06/Notes/v030-720p-verification.json)

The preview contains the supplied field report and remains local. Off-machine backup is unverified.

The encoded MP4 decoded all 264 frames at 1280 × 720 and 24 fps. Fourteen decoded frames were inspected, including consecutive frames around the source-resolution handoff. The 144 native frames took 190.22 seconds of accepted render time, with a 4.58-second maximum.
