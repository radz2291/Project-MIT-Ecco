# S02 finer interior scan grid v041

The interior cell lines on the blue scan shell use a 0.035 mm profile radius, reduced from 0.12 mm. This makes the mesh read as fine surface detail. The existing 2 mm primary contour radius still anchors the scan. The adjusted socket lives on the shot-local Geometry Nodes wrapper and is editable.

The native successor starts from the fixed sensing depth in v040. It reopened with all links resolving. Both the interior grid and primary contour radius were verified upon reopening. The review covers the first returning echo and a later section of the scan during the pullback.

[Review video](../../../Shots/S01-S02/Previews/S02_fine-inner-grid_review_v041.mp4) · [Matched close-up comparison](S02_fine-inner-grid_v041.png) · [Editable scene](../../../Shots/S01-S02/Scenes/S01-S02_fine-inner-grid_v041.blend).
Both excerpts were rendered at 24 fps. The preview decoded all 72 frames. Peak frame render time was 3.42 seconds.
