# S02 and S04 sensor exchange

Radzi approved the original V007 transmit ripple and the V004 drum-like receive response, then requested integration in both scenes. The S02 source is the S01–S02 v031 straight-sub scene. The S04 source is the v049 straight-sub scene. Native review copies and videos are local.

| Shot | Editable scene | Camera review |
| --- | --- | --- |
| Open hole | [S01–S02 v032](../../../Shots/S01-S02/Scenes/S01-S02_sensor-exchange_v032.blend) | [S02 frames 240–670](../../../Shots/S01-S02/Previews/S02_sensor-exchange_v032.mp4) |
| Cased hole | [S04 v050](../../../Shots/S04/Scenes/S04_sensor-exchange_v050.blend) | [S04 frames 1–432](../../../Shots/S04/Previews/S04_sensor-exchange_v050.mp4) |

The shared assets are [V007 transmit](../../../Shared/Assets/Effects/SensorFace/SensorFace_shared_v007.blend) and [V004 receive](../../../Shared/Assets/Effects/SensorFace/SensorFace_receive_v004.blend). Each scene links the diaphragm mesh and both deformation groups. The active port uses the original cap material and a rigid edge. The six open-hole exchanges use port 2. The two casing exchanges use port 3. Select the object named “Active sensor diaphragm” for the corresponding port in the Outliner to adjust individual send and echo modifiers.

The transmit starts nine frames ahead of the shot waveform start, as in the approved demo. Its duration is 22 frames, with 2.4 ripple cycles and a 1.75 mm displacement scale. On receipt, pressure builds toward the inside and the diaphragm rebounds. Response duration is the existing echo packet length divided by 0.6. The width, depth and rebound use the approved demo settings. These dimensions and times are animation controls for the teaser.

S02 receives at frames 340, 400, 460, 520, 580 and 640. Each response lasts 15 frames. In S04, supported casing receives at 98.5 and settles over 11.25 frames. Reduced support receives at 210.5 and settles over 36 frames. The existing channel and inner-wall wear reveals retain their own shot timing. The sources for interpretation were the live [ECCO cinematic board](../../Storyboard-Board-V3/README.md) cards S04-A through S04-D and the existing v021 waveform arrival attributes.

Native files reopened with all linked libraries resolving. The animated face center and existing waveform origin coincide within 0.062 mm across all eight launch samples. Each transmit displaced the installed mesh, and every verified echo sample moved first inward then outward. See the [S02 native samples](../../../Shots/S01-S02/Notes/S01-S02_sensor-exchange_v032.json) and [S04 native samples](../../../Shots/S04/Notes/S04_sensor-exchange_v050.json).

The [render checks](sensor-scene-render-checks.json) cover the final camera previews. Heavy media remain local. Off-machine media backup is unverified. Radzi owns review and final assembly.


The first S02 attempt at frame 418 took 5.24 seconds. The first S04 benchmark at frame 285 took 13.33 seconds. Both jobs stopped at those frames. S02 resumed in isolation and S04 warmed its later material states before restarting the benchmark. The accepted frame timings are in the render checks. See [S02 at frame 305](S02_sensor_ripple_f0305.png) and [S04 at frame 65](S04_sensor_ripple_f0065.png) for the transmit ripple at each camera distance.
