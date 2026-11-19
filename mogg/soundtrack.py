"""Original synthesized placeholder soundtrack for testing (not commercial music)."""
from pathlib import Path
import wave
import numpy as np


def make_demo_music(path: str, duration: float, bpm: int = 112, sr: int = 22050) -> None:
    count = int(duration * sr)
    x = np.zeros(count, dtype=np.float64)
    beat = 60.0 / bpm
    for i, start_s in enumerate(np.arange(0, duration, beat)):
        p = int(start_s * sr)
        length = min(int(0.21 * sr), count - p)
        if length <= 0:
            break
        t = np.arange(length) / sr
        kick = np.sin(2 * np.pi * (88 * t - 42 * t * t)) * np.exp(-t * 22)
        x[p:p + length] += (0.42 if i % 4 == 0 else 0.28) * kick
        if i % 2:
            rng = np.random.default_rng(i)
            x[p:p + length] += 0.10 * rng.normal(size=length) * np.exp(-t * 40)
    t = np.arange(count) / sr
    pad = sum(np.sin(2 * np.pi * f * t + 0.13) for f in (110, 164.81, 220)) / 3
    fade = np.minimum(1.0, np.minimum(t, duration - t) / 0.4).clip(0, 1)
    x = np.tanh((x + 0.095 * pad) * 1.2) * fade * 0.8
    out = (np.clip(x, -1, 1) * 32767).astype('<i2')
    with wave.open(str(Path(path)), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(out.tobytes())
