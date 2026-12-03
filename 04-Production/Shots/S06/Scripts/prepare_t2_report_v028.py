"""Prepare local screen graphics and track crops from the supplied report page."""

import json
from pathlib import Path
import sys

from PIL import Image, ImageDraw


page_path = Path(sys.argv[1])
page = Image.open(page_path).convert("RGB")
assert page.size == (1872, 1323), "Expected the landscape page at 160 dpi"
tracks = {
    "hole_size": (1061, 140, 1321, 1321),
    "amplitude": (1333, 140, 1593, 1321),
}
for name, box in tracks.items():
    page.crop(box).save(page_path.with_name(f"{name}.png"))

# Fit the entire original page into the laptop screen without stretching it.
canvas = Image.new("RGB", (2346, 1323), "white")
origin_x = (canvas.width - page.width) // 2
canvas.paste(page, (origin_x, 0))
canvas.save(page_path.with_name("report_original.png"))
draw = ImageDraw.Draw(canvas)
screen_tracks = {}
for name, (x0, y0, x1, y1) in tracks.items():
    left, right = x0 + origin_x, x1 + origin_x
    draw.rectangle((left, y0, right - 1, y1 - 1), fill="white")
    screen_tracks[name] = (left / canvas.width, y0 / canvas.height,
                           right / canvas.width, y1 / canvas.height)
canvas.save(page_path.with_name("report_layout.png"))
page_path.with_name("registration.json").write_text(
    json.dumps({"tracks": screen_tracks, "source_rectangles": tracks}, indent=2)
)
