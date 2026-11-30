# ECCO-066 — Straight lower fitting

Work ticket `b69d172f-90c8-4de1-b12a-f9f7ca35892e`. Radzi requested a straight fitting after reviewing ECCO-065. Baseline commit `de5d86cc3c0a03eb70d3f0008c69a065eb2d0365`.

The shared candidate uses a constant 209.55 mm model outside diameter below a small 3 mm axial bevel at the ECCO seam. It preserves the previous end planes, source ECCO geometry, collar and bit placement. This is the film exterior. Actual mating details remain unverified.

- Shared BHA `Shared/Assets/Hardware/BHA/BHA_film_v012_straight-sub.blend` links `Dependencies/BHA_core_satin_v005_straight-sub.blend`.
- S01/S02 `Shots/S01-S02/Scenes/S01-S02_straight-sub_v031.blend`.
- S04 `Shots/S04/Scenes/S04_straight-sub_v049.blend` uses the shared mesh and corresponding technical outlines.
- S05 `Shots/S05/Scenes/S05_straight-sub_v033.blend`.

The native files reopened with relative libraries resolving. Sampled camera and hardware transforms match ECCO-065. Nearby S05 cutting and wisp paths shift radially to clear the wider fitting. Axial travel is retained. The 301 sampled effect mesh checks found zero intersections with the fitting. The single delivered proof is the detail crop from the S01 film camera at frame 238. Timeline 1 was preserved. Native binaries remain local, with off-machine backup unverified.

[Proof still](ECCO-066_straight-sub.png) · [Native checks](adapter-verification.json) · [Render timing](adapter-still-verification.json). Use `build_adapter.py -- --straight-sub` with Blender's `--python` argument. `render_adapter_still.py` selects the T-066 proof when opened on the new S01/S02 candidate.
