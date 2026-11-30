# ECCO-065 — Continuous lower sub exterior

Work ticket `c7a02f08-1900-4f25-a23d-031e28bee22c`. Radzi supplied the blue outline on the S01 detail still and asked for that exterior. Baseline commit `52a02467ed1a859f922b7e98646775cf4a637a30`.

The new exterior covers the narrow waist below the ECCO housing and continues down through the former separate collar to the bit seam. It has a slight flare at the top and a straight lower body. The original CAD and collar geometry remain available in the native files. The collar display is superseded in this candidate. The profile is a visual interpretation of the markup and existing geometry. Actual mating threads were not specified.

- Shared candidate `Shared/Assets/Hardware/BHA/BHA_film_v011_continuous-sub.blend` and nested `Dependencies/BHA_core_satin_v004_continuous-sub.blend`.
- S01/S02 `Shots/S01-S02/Scenes/S01-S02_continuous-sub_v030.blend`.
- S04 `Shots/S04/Scenes/S04_continuous-sub_v048.blend`. The technical view uses the linked shared profile and new conforming seam outlines.
- S05 `Shots/S05/Scenes/S05_continuous-sub_v032.blend`.

The candidate files reopened with resolved relative links. Camera and hardware transforms matched the samples from the earlier candidates. S05 checks include sampled cuttings and wisp clearances. The proof is a detail crop from the unchanged S01 camera at native f238 (`01:00:09:21`). Timeline 1 was not edited. Native files remain local, with off-machine backup unverified.

[Proof still](ECCO-065_continuous-sub.png) · [Native checks](adapter-verification.json) · [Render timing](adapter-still-verification.json). Rebuild with `build_adapter.py -- --continuous-sub` using Blender's `--python` argument. The earlier adapter still script selects the T-065 output when opened on the new S01/S02 candidate.
