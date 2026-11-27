#!/usr/bin/env python3
"""Measure narration with ffprobe and create a Remotion timeline manifest."""

import argparse
import json
import re
import subprocess
import sys
from decimal import Decimal, InvalidOperation, ROUND_CEILING, ROUND_HALF_UP
from pathlib import Path
from tempfile import NamedTemporaryFile

AUDIO_EXTENSIONS = (".mp3", ".wav", ".m4a", ".ogg", ".flac")
SCENE_ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}")
RESERVED_IDS = re.compile(r"full_audio|con|prn|aux|nul|(?:com|lpt)[1-9]", re.IGNORECASE)


def read_storyboard(path):
    storyboard = json.loads(path.read_text(encoding="utf-8-sig"))
    scenes = storyboard.get("scenes") if isinstance(storyboard, dict) else None
    if not isinstance(scenes, list) or not scenes:
        raise ValueError("Storyboard must contain a nonempty scenes array.")
    seen = set()
    for scene in scenes:
        scene_id = scene.get("id") if isinstance(scene, dict) else None
        if not isinstance(scene_id, str) or not SCENE_ID.fullmatch(scene_id):
            raise ValueError("Each scene needs a file-safe id using letters, numbers, _ or -.")
        if RESERVED_IDS.fullmatch(scene_id) or scene_id.lower() in seen:
            raise ValueError(f"Reserved or duplicate scene id: {scene_id}")
        if not isinstance(scene.get("narration"), str):
            raise ValueError(f"Scene {scene_id} needs a narration string.")
        seen.add(scene_id.lower())
    return storyboard


def get_fps(storyboard, override):
    fps = override if override is not None else storyboard.get("fps", 30)
    if type(fps) is not int or fps < 1:
        raise ValueError("FPS must be a positive integer.")
    return fps


def seconds(value):
    try:
        result = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError(f"Invalid duration or time: {value}") from exc
    if not result.is_finite() or result < 0:
        raise ValueError(f"Expected a finite, nonnegative time: {value}")
    return result


def probe_duration(path):
    result = subprocess.run(
        [
            "ffprobe", "-v", "error", "-select_streams", "a:0",
            "-show_entries", "stream=duration:format=duration", "-of", "json",
            str(path.resolve()),
        ],
        capture_output=True, text=True, check=True,
    )
    data = json.loads(result.stdout)
    streams = data.get("streams", [])
    if not streams:
        raise ValueError(f"No audio stream in {path.name}.")
    duration = streams[0].get("duration")
    if duration in (None, "N/A"):
        duration = data.get("format", {}).get("duration")
    measured = seconds(duration)
    if not measured:
        raise ValueError(f"No measurable audio duration in {path.name}.")
    return measured


def find_audio(directory, stem):
    matches = [
        directory / f"{stem}{extension}" for extension in AUDIO_EXTENSIONS
        if (directory / f"{stem}{extension}").is_file()
    ]
    if len(matches) > 1:
        raise ValueError(f"Multiple recordings for {stem}. Keep one version per scene.")
    return next(iter(matches), None)


def write_json(path, value):
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="\n", dir=path.parent, delete=False,
    ) as handle:
        temp = Path(handle.name)
        try:
            json.dump(value, handle, ensure_ascii=False, indent=2, allow_nan=False)
            handle.write("\n")
        except BaseException:
            handle.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def per_scene_manifest(scenes, directory, fps, padding, subtitle_ids=()):
    rows = []
    frame = 0
    total_seconds = Decimal(0)
    for scene in scenes:
        sid = scene["id"]
        path = find_audio(directory, sid)
        if path is None:
            raise ValueError(f"No recording for {sid}.")
        duration = probe_duration(path)
        total_seconds += duration
        frames = int(((duration + padding) * fps).to_integral_value(rounding=ROUND_CEILING))
        row = {
            "id": sid, "audioFile": f"audio/{path.name}", "durationSec": float(duration),
            "startFrame": frame, "durationInFrames": frames,
        }
        if sid in subtitle_ids:
            row["subtitleFile"] = f"audio/{sid}.subs.json"
        rows.append(row)
        frame += frames
    return {
        "fps": fps, "mode": "per-scene", "timing": "measured",
        "audioDurationSec": float(total_seconds), "totalFrames": frame, "scenes": rows,
    }


