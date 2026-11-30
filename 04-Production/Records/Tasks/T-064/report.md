# ECCO-064 — Shared downhole adapter taper

Work ticket `835dd9ab-cd00-4f81-a4d0-b48946237b38`. Radzi authorized a clean machined taper and one still after reviewing the ECCO-063 orientation proof. Baseline commit `389240785bd9e9745cf293b63cfa7d49bf008e19`.

The shared v010 BHA uses `BHA_core_satin_v003_tapered-adapter.blend` in `Shared/Assets/Hardware/BHA/Dependencies/`. The outer profile blends from the measured ECCO end to the existing collar diameter across the original 120 mm model span. The previous mounting, bit and collar placement remain as before. This is a film exterior based on existing Blender geometry. The ECCO thread and joining dimensions remain unverified.

| Scene | Verified candidate and camera check |
| --- | --- |
| S01 and S02 | `Shots/S01-S02/Scenes/S01-S02_tapered-adapter_v029.blend`. S01 f238 and S02 f670 show the taper. Camera checks also cover the early S02 approach. |
| S04 | `Shots/S04/Scenes/S04_tapered-adapter_v047.blend`. The transparent technical view uses the linked shared mesh and conforming edge curves. Checked f380. |
| S05 | `Shots/S05/Scenes/S05_tapered-adapter_v031.blend`. The adapter is partly cropped at the lower-right edge of the opening. Checked f3 and verified 99 sampled relevant effect meshes against the taper with no intersections. |

All saved candidates reopened and their relative library paths resolved. Sampled camera and component transforms matched their source scenes. Reviewed renders for the three secondary views took 1.93 s, 1.17 s and 0.68 s. Only the S01 detail crop is retained for owner review. The crop uses the original film camera at f238 (`01:00:09:21`) and took 1.16 s at a 2880 × 1620 frame setting. [Proof still](ECCO-064_tapered-adapter.png) · [Native checks](adapter-verification.json) · [Still checks](adapter-still-verification.json).

The Blender files remain local and off-machine backup is unverified. Timeline 1 and the preceding production candidates were not edited. No sequence render was produced.
