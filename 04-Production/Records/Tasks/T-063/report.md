# ECCO-063 — S02 cap/exchange still proof v001

Task ID 23852714-ecd9-4067-8c81-d33acda289b9. Owner-authorized scope received 30 November 2026 in this local Codex chat. Separate orientation/flow audit remains under ECCO-063. This report covers only the S02 still slice.

## Candidate and review

Source is 04-Production/Shots/S01-S02/Scenes/S01-S02_production_v027_clean.blend at checkout HEAD 48396022159a4674294ccd8eb280a9a049f0f44e. Source SHA256 e09bc5fe622303b00caa0e69cbb58ec63188d58614969bfdcb6724f5690afa9b. Existing unrelated working-tree changes were preserved.

New editable proof and three PNGs are in 04-Production/Shots/S02/ECCO-063_Cap-Exchange-Proof_v001/.
- S02_cap_exchange_proof_v001.blend
- 01_cap_flex_f0305.png — native frame 305, peak illustrative cap bulge.
- 02_outgoing_f0313.png — native frame 313, cyan waveform crossing the existing beam.
- 03_sector_return_f0333.png — native frame 333, first local wall sector and violet feedback toward the same sensor.

The actual PNGs were visually inspected. Outgoing and return are readable. Cap bulging is native and verified, but visually subtle in this unchanged production camera and Workbench shading. It does not yet clearly read as drumhead motion from one isolated still. This is a review limitation, not a claim of completed visual acceptance. No motion or further still renders were made. The retained native beam is already extended by the flex still, as in the baseline.

## Baseline versus change

Only Imaging port 2 receives a reversible shot-local cap representation. Its circular rim and original side/back profile are retained. Added concentric face topology supports a shape key, Illustrative diaphragm flex. Peak displacement is 3 mm at frame 305 for readability, not an engineering magnitude. Key values are zero at 300, .35 at 303, 1 at 305, zero at 307, -.35 at 309, and zero at 312/354. The copied collection path preserves source transforms and materials. Reverting the shape key restores the flat face. Shared sources were not written.

The native CAM_S01_Continuous, hardware motion, world, steel material and Workbench appearance remain from v027. Old steel diagnostic imagery was not used.

## Canonical pulse and timing

Exactly one Waveform_shared_v021.blend library and one linked WF_MASTER_CONTROLS remain. The six existing shot-local WF sequence event fields use the same linked system. No new field, alternate master or copied waveform node group was authored.

WF sequence event 1 controls were read and retained, including Enabled, Mode 0 Both 1 Send 2 Return = 0, Start frame = 300, Travel frames = 12, Return travel override = 12, Reflection delay = 1, Speed = 1, Use master style = true and Reflection enabled = true. Its Gap length m and Route axis retain v027 values. Contact patch event 1 and the existing first-event faces on ONE WALL - old history and current cells share topology were reused.

Native readouts independently give send head arrival 318, tail arrival 327, return start 328, head return 340 and tail return 349. Wall receipt/material animation and contact transform/scale/visibility were compared with baseline at frames 300,305,306,313,318,322,327,328,333,340,349,354. They match. No timing changed, so no companion retiming was required. The wall sector is visible at frame 333, during return. This preserves the existing timing for review and does not decide impact-versus-return timing globally.

## Verification and performance

Blender 5.2.2 LTS on DESKTOP-5HC7EQV. Workbench, 960 × 540, 8-sample render AA. Exactly three render-to-file calls took 2.288 s, .887 s and .861 s, including PNG writes. All are strictly below 5 s. These are proof timings, not an animation benchmark.

The saved proof reopened successfully and all nine library paths resolved. Native verification matches camera matrix/lens, assembly matrix, contact, wall-reveal material states and waveform landmarks against v027 at the 12 frames listed above. Actual evaluated cap surface reaches local z=.004 m at peak versus flat z=.001 m. Source SHA was checked unchanged after save.

