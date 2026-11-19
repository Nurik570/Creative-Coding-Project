"""Detect rhythmic transients in a licensed audio track using FFmpeg and NumPy.

Approximate onset detection; BPM override helps with complex music or slow intros.
"""
from pathlib import Path
import shutil
import subprocess

import numpy as np


def detect_beats(music_path: str, music_start: float = 0.0,
                 seconds: float = 20.0, bpm: float | None = None) -> list[float]:
    """Return beat positions in seconds relative to the selected music excerpt."""
    if music_start < 0:
        raise ValueError("Music start must be >= 0")
    if bpm is not None:
        if not 40 <= bpm <= 240:
            raise ValueError("BPM must be between 40 and 240")
        period = 60.0 / bpm
        return [round(float(t), 3) for t in np.arange(0, seconds + period, period)]
    if not Path(music_path).is_file():
        raise FileNotFoundError(f"Music file not found: {music_path}")
    if not shutil.which("ffmpeg"):
        raise RuntimeError("FFmpeg not found. Run: brew install ffmpeg")
    sample_rate = 11025
    command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", str(music_start),
               "-i", music_path, "-t", str(seconds), "-vn", "-ac", "1", "-ar",
               str(sample_rate), "-f", "f32le", "pipe:1"]
    result = subprocess.run(command, capture_output=True)
    if result.returncode:
        raise ValueError("Cannot decode soundtrack: " + result.stderr.decode(errors="replace")[-700:])
    audio = np.frombuffer(result.stdout, dtype="<f4")
    hop = 256
    if audio.size < hop * 10:
        return []
    audio = audio[:audio.size // hop * hop].reshape(-1, hop)
    energy = np.sqrt(np.mean(audio * audio, axis=1) + 1e-10)
    smooth = np.convolve(energy, np.ones(8) / 8, mode="same")
    rise = np.maximum(0.0, energy - smooth) + np.maximum(0.0, np.diff(energy, prepend=0))
    high = rise[rise > 1e-5]
    if high.size < 3:
        return []
    threshold = max(float(np.quantile(high, 0.7)), float(np.max(rise)) * 0.14)
    peaks = []
    minimum_gap = max(1, int(0.27 * sample_rate / hop))
    for i in range(2, len(rise) - 2):
        if rise[i] < threshold or rise[i] != max(rise[i-2:i+3]):
            continue
        if peaks and i - peaks[-1] < minimum_gap:
            if rise[i] > rise[peaks[-1]]:
                peaks[-1] = i
        else:
            peaks.append(i)
    return [round(p * hop / sample_rate, 3) for p in peaks]


def synchronized_lengths(beat_times: list[float], count: int,
                         nominal: float = 1.7, maximum: float = 2.3) -> list[float]:
    """Pick shot lengths with boundaries near musical transients where possible."""
    if count < 1:
        return []
    chosen = [0.0]
    for _ in range(count):
        ideal = chosen[-1] + nominal
        candidates = [b for b in beat_times if
                      chosen[-1] + max(0.8, nominal * 0.65) <= b <= chosen[-1] + maximum]
        new = min(candidates, key=lambda b: abs(b - ideal)) if candidates else ideal
        chosen.append(new)
    return [round(chosen[i+1] - chosen[i], 3) for i in range(count)]
