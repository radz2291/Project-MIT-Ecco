# S01 to S02 fixed sensing depth v040

The v038 BHA was already staged underground while the camera traveled down the well. V039 advanced the sensing-depth move into Scene 1. V040 uses the first acquisition depth as the BHA's initial placement and removes the depth animation keys. The staged world Z is −727.860 m. The camera takes up the static 0.94 m offset during the cutaway descent at frames 141–169, then eases into the existing sensor close-up over frames 240–289.

The editable scene reopened with all libraries resolving. Every frame from 1 through 354 was checked for BHA transform drift. The camera-relative BHA framing at frames 238 and 240 agrees with v038, and the sampled camera and BHA transforms at frame 289 and later agree with v038. The shot retains the existing waveform and sensor animation. [Native verification](../../../Shots/S01-S02/Notes/v040-fixed-sensing-depth.json).

[Review clip](../../../Shots/S01-S02/Previews/S01-S02_fixed-sensing-depth_review_v040.mp4) · [Editable scene](../../../Shots/S01-S02/Scenes/S01-S02_fixed-sensing-depth_v040.blend). The review covers frames 151–309 from the cutaway descent to the first outgoing pulse.
The preview decoded all 159 frames at 24 fps with zero reported drops or duplicates. Peak accepted render time was 2.87 seconds. [Handoff comparison at frames 238 and 240](S01-S02_handoff_v040.png).
