"""Original dark-runway electronic demo beat, synthesized without copyrighted samples.

The result is a development placeholder; users should provide properly licensed
music for a polished project. The sounds are synthesized rather than copied.
"""
from pathlib import Path
import wave

import numpy as np


def make_demo_music(path: str, duration: float, bpm: int = 122, sr: int = 44100) -> None:
    """Generate a short stereo house/runway loop with drums, bass and synth stabs."""
    n = max(1, int(duration * sr))
    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)
    beat = 60.0 / bpm
    rng = np.random.default_rng(2026)

    def add(start_s: float, sample: np.ndarray, level: float = 1.0, pan: float = 0.0) -> None:
        at = round(start_s * sr)
        if at < 0 or at >= n:
            return
        end = min(n, at + len(sample))
        if end <= at:
            return
        left[at:end] += sample[:end-at] * level * (1 - max(pan, 0))
        right[at:end] += sample[:end-at] * level * (1 + min(pan, 0))

    def kick() -> np.ndarray:
        length = round(0.32 * sr)
        t = np.arange(length) / sr
        phase = 2 * np.pi * (62 * t + 75 * (1 - np.exp(-t * 40)) / 40)
        thud = np.sin(phase) * np.exp(-t * 13)
        click = rng.normal(size=length) * np.exp(-t * 185)
        return 0.68 * thud + 0.10 * click

    def snare() -> np.ndarray:
        length = round(0.22 * sr)
        t = np.arange(length) / sr
        noise = rng.normal(size=length)
        high = noise - np.convolve(noise, np.ones(20)/20, mode='same')
        return 0.24 * high * np.exp(-t * 29) + 0.13 * np.sin(2*np.pi*175*t)*np.exp(-t*24)

    def hat(open_hat: bool = False) -> np.ndarray:
        length = round((0.24 if open_hat else 0.09) * sr)
        t = np.arange(length) / sr
        noise = rng.normal(size=length)
        high = noise - np.convolve(noise, np.ones(17)/17, mode='same')
        return high * np.exp(-t * (19 if open_hat else 70)) * 0.17

    pitches = [87.31, 103.83, 77.78, 98.00]  # original four-bar minor-key progression
    beat_count = int(np.ceil(duration / beat)) + 1
    for k in range(beat_count):
        start = k * beat
        add(start, kick())
        if k % 4 in (1, 3):
            add(start, snare(), 1.0, -0.08 if k % 4 == 1 else 0.08)
        note = pitches[(k // 4) % len(pitches)]
        length = round(0.42 * beat * sr)
        t = np.arange(length) / sr
        bass = (np.sin(2*np.pi*note*t) + 0.27*np.sin(2*np.pi*2*note*t)) * np.exp(-t*6)
        add(start + 0.055, bass, 0.23)
    for k in range(int(np.ceil(duration / (beat/2))) + 1):
        start = k * beat/2
        add(start, hat(open_hat=(k % 4 == 3)), 0.40, pan=(-0.15 if k % 2 else 0.15))
    seconds = np.arange(n) / sr
    pad = (np.sin(2*np.pi*174.61*seconds)
           + 0.62*np.sin(2*np.pi*207.65*seconds + 0.7)
           + 0.48*np.sin(2*np.pi*261.63*seconds + 1.1)) / 3
    pump = (1 - 0.40*np.exp(-(seconds % beat)*11))
    left += 0.035 * pad * pump
    right += 0.035 * np.roll(pad, round(0.006*sr)) * pump
    for k in range(int(np.ceil(duration / (beat/2))) + 1):
        if k % 4 not in (1, 3):
            continue
        t = np.arange(round(0.19*sr)) / sr
        note = [349.23, 415.30, 311.13, 392][(k // 8) % 4]
        pluck = (np.sin(2*np.pi*note*t) + 0.22*np.sin(2*np.pi*note*2*t)) * np.exp(-t*24)
        add(k*beat/2, pluck, 0.09, pan=0.15 if k % 4 == 1 else -0.15)
    fade = np.minimum(1.0, np.minimum(seconds / 0.08, (duration - seconds) / 0.45)).clip(0, 1)
    stereo = np.column_stack((left, right)) * fade[:, None]
    stereo = np.tanh(stereo * 1.3)
    peak = np.max(np.abs(stereo))
    if peak > 0:
        stereo = stereo * min(0.90 / peak, 1.0)
    audio = (np.clip(stereo, -1, 1) * 32767).astype('<i2')
    with wave.open(str(Path(path)), 'wb') as f:
        f.setnchannels(2)
        f.setsampwidth(2)
        f.setframerate(sr)
        f.writeframes(audio.tobytes())
