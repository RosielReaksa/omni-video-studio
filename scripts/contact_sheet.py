#!/usr/bin/env python3
"""Render an evenly sampled JPEG contact sheet with safe-area overlay from an MP4 video."""

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


def probe_video(video: Path) -> tuple[int, int, float]:
    if not video.is_file():
        raise FileNotFoundError(f"Video file not found: {video}")
    cmd = [
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height:format=duration",
        "-of", "json", str(video.resolve()),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    data = json.loads(res.stdout)
    streams = data.get("streams") or []
    if not streams:
        raise ValueError(f"No video stream in {video}")
    w = int(streams[0]["width"])
    h = int(streams[0]["height"])
    dur = float(data["format"]["duration"])
    if dur <= 0:
        raise ValueError(f"Invalid duration {dur} in {video}")
    return w, h, dur


def run_ffmpeg(*arguments):
    subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-y", *arguments],
        check=True, capture_output=True, text=True,
    )


def select_spots(video, out, times, filters):
    with TemporaryDirectory() as directory:
        staging = Path(directory)
        for index, timestamp in enumerate(times):
            frame = staging / f"frame{index:04d}.png"
            run_ffmpeg(
                "-ss", f"{timestamp:.9f}", "-i", str(video.resolve()),
                "-map", "0:v:0", "-vf", filters, "-frames:v", "1", str(frame),
            )
            if not frame.is_file():
                raise ValueError(f"No video frame at {timestamp:g}s. Pick an earlier timestamp.")
        run_ffmpeg(
            "-framerate", "1", "-i", str(staging / "frame%04d.png"),
            "-vf", f"tile={len(times)}x1", "-frames:v", "1", str(out.resolve()),
        )


def make_sheet(video: Path, out: Path, count: int, mode: str, times: list[float] | None = None) -> None:
    w, h, dur = probe_video(video)
    is_vertical = (mode == "vertical") or (mode == "auto" and h > w)

    if is_vertical:
        tw, th = 270, 480
        # Instagram Reels / Shorts safe zone on 1080x1920: x 100..980, y 220..1500
        sx, sy, sw, sh = 100, 220, 880, 1280
        kx, ky = tw / 1080.0, th / 1920.0
    else:
        tw, th = 480, 270
        # Horizontal 1920x1080 action/caption safe guide (5% inset)
        sx, sy, sw, sh = 96, 54, 1728, 972
        kx, ky = tw / 1920.0, th / 1080.0

    drawbox = (
        f"drawbox=x={round(sx * kx)}:y={round(sy * ky)}:"
        f"w={round(sw * kx)}:h={round(sh * ky)}:color=red@0.75:t=2"
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    filters = f"scale={tw}:{th},{drawbox}"
    if times is None:
        rate = count / dur
        run_ffmpeg(
            "-i", str(video.resolve()), "-map", "0:v:0",
            "-vf", f"fps={rate:.6f},{filters},tile={count}x1",
            "-frames:v", "1", str(out.resolve()),
        )
    else:
        if any(not math.isfinite(time) or not 0 <= time < dur for time in times):
            raise ValueError(f"Every timestamp must be inside the video (0 to {dur:g}s).")
        select_spots(video, out, times, filters)
        count = len(times)
        print("Tile order (seconds): " + ", ".join(f"{time:g}" for time in times))
    print(f"Wrote {count}-frame contact sheet ({'9:16 Reels safe zone' if is_vertical else '16:9 safe zone'}): {out}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path, help="Input MP4 path")
    parser.add_argument("--out", type=Path, help="Output JPEG path (default: <video>.sheet.jpg)")
    sampling = parser.add_mutually_exclusive_group()
    sampling.add_argument("--count", type=int, default=6, help="Number of evenly spaced tiles")
    sampling.add_argument("--at", type=float, nargs="+", help="Exact sample times in seconds, in tile order")
    parser.add_argument("--safe-zone", choices=("auto", "vertical", "horizontal"), default="auto")
    args = parser.parse_args()
    out = args.out or args.video.with_suffix(".sheet.jpg")
    try:
        make_sheet(args.video, out, max(1, args.count), args.safe_zone, args.at)
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or "").strip() or str(exc)
        sys.exit(f"contact_sheet failed: {detail}")
    except Exception as exc:
        sys.exit(f"contact_sheet failed: {exc}")


if __name__ == "__main__":
    main()
