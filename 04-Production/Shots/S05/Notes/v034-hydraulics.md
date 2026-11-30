# S05 v034 · Hydraulic animation restoration

30 November 2026. Radzi requested this production revision on `S05_straight-sub_v033.blend` after the corrected ECCO orientation and straight lower fitting arrived in the shot. The source for the hydraulic motion is the approved Section 5 previs as carried into v033.

The v033 scene contained the animation. Its main group of cuttings travelled behind the steel from the production camera, and the amber traces were faint against the current lit metal. v034 moves whole paths around the tool axis into equivalent pad passages. Each cutting group keeps its original axial timing. The main group stays together through the pad bend. One secondary fragment has a small radial detour to clear the actual steel. The wisps retain their taper and moving shape keys, with greater contrast against the production steel and a slightly lower fog density. The rock fragments retain their shapes, size and matte facets with a warmer amber finish.

The saved scene uses the v033 production camera, corrected tool mount, connected spin, environment and linked straight-sub assembly. The full native animation runs from frame 1 through 432 at 24 fps. The five-second review excerpt covers native frames 139–258. Frame 205 shows the main group and the flow bending around the swept pad.

All nine cutting tracks move uphole at every native frame step. The displayed meshes of nine cuttings and 70 wisps passed the sampled steel and bore-radius checks across all 432 frames. The check uses the current linked hardware and tests mesh overlap and exterior position at the sampled frames. The flow remains illustrative. The native scene reopened with all relative Blender libraries resolved, and ten sampled production camera and hardware states match v033.

- [Editable production v034](../Scenes/S05_straight-sub_hydraulics_v034.blend)
- [Normal-speed motion review](../Previews/S05_hydraulics_v034.mp4)
- [Frame 205](../Previews/S05_hydraulics_v034_f0205.png)
- [Native verification](v034-hydraulics.json) and [playback verification](v034-hydraulics-preview.json)

The Blender scene and video are stored locally. Off-machine backup status is unverified.

## Full sequence review

The six matched frames from the approved v020 previs and v034 production show the same progression through the three beats. The production wireframe borehole and corrected tool orientation change the surfaces in view and the way the amber flow reads against the surroundings.

| Time | What to look for |
|---|---|
| 0–5 s | A starts wide, then follows incoming amber flow and cuttings up the lower assembly. |
| 5–12 s | B settles on the twisted pad. A group of three cuttings stays together as the flow bends past the pad and continues upward. |
| 12–18 s | C follows the outgoing flow, then widens to show the working body. Individual cuttings become smaller as the shot widens. |

[Full 18-second preview](../Previews/S05_hydraulics_v034_full.mp4) · [Matched previs and production frames](../Previews/S05_v020-v034_three-beat-comparison.jpg) · [Full render and decode verification](v034-hydraulics-full-preview.json)