Implementation and evidence:
- inspect_s02.py / S02_inspection.json
- scene-direction-contract.md
- build_s02_proof.py
- verify_s02_proof.py / native-verification.json
- ../../../Shots/S02/ECCO-063_Cap-Exchange-Proof_v001/evidence.json (see production-relative path above)

Reproduction runs the scripts in Blender background with the source/proof file as appropriate. build_s02_proof.py creates and renders the three frames. Do not rerun into the retained candidate folder without versioning.

The Shot Book Page read returned metadata and empty slide content. Supplied slide 14–15 direction was available in the fresh Work handoff and explicit owner delegation. Direct slide-image review is unverified.

BLEND and shared binaries remain local-only with no verified off-machine backup. Selected PNGs, scripts and records are eligible for repository synchronization. Only Radzi accepts the stills. The overall Gate 1 remains open for the separate audit and review.

## Orientation corrections and still review

Radzi authorized parallel execution of the four identified orientation corrections and requested stills for review on 30 November 2026. The baseline commit is `d28276699b62dd6ab1e92384d0643d62787712ff`. [Annotated proof sheet](ECCO-063_orientation-stills.png).

| Scene | Saved candidate and review evidence |
| --- | --- |
| S01 and S02 | `Shots/S01-S02/Scenes/S01-S02_orientation_ecco063_v028.blend`, based on the v027 clean native. The S01 assembly retains its depth. In the S02 approach, the connected assembly lifts 0.94 m over frames 241–283 to bring the remounted port back to its original acquisition position. Six pulse routes and wall data, camera samples and timing were checked. Proof frames 238, 313 and 333. [Native check](s01-s02-orientation-verification.json) · [Still timings](s01-s02-orientation-render.json) |
| S03 | The wireframe exposes bit and string only. The ECCO tool and pads are clipped inside the data view. [Native audit](s03-orientation-audit.json) |
| S04 | `Shots/S04/Scenes/S04_corrected-ecco-orientation_v046.blend`, based on v045. The linked core uses the corrected mounting. Shot-local transparent edges follow the tool. The connected assembly shifts 0.94 m along the casing and both original wall targets register with the corrected visible cap. Proof frames 1, 80 and 215. [Native check](../../../Shots/S04/Previews/ECCO-063_Orientation/S04_native_verification.json) · [Still timings](../../../Shots/S04/Previews/ECCO-063_Orientation/S04_still_render_evidence.json) |
| S05 | `Shots/S05/Scenes/S05_corrected-orientation_v030.blend`, based on v029. The still shows native frame 205 at `01:01:11:11` with a wider verification camera. The nine cuttings advance uphole at every native frame step. Seventy wisp paths and the amber volume follow the corrected body. Wisps fade before reaching the fixed bit. Eight sampled frames in the source cut had zero tested wisp or cutting mesh intersections with the tool and positive sampled clearance from the wall. [Native and still checks](../../../Shots/S05/Notes/v030-orientation.json) |
| S06, S07 and logo | S06 already places the sensor pads lower on its vertical axis. S07 is a free-space hero and the logo contains no tool. |

Shared source: `Shared/Assets/Hardware/BHA/BHA_film_v009_ecco063.blend` with `Dependencies/BHA_core_satin_v002_ecco063.blend`. Eighteen ECCO instances move together, and 131 surrounding instances keep their baseline transforms in the master. The swapped body ends meet the adapter planes in the visual model. Mechanical mating and flow physics remain illustrative. [Shared verification and hashes](shared-mount-verification.json).

The original scenes, scope of the drumhead study above, and Radzi's Timeline 1 are preserved. The proof sheet annotates rendered PNGs. Native placements and sampled trajectories supply the evidence for direction. Retained still render-to-file times are below 2.5 seconds at 960 × 540. Full sequence playback and S05 subframe clearance were not reviewed. All candidates reopened with resolved relative libraries. BLENDs remain local on DESKTOP-5HC7EQV with off-machine backup unverified.

