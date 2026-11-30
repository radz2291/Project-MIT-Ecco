"""Encode and decode-check a pair of completed sensor camera renders."""
import argparse
import json
import subprocess
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--ffmpeg", default="ffmpeg")
args = parser.parse_args()
production = Path(__file__).resolve().parents[3]
results = []
for shot, stem, first, last in [
    ("S01-S02", "S01-S02_sensor-exchange_v032", 240, 670),
    ("S04", "S04_sensor-exchange_v050", 1, 432),
]:
    frames = production / "Shots" / shot / "Previews" / stem
    assert (frames/"status.txt").read_text() == "complete"
    timings = json.loads((frames/"times.json").read_text())
    assert set(map(int,timings)) == set(range(first,last+1))
    assert max(timings.values()) < 5
    dest = frames.parent / (stem.replace("S01-S02","S02") + ".mp4")
    temp = dest.with_suffix(".partial.mp4")
    subprocess.run([
        args.ffmpeg, "-nostdin", "-loglevel", "error", "-y", "-framerate", "24",
        "-start_number", str(first), "-i", str(frames/"f%04d.png"), "-frames:v",
        str(last-first+1), "-an", "-c:v", "libx264", "-preset", "fast", "-crf",
        "16", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(temp)
    ], check=True)
    decode = subprocess.run([
        args.ffmpeg, "-v", "error", "-i", str(temp), "-map", "0:v:0", "-f",
        "null", "-", "-progress", "pipe:1"
    ], check=True, capture_output=True, text=True)
    assert f"frame={last-first+1}\n" in decode.stdout
    temp.replace(dest)
    results.append(dict(movie=str(dest.relative_to(production)), frames=len(timings),
                        max_seconds=max(timings.values()), fps=24, size=[960,540],
                        first=first, last=last))
(Path(__file__).parent/"sensor-scene-render-checks.json").write_text(json.dumps(results,indent=2))