def estimate_frames(scenes, total):
    # Reserve one frame per scene, then allocate the remainder by largest remainder.
    weights = [max(1, len("".join(scene["narration"].split()))) for scene in scenes]
    total_weight = sum(weights)
    shares = [divmod((total - len(scenes)) * weight, total_weight) for weight in weights]
    frames = [1 + whole for whole, _ in shares]
    ranked = sorted(range(len(scenes)), key=lambda index: -shares[index][1])
    for index in ranked[:total - sum(frames)]:
        frames[index] += 1
    return frames


def single_track_manifest(scenes, path, fps, cuts_path):
    duration = probe_duration(path)
    total = int((duration * fps).to_integral_value(rounding=ROUND_CEILING))
    if total < len(scenes):
        raise ValueError("Combined recording has fewer frames than storyboard scenes.")
    if cuts_path:
        cuts = json.loads(cuts_path.read_text(encoding="utf-8-sig"), parse_float=Decimal)
        if not isinstance(cuts, list) or len(cuts) != len(scenes) - 1:
            raise ValueError("Cuts must list one start time in seconds for each scene after the first.")
        cut_times = [seconds(cut) for cut in cuts]
        starts = [0] + [
            int((cut * fps).to_integral_value(rounding=ROUND_HALF_UP)) for cut in cut_times
        ] + [total]
        frames = [end - start for start, end in zip(starts, starts[1:])]
        if any(cut >= duration for cut in cut_times) or any(count < 1 for count in frames):
            raise ValueError("Cuts must be increasing, at least a frame apart, and inside the recording.")
        timing = "provided-cuts"
    else:
        frames = estimate_frames(scenes, total)
        timing = "measured" if len(scenes) == 1 else "estimated-cuts"
    rows = []
    start = 0
    for scene, count in zip(scenes, frames):
        rows.append({
            "id": scene["id"], "audioFile": None, "durationSec": count / fps,
            "startFrame": start, "durationInFrames": count,
        })
        start += count
    return {
        "fps": fps, "mode": "single-track", "timing": timing,
        "audioDurationSec": float(duration), "fullAudioFile": f"audio/{path.name}",
        "totalFrames": total, "scenes": rows,
    }


def report(manifest, path):
    fps = manifest["fps"]
    frames = manifest["totalFrames"]
    print(f"Narration: {manifest['audioDurationSec']:g}s. Timeline: {frames} frames "
          f"({frames / fps:.6f}s at {fps} fps). Timing: {manifest['timing']}.")
    for scene in manifest["scenes"]:
        print(f"{scene['id']}: start {scene['startFrame']}, {scene['durationInFrames']} frames")
    print(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--storyboard", type=Path, required=True)
    parser.add_argument("--audio-dir", type=Path, default=Path("public/audio"))
    parser.add_argument("--fps", type=int, help="Override storyboard FPS")
    parser.add_argument("--pad-sec", default="0.8", help="Tail padding for each scene recording")
    parser.add_argument("--cuts", type=Path, help="JSON array of combined-track scene starts in seconds")
    parser.add_argument("--require-cuts", action="store_true", help="Reject estimated cuts for a combined track")
    args = parser.parse_args()
    try:
        storyboard = read_storyboard(args.storyboard)
        scenes = storyboard["scenes"]
        fps = get_fps(storyboard, args.fps)
        padding = seconds(args.pad_sec)
        combined = find_audio(args.audio_dir, "full_audio")
        missing = [scene["id"] for scene in scenes if not find_audio(args.audio_dir, scene["id"])]
        if args.cuts and not combined:
            raise ValueError("--cuts requires a combined full_audio recording.")
        if not missing and not args.cuts:
            manifest = per_scene_manifest(scenes, args.audio_dir, fps, padding)
        elif combined:
            manifest = single_track_manifest(scenes, combined, fps, args.cuts)
        else:
            raise ValueError("Supply full_audio or complete scene recordings. Missing: " + ", ".join(missing))
        if args.require_cuts and manifest["timing"] == "estimated-cuts":
            raise ValueError("Supply verified scene starts with --cuts before locking a combined timeline.")
        path = args.audio_dir / "manifest.json"
        write_json(path, manifest)
        report(manifest, path)
    except subprocess.CalledProcessError as exc:
        parser.exit(1, f"ffprobe failed: {exc.stderr.strip()}\n")
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
