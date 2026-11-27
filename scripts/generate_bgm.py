#!/usr/bin/env python3
"""Synthesize a dramatic WAV bed and, optionally, a narration-driven gain envelope."""

import argparse
import json
import math
import sys
import wave
from array import array
from pathlib import Path

SAMPLE_RATE = 44_100
BEAT = 60 / 78
BAR_SAMPLES = round(4 * BEAT * SAMPLE_RATE)
TAU = 2 * math.pi
CHORDS = ((38, 50, 57, 65), (34, 46, 53, 62), (43, 55, 58, 62), (33, 45, 52, 61))


def tone(note: int) -> float:
    return 440 * 2 ** ((note - 69) / 12)


def make_bar(notes: tuple[int, ...], alternate: bool) -> array:
    bass, root, fifth, color = (TAU * tone(note) for note in notes)
    output = array("f")
    for i in range(BAR_SAMPLES):
        time = i / SAMPLE_RATE
        beat_progress = (time / BEAT) % 1
        beat_number = int(time / BEAT)
        release = min(1.0, time / 0.18, (BAR_SAMPLES - i) / (0.18 * SAMPLE_RATE))
        breath = 0.74 + 0.26 * math.sin(math.pi * min(time / (4 * BEAT), 1))
        pad = (0.19 * math.sin(root * time) + 0.13 * math.sin(fifth * time)
               + 0.08 * math.sin(color * time + 0.15 * math.sin(time * 4.1))) * breath
        pulse = math.sin(math.pi * beat_progress) * math.exp(-beat_progress * 3.7)
        low = math.sin(bass * time) * (0.17 + 0.42 * pulse) * (1 if beat_number % 2 == 0 else 0.62)
        flicker = math.sin((fifth if alternate else color) * time * 2) * pulse * 0.08
        output.append((pad + low + flicker) * release)
    return output


TECH_CHORDS = ((40, 52, 59, 64), (36, 48, 55, 60), (45, 57, 60, 64), (43, 55, 59, 62))


def make_tech_bar(notes: tuple[int, ...], alternate: bool) -> array:
    beat_sec = 60 / 112
    bar_samples = round(4 * beat_sec * SAMPLE_RATE)
    bass, root, fifth, octave = (TAU * tone(note) for note in notes)
    output = array("f")
    for i in range(bar_samples):
        time = i / SAMPLE_RATE
        beat_progress = (time / beat_sec) % 1
        sub_progress = (time / (beat_sec / 2)) % 1
        release = min(1.0, time / 0.08, (bar_samples - i) / (0.08 * SAMPLE_RATE))
        pulse = math.sin(math.pi * beat_progress) * math.exp(-beat_progress * 4.5)
        sub_pulse = math.sin(math.pi * sub_progress) * math.exp(-sub_progress * 6.0)
        synth_bass = (0.28 * math.sin(bass * time) + 0.12 * math.sin(bass * 2 * time)) * (0.3 + 0.7 * pulse)
        arp_note = root if (int(time / (beat_sec / 4)) % 2 == 0) else fifth
        arp = 0.09 * math.sin(arp_note * 2 * time) * sub_pulse
        pad = (0.12 * math.sin(root * time) + 0.08 * math.sin(octave * time)) * 0.7
        click = 0.03 * (1.0 - beat_progress) if beat_progress < 0.1 else 0.0
        output.append((synth_bass + arp + pad + click) * release)
    return output


def generate(track: Path, seconds: float, mood: str = "dramatic") -> None:
    if mood == "tech":
        beat_sec = 60 / 112
        bar_len = round(4 * beat_sec * SAMPLE_RATE)
        bars = [make_tech_bar(notes, index % 2 == 0) for index, notes in enumerate(TECH_CHORDS)]
    else:
        beat_sec = BEAT
        bar_len = BAR_SAMPLES
        bars = [make_bar(notes, index % 2 == 0) for index, notes in enumerate(CHORDS)]

    peak = max(max(map(abs, bar)) for bar in bars)
    samples = round(seconds * SAMPLE_RATE)
    track.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(track), "wb") as file:
        file.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        for start in range(0, samples, bar_len):
            index = start // bar_len
            end = min(samples - start, bar_len)
            bar = bars[index % len(bars)]
            pcm = array("h")
            for i in range(end):
                time = (start + i) / SAMPLE_RATE
                fade = min(1.0, time / 0.55, (seconds - time) / 1.75)
                intensity = 0.84 + 0.16 * math.sin(math.pi * time / seconds)
                pcm.append(round(bar[i] * 32767 * 0.78 / peak * fade * intensity))
            if sys.byteorder != "little":
                pcm.byteswap()
            file.writeframesraw(pcm.tobytes())


def write_ducking(narration: Path, output: Path, fps: int) -> None:
    with wave.open(str(narration), "rb") as file:
        if file.getsampwidth() != 2:
            raise ValueError("Ducking requires a 16-bit PCM WAV.")
        rate, channels = file.getframerate(), file.getnchannels()
        frames = file.getnframes()
        samples = array("h", file.readframes(frames))
    if sys.byteorder != "little":
        samples.byteswap()
    count = math.ceil(frames * fps / rate)
    active = []
    for i in range(count):
        start = min(frames, round(i * rate / fps)) * channels
        end = min(frames, round((i + 1) * rate / fps)) * channels
        power = sum(sample * sample for sample in samples[start:end]) / max(1, end - start)
        active.append(power > (32767 * 10 ** (-39 / 20)) ** 2)

    envelope = []
    gain = 0.22
    for i in range(count):
        speaking = any(active[max(0, i - round(0.21 * fps)):min(count, i + round(0.11 * fps) + 1)])
        target = 0.075 if speaking else 0.22
        smoothing = 1 - math.exp(-1 / (fps * (0.055 if speaking else 0.22)))
        gain += (target - gain) * smoothing
        envelope.append(round(gain, 4))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({"fps": fps, "gains": envelope}, separators=(",", ":")) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mood", choices=("dramatic", "tech"), default="dramatic")
    parser.add_argument("--duration-sec", type=float, default=120)
    parser.add_argument("--out", type=Path, default=Path("public/bgm/dramatic.wav"))
    parser.add_argument("--narration", type=Path)
    parser.add_argument("--ducking-out", type=Path)
    parser.add_argument("--fps", type=int, default=30)
    args = parser.parse_args()
    if not math.isfinite(args.duration_sec) or args.duration_sec < 1 / SAMPLE_RATE:
        parser.error("--duration-sec must describe at least one sample.")
    if bool(args.narration) != bool(args.ducking_out) or args.fps <= 0:
        parser.error("Supply --narration and --ducking-out together, with a positive FPS.")
    if args.narration:
        write_ducking(args.narration, args.ducking_out, args.fps)
    generate(args.out, args.duration_sec, args.mood)
    print(args.out)


if __name__ == "__main__":
    main()
