# Sensor face v003 · motion design for review

On a local object instance of the linked ECCO sensor diaphragm, open the Sensor flex Geometry Nodes modifier. The linked mesh and node group are shared. Use native modifier inputs or the Waveform Scripts/pulse_asset_api.py duplicate_instance helper. Dimensions use millimetres in the unscaled local space of the 40 mm face. Local +Z points outward.

| Input | Default | Purpose |
|---|---:|---|
| Travel radius mm | 20 | Outward reach from the center. The last millimetre tapers into the stationary rim. |
| Ripple width mm | 6 | Radial width occupied by the crest and its smaller rebound. |
| Lift mm | 1.3 | Illustrative peak displacement. Zero disables surface movement. |
| Flex start frame | 1 | Frame when the center begins to move. The review starts on frame 10. |
| Duration frames | 22 | Time for the full pass and settlement. |

The shot places the face and sets start frames for this modifier and the existing waveform v021. Set both when retiming. The fixture uses waveform preset start 19. No production integration has been performed. Demo and local movie: 04-Production/Demos/SensorFace_v003/. Local media backup unverified.

The verification script reopened the fixture, created a second consumer, tested all five controls independently of the original consumer, and measured outer motion at radius 19.58 mm on frame 28. The 75-frame movie was rendered after representative benchmarks with every timed frame under 5 seconds.
