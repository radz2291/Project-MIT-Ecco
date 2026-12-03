# Scene 6 v020 measured casing-fit still

Radzi requested a still review of the partial casing fit before rendering motion. The v019 ground radius was approximately 156.3 mm and intersected the 206.9 mm outer casing radius. V020 adopts the nominal circles measured on the actual Scene 4 v076 steel mesh, with a 317.88 mm inner diameter and 339.725 mm outer diameter. The steel is limited to the upper section between z 0.035 m and 1.198 m. A shot-local geometry modifier opens the affected ground bore to a 340.90 mm seat and keeps the shared source referenced.

Reopening v020 resolved all six libraries. The evaluated casing and ground meshes had no intersections. Across 259 sampled section rays, the radial steel-to-rock clearance ranged from 0.57 to 0.61 mm. These are Blender model dimensions. Timing, camera and measurement animation are inherited from v019.

- [Casing placement still at native frame 48](../../../Shots/S06/Previews/S06_fitted_casing_v020.png)
- [Editable still-review scene](../../../Shots/S06/Scenes/S06_fitted_casing_v020.blend)
- [Native fit and timing evidence](../../../Shots/S06/Notes/v020-casing-fit.json)

The 960 × 540 still rendered in 1.90 seconds, just before the measurement wrap. This is a local still review. The prior animation preview remains v019.
