# Scene 2 v044 lower BHA review

Radzi authorized the shared collar fix and requested a short Scene 2 preview and one shaded comparison still. The source is the approved S01–S02 v043 at base commit `a2f5516c5d9badac4d561d4d105d4d07915ca065`.

The original downhole collar remains in the shared core as a reference. Version v006 disables it in the viewport as well as in conventional renders. This removes the coincident viewport surface under the v012 straight fitting. Reopening the master and review shot confirmed that the old collar is absent from evaluated viewport instances and that all paths resolve. At frame 696 the fitting, bit shank and ECCO housing matched v043 vertex coordinates and evaluated transforms. The review shot changes only the core library pin.

| Role | Local file under `04-Production/` |
| --- | --- |
| Shared master | `Shared/Assets/Hardware/BHA/BHA_film_v013_clear-collar.blend` |
| Shared core | `Shared/Assets/Hardware/BHA/Dependencies/BHA_core_satin_v006_clear-collar.blend` |
| Scenes 1–2 review copy | `Shots/S01-S02/Scenes/S01-S02_clear-collar_v044.blend` |
| Scene 2 motion review | `Shots/S01-S02/Previews/S02_clear-collar_review_v044.mp4` |
| Material comparison | `Shots/S01-S02/Previews/S02_clear-collar_material_v044.png` |

The motion review uses the original Scene 2 pullback and the original viewport export path. Source frames 654–725 are a three-second, 24 fps, 960 × 540 crop centered on the lower BHA. All 72 decoded frames had distinct checksums. Four representative frame timings ranged from 0.48 to 0.80 seconds. The peak accepted export was 3.79 seconds. The prior v043 showed longitudinal broken stripes at f696. The corresponding v044 frame and the sampled contact sheet show a clean fitting.

The 1280 × 720 material comparison uses the linked fitting and housing at f696, rendered with their existing satin shader under the same neutral studio lights and a review-only camera. The warmed EEVEE render took 0.77 seconds. The shaded image and MP4 remain local with the native files. Off-machine backup is unverified.

Scene 4 v076 and Scene 5 v041 are downstream consumers pinned to the prior shared core. They need the new core pin and a shot check if the Scene 2 proof is accepted. This pass is at owner review.
