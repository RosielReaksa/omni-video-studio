#!/usr/bin/env python3
"""Build time-aligned speaker stems from reviewed, non-overlapping dialogue turns."""

import argparse
import json
import subprocess
import wave
from pathlib import Path
from tempfile import TemporaryDirectory

from analyze_audio import RESERVED_IDS, SCENE_ID, seconds

SAMPLE_RATE = 48000
SAMPLE_BYTES = 2
BLOCK_FRAMES = 65536


def read_turns(path, frame_count):
    rows = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(rows, list):
        raise ValueError("Turns must be a JSON array.")
    turns = []
    for row in rows:
        speaker = row.get("speaker") if isinstance(row, dict) else None
        if (
            not isinstance(speaker, str)
            or not SCENE_ID.fullmatch(speaker)
            or speaker != speaker.lower()
            or RESERVED_IDS.fullmatch(speaker)
        ):
            raise ValueError("Each turn needs a lowercase, file-safe speaker ID.")
        start = seconds(row.get("startSec"))
        end = seconds(row.get("endSec"))
        first = round(start * SAMPLE_RATE)
        last = round(end * SAMPLE_RATE)
        if not 0 <= first < last <= frame_count:
            raise ValueError(f"Invalid bounds for {speaker}: {start}–{end} seconds.")
        turns.append((start, end, first, last, speaker))

    turns.sort()
    if any(previous[1] > current[0] for previous, current in zip(turns, turns[1:])):
        raise ValueError("Turns overlap. Supply isolated tracks for overlapping dialogue.")
    speakers = {}
    for _, _, first, last, speaker in turns:
        speakers.setdefault(speaker, []).append((first, last))
    if len(speakers) < 2:
        raise ValueError("Supply turns for at least two speakers.")
    return speakers


def write_silence(output, frames):
    silence = bytes(BLOCK_FRAMES * SAMPLE_BYTES)
    while frames:
        count = min(frames, BLOCK_FRAMES)
        output.writeframesraw(silence[:count * SAMPLE_BYTES])
        frames -= count


def write_stem(source, path, ranges):
    with wave.open(str(path), "wb") as output:
        output.setparams(source.getparams())
        cursor = 0
        for start, end in ranges:
            write_silence(output, start - cursor)
            source.setpos(start)
            remaining = end - start
            while remaining:
                count = min(remaining, BLOCK_FRAMES)
                output.writeframesraw(source.readframes(count))
                remaining -= count
            cursor = end
        write_silence(output, source.getnframes() - cursor)


def split_dialogue(audio, turns, out):
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as directory:
        staging = Path(directory)
        master = staging / "master.wav"
        subprocess.run(
            [
                "ffmpeg", "-nostdin", "-v", "error", "-i", str(audio.resolve()),
                "-map", "0:a:0", "-ac", "1", "-ar", str(SAMPLE_RATE),
                "-c:a", "pcm_s16le", str(master),
            ],
            check=True, capture_output=True, text=True,
        )
        with wave.open(str(master), "rb") as source:
            speakers = read_turns(turns, source.getnframes())
            for speaker, ranges in speakers.items():
                write_stem(source, staging / f"{speaker}-stem.wav", ranges)
        for speaker in speakers:
            name = f"{speaker}-stem.wav"
            (staging / name).replace(out / name)
            print(out / name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio", type=Path, help="Combined dialogue recording")
    parser.add_argument("turns", type=Path, help="JSON array of speaker turns in seconds")
    parser.add_argument("--out", type=Path, required=True, help="Output directory for speaker stems")
    args = parser.parse_args()
    try:
        split_dialogue(args.audio, args.turns, args.out)
    except subprocess.CalledProcessError as exc:
        parser.exit(1, f"ffmpeg failed: {exc.stderr.strip()}\n")
    except (OSError, ValueError, wave.Error) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
