#!/usr/bin/env python3
"""Generate Edge TTS narration, word timings and the same measured audio manifest."""

import argparse
import asyncio
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from analyze_audio import (
    find_audio, get_fps, per_scene_manifest, read_storyboard, report, seconds, write_json,
)


async def generate(args):
    try:
        import edge_tts
    except ImportError as exc:
        raise ValueError("Install Edge TTS with python -m pip install 'edge-tts>=7.3.1,<8'.") from exc

    storyboard = read_storyboard(args.storyboard)
    scenes = storyboard["scenes"]
    fps = get_fps(storyboard, args.fps)
    padding = seconds(args.pad_sec)
    language = str(storyboard.get("language") or "").lower().split("-")[0]
    default_voices = {"km": "km-KH-PisethNeural", "en": "en-US-AndrewNeural"}
    voice = args.voice or default_voices.get(language)
    if not voice:
        raise ValueError("Pass --voice with an Edge voice for the storyboard language.")
    for scene in scenes:
        sid = scene["id"]
        existing = find_audio(args.out, sid)
        if not scene["narration"].strip():
            raise ValueError(f"Scene {sid} needs spoken narration for Edge TTS.")
        if existing and (not args.overwrite or existing.suffix != ".mp3"):
            raise ValueError(f"Recording already exists for {sid}. Move it aside or explicitly replace an MP3 with --overwrite.")

    args.out.mkdir(parents=True, exist_ok=True)
    # Stage the complete batch so a failed synthesis does not publish a partial timeline.
    with TemporaryDirectory(dir=args.out) as directory:
        stage = Path(directory)
        for scene in scenes:
            sid = scene["id"]
            stream = edge_tts.Communicate(
                scene["narration"].strip(), voice, rate=args.rate, boundary="WordBoundary",
            )
            words = []
            with (stage / f"{sid}.mp3").open("wb") as audio:
                async for event in stream.stream():
                    if event["type"] == "audio":
                        audio.write(event["data"])
                    elif event["type"] == "WordBoundary":
                        start = event["offset"]
                        words.append({
                            "text": event["text"], "startSec": start / 10_000_000,
                            "endSec": (start + event["duration"]) / 10_000_000,
                        })
            write_json(stage / f"{sid}.subs.json", words)

        manifest = per_scene_manifest(scenes, stage, fps, padding, {s["id"] for s in scenes})
        manifest["voice"] = voice
        write_json(stage / "manifest.json", manifest)
        for scene in scenes:
            for suffix in (".mp3", ".subs.json"):
                name = scene["id"] + suffix
                (stage / name).replace(args.out / name)
        path = args.out / "manifest.json"
        (stage / path.name).replace(path)
        report(manifest, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--storyboard", type=Path, required=True)
    parser.add_argument("--voice", help="Edge voice matching the narration language")
    parser.add_argument("--rate", default="+0%", help="For a negative rate, use --rate=-10%%")
    parser.add_argument("--fps", type=int)
    parser.add_argument("--pad-sec", default="1.0", help="Tail padding for each generated recording")
    parser.add_argument("--out", type=Path, default=Path("public/audio"))
    parser.add_argument("--overwrite", action="store_true", help="Allow replacing existing scene MP3s")
    args = parser.parse_args()
    try:
        asyncio.run(generate(args))
    except subprocess.CalledProcessError as exc:
        parser.exit(1, f"ffprobe failed: {exc.stderr.strip()}\n")
    except Exception as exc:
        parser.exit(1, f"Edge TTS failed: {exc}\n")


if __name__ == "__main__":
    main()
