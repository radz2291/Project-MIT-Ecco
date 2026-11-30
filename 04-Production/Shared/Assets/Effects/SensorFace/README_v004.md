# ECCO sensor face · v004 design proof

Link the ECCO sensor diaphragm from SensorFace_shared_v004.blend. Use a local object instance with its linked mesh and geometry node group. The Sensor flex modifier holds the shot settings. The master is a 40 mm face, local +Z outward.

| Input | Proof setting | Visual effect |
|---|---:|---|
| Travel radius mm | 20 | Distance from the center. The last millimetre fades into the fixed rim. |
| Ripple width mm | 3.2 | Radial footprint of each crest and trough pair, capped at the ring spacing. |
| Ring spacing mm | 4.4 | Distance between adjacent crests. |
| Visual frequency Hz | 6 | Illustrated oscillations per second of playback. |
| Lift mm | 0.55 | Peak displacement before attenuation. Set to zero to mute the flex. |
| Flex start frame | 10 | First motion in this fixture. Library default is 1. |
| Duration frames | 28 | Length of the burst including its settling phase. |

At a given spacing, raising frequency makes rings travel faster. Frequency times spacing gives travel speed in mm/s. To reach the outer edge, allow enough time for that travel. Radial attenuation and a short release soften the outer rings and the end of the exchange. All values describe the animation.

Fixture and silent review MP4: 04-Production/Demos/SensorFace_v004/. The fixture links the existing waveform v021. Its illustrative formation target and its separate waveform start are fixture controls. Each production shot can place and time the shared assets for its own contact and response.

Verified two consumers of one linked node group. All seven controls changed the second consumer independently. At frame 32 five positive crests appeared at radii 1.27, 5.64, 10.00, 14.36 and 18.91 mm. Frame 39 returned to rest. Integration awaits owner approval. Native assets and movie remain local with off-machine backup unverified.
