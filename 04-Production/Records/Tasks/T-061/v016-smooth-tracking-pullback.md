# Scene 6 v016 smooth tracking and pullback

Radzi reported a wobble in the v015 camera move and asked for a continuous track from the upper side of the tool into a centered pullback. V016 starts from the v014 edit framing at native frame 25. The look remains close while the view tracks along the tool. Two fixed points on the tool axis guide a single eased move to center. The axis stays centered through the pullback, then the camera framing blends into the existing reconstruction and unwrap.

The previous v015 corrections followed the changing bounds of the reconstruction. V016 uses the fixed axis and one gradual focal-length change across the pullback. On reopen the subject midpoint advanced monotonically to the center, then held there from native frames 74–124. The projected length decreased continuously through that interval. Camera translation and rotation match v014 across all 288 frames. The measurement reveal keeps its 1.00-second source start, and all optics rejoin v014 at frame 146. All six Blender libraries resolve.

- [11-second edit cut](../../../Shots/S06/Previews/S06_smooth_tracking_pullback_v016_edit-cut.mp4)
- [Editable v016 scene](../../../Shots/S06/Scenes/S06_smooth_tracking_pullback_v016.blend)
- [Motion verification](../../../Shots/S06/Notes/v016-smooth-pullback.json)
- [Decode and render verification](../../../Shots/S06/Notes/v016-edit-cut-verification.json)

The review has 120 new render frames, scaled to the existing 800 × 450 preview format to meet the per-frame budget. It reuses 144 frames from v014, including the first frame and the ending. The editable and rendered assets stay local for owner review.
