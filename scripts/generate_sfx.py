#!/usr/bin/env python3
"""Generate ten deterministic procedural WAV sound effects (mono 44.1 kHz PCM)."""

import argparse
import math
import random
import struct
import wave
from pathlib import Path

SAMPLE_RATE = 44_100
TAU = 2 * math.pi


def write_wav(path: Path, samples: list[float], peak: float) -> None:
    max_amp = max((abs(s) for s in samples), default=1.0) or 1.0
    gain = peak * 32767 / max_amp
    pcm = struct.pack(f"<{len(samples)}h", *(max(-32768, min(32767, round(s * gain))) for s in samples))
    with wave.open(str(path), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(SAMPLE_RATE)
        file.writeframes(pcm)


def glide_phase(time: float, base: float, span: float, rate: float) -> float:
    """Integral of an exponentially falling frequency, expressed in radians."""
    return TAU * (base * time + span * -math.expm1(-rate * time) / rate)


def edge_gain(time: float, duration: float, attack: float, release: float) -> float:
    return min(1.0, time / max(attack, 1e-6), max(0.0, (duration - time) / max(release, 1e-6)))


def mix_at(buf: list[float], part: list[float], offset_sec: float, gain: float = 1.0) -> None:
    start = round(offset_sec * SAMPLE_RATE)
    for idx, val in enumerate(part):
        pos = start + idx
        if 0 <= pos < len(buf):
            buf[pos] += val * gain


def whoosh(rng: random.Random, duration: float = 0.45) -> list[float]:
    length = round(duration * SAMPLE_RATE)
    low = slow = 0.0
    samples = []
    for i in range(length):
        progress = i / max(1, length - 1)
        arch = math.sin(math.pi * progress)
        noise = rng.uniform(-1, 1)
        low += (0.035 + 0.33 * arch) * (noise - low)
        slow += 0.018 * (noise - slow)
        samples.append((low - slow) * arch ** 2)
    return samples


def flash_hit(rng: random.Random, duration: float = 0.55) -> list[float]:
    samples = []
    for i in range(round(duration * SAMPLE_RATE)):
        t = i / SAMPLE_RATE
        low = math.sin(glide_phase(t, 48, 95, 19)) * math.exp(-t * 11) * 0.68
        air = rng.uniform(-1, 1) * math.exp(-t * 31) * 0.21
        tone = math.sin(TAU * 1480 * t) * math.exp(-t * 28) * 0.13
        samples.append((low + air + tone) * edge_gain(t, duration, 0.0035, 0.032))
    return samples


def ui_pop(duration: float = 0.14) -> list[float]:
    samples = []
    for i in range(round(duration * SAMPLE_RATE)):
        t = i / SAMPLE_RATE
        tone = math.sin(glide_phase(t, 440, 500, 34))
        samples.append(tone * math.exp(-t * 36) * edge_gain(t, duration, 0.004, 0.017))
    return samples


def bass_drop(duration: float = 0.9) -> list[float]:
    samples = []
    for i in range(round(duration * SAMPLE_RATE)):
        t = i / SAMPLE_RATE
        tone = math.sin(glide_phase(t, 35, 89, 9))
        samples.append(tone * math.exp(-t * 5.2) * edge_gain(t, duration, 0.018, 0.085))
    return samples


def clang(rng: random.Random, f0: float = 520.0, duration: float = 0.95) -> list[float]:
    """Metallic impact clang with inharmonic partials and low body thud."""
    partials = [(1.0, 1.0, 5.0), (2.76, 0.6, 7.0), (5.4, 0.4, 10.0), (8.9, 0.25, 14.0), (1.5, 0.5, 6.0)]
    prev_n = 0.0
    samples = []
    for i in range(round(duration * SAMPLE_RATE)):
        t = i / SAMPLE_RATE
        ring = sum(amp * math.sin(TAU * f0 * ratio * t + idx) * math.exp(-t * decay)
                   for idx, (ratio, amp, decay) in enumerate(partials))
        raw = rng.uniform(-1, 1)
        hp_noise = raw - prev_n
        prev_n = raw * 0.85
        thud = math.sin(glide_phase(t, 68, 120, 26)) * math.exp(-t * 14) * 0.65
        val = ring * 0.42 + hp_noise * math.exp(-t * 55) * 0.38 + thud
        samples.append(val * edge_gain(t, duration, 0.002, 0.06))
    return samples


def sparkle(duration: float = 0.72) -> list[float]:
    """Four-note ascending shimmer chime arpeggio for payoff reveals."""
    out = [0.0] * round(duration * SAMPLE_RATE)
    notes = [2093.0, 2637.0, 3136.0, 4186.0]
    note_dur = 0.45
    for idx, freq in enumerate(notes):
        part = []
        for i in range(round(note_dur * SAMPLE_RATE)):
            t = i / SAMPLE_RATE
            sig = (
                math.sin(TAU * freq * t)
                + 0.45 * math.sin(TAU * freq * 2.01 * t)
                + 0.22 * math.sin(TAU * freq * 3.0 * t)
            )
            part.append(sig * math.exp(-t * 7.0) * edge_gain(t, note_dur, 0.003, 0.04))
        mix_at(out, part, idx * 0.055, 0.45)
    return out


def tick(rng: random.Random, duration: float = 0.045) -> list[float]:
    """Crisp step / data counter click."""
    prev_n = 0.0
    samples = []
    for i in range(round(duration * SAMPLE_RATE)):
        t = i / SAMPLE_RATE
        raw = rng.uniform(-1, 1)
        snap = (raw - prev_n) * math.exp(-t * 180) * 0.65
        prev_n = raw * 0.9
        ping = math.sin(TAU * 2400 * t) * math.exp(-t * 150) * 0.45
        samples.append((snap + ping) * edge_gain(t, duration, 0.001, 0.006))
    return samples


def boing(duration: float = 0.48) -> list[float]:
    """Playful cartoon spring / rubber pin-drop bounce."""
    samples = []
    phase = 0.0
    for i in range(round(duration * SAMPLE_RATE)):
        t = i / SAMPLE_RATE
        freq = 220.0 * (1.0 + 0.35 * math.sin(TAU * 9.0 * t) * math.exp(-t * 3.0)) * (1.0 + t * 0.85)
        phase += TAU * freq / SAMPLE_RATE
        samples.append(math.sin(phase) * math.exp(-t * 5.2) * edge_gain(t, duration, 0.005, 0.05))
    return samples


def heartbeat(rng: random.Random, duration: float = 0.78) -> list[float]:
    """Two-pulse suspense heartbeat sub thump."""
    out = [0.0] * round(duration * SAMPLE_RATE)
    for delay, f0, amp in ((0.0, 56.0, 1.0), (0.22, 50.0, 0.72)):
        pulse_dur = 0.30
        pulse = []
        for i in range(round(pulse_dur * SAMPLE_RATE)):
            t = i / SAMPLE_RATE
            sub = math.sin(glide_phase(t, f0 * 0.6, f0 * 1.4, 24)) * math.exp(-t * 13)
            air = rng.uniform(-1, 1) * math.exp(-t * 42) * 0.12
            pulse.append((sub + air) * edge_gain(t, pulse_dur, 0.006, 0.04))
        mix_at(out, pulse, delay, amp)
    return out


def riser(rng: random.Random, duration: float = 1.8) -> list[float]:
    """Exponential tension sweep build-up leading into major cuts."""
    samples = []
    phase = 0.0
    lp = 0.0
    for i in range(round(duration * SAMPLE_RATE)):
        t = i / SAMPLE_RATE
        p = t / duration
        freq = 180.0 * (2.0 ** (p * 2.5))
        phase += TAU * freq / SAMPLE_RATE
        noise = rng.uniform(-1, 1)
        lp += (0.04 + 0.25 * p) * (noise - lp)
        sig = math.sin(phase) * 0.45 + lp * 0.55 * p
        samples.append(sig * (p ** 1.8) * edge_gain(t, duration, 0.02, 0.03))
    return samples


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("public/sfx"))
    output = parser.parse_args().out
    output.mkdir(parents=True, exist_ok=True)

    rng = random.Random(42)
    assets = (
        ("whoosh.wav", whoosh(rng), 0.78),
        ("flash_hit.wav", flash_hit(rng), 0.82),
        ("ui_pop.wav", ui_pop(), 0.72),
        ("bass_drop.wav", bass_drop(), 0.78),
        ("clang.wav", clang(rng), 0.82),
        ("sparkle.wav", sparkle(), 0.75),
        ("tick.wav", tick(rng), 0.68),
        ("boing.wav", boing(), 0.74),
        ("heartbeat.wav", heartbeat(rng), 0.80),
        ("riser.wav", riser(rng), 0.76),
    )
    for filename, samples, peak in assets:
        write_wav(output / filename, samples, peak)
    print(f"Generated {len(assets)} WAV sound effects in {output}.")


if __name__ == "__main__":
    main()
