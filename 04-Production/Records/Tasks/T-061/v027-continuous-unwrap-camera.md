# Scene 6 v027 continuous unwrap camera

The previous camera released its centering correction near native frames 124–146 and accelerated into the flat-map turn. That produced a lift and a second push during the unwrap.

The camera now follows a single eased path across native frames 114–202. Its start and end match the adjacent camera positions, rotation and motion. A gradual adjustment gives the unfolding map room at its tallest point. The map's vertical midpoint stays near frame center through the handoff. All sampled bounds stay inside frame. Peak camera rotation falls from 1.96 to 1.40 degrees per frame, and peak translation drops from 131 to 82 mm per frame.

The approved v026 wrap and unwrap animation carry forward. Camera values match v026 through native frame 114 and from frame 202 onward, including the report approach. Relative libraries resolved after reopening.

- [Opening and unwrap motion preview](../../../Shots/S06/Previews/S06_continuous_unwrap_camera_v027_opening.mp4)
- [Editable Scene 6](../../../Shots/S06/Scenes/S06_continuous_unwrap_camera_v027.blend)
- [Camera and composition checks](../../../Shots/S06/Notes/v027-continuous-unwrap-camera.json)
- [Preview render and decode checks](../../../Shots/S06/Notes/v027-preview-verification.json)

The Blender file and preview are retained locally. Off-machine backup is unverified.

The 7.58-second proof decoded all 182 frames at 384 × 216 and 24 fps. It reuses 89 pre-change frames from v026. Newly rendered frame 114 matches the v026 image pixel for pixel. Eight decoded frames across the move were inspected. The slowest accepted frame took 4.60 seconds at two EEVEE samples.
