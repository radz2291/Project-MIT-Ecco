# S05 v041 · Offset the trails in time

**Owner approved on 1 December 2026.** [Approval record](v041-owner-approval_2026-12-01.md).

Radzi rejected the v040 trail taper and asked for timing offsets. v041 starts from v039, which contains the preceding rock motion fixes and the full-length trails.

| Marked moment | Trail timing relative to v039 |
|---|---:|
| 3.6 s, lower pad | Delay the nearby trail 12 frames (0.50 s). |
| 8.6 s, twisted pad | Advance the pair of trails 3 frames (0.125 s). |
| 16.0 s, pullback | Delay the overlapping trail 17 frames (0.71 s). |

The four trails retain their original animated shapes and opacity. Their timing follows the current tool angle so they stay clear of the rotating steel. Rock paths and the 18-second camera timing carry through from v039. Projected bounds and spatial checks show separation around the three marked moments. Mesh checks cover the full shot for the shifted trails.

- [Full 18-second motion review](../Previews/S05_offset-trails_v041.mp4)
- [Original and offset timing at the three marks](../Previews/S05_trail-timing-comparison_v041.jpg)
- [Editable v041 scene](../Scenes/S05_offset-trails_v041.blend)
- [Timing and clearance checks](v041-offset-trails.json) · [Render and playback checks](v041-offset-trails-preview.json)

The native scene reopened with its relative libraries resolved. The native file and MP4 are local. Off-machine backup status is unverified.
