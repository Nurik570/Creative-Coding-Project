"""Rule-based Creative Director: pick visual moments and per-style render cues."""
STYLES = {
    "met_gala": {"contrast": 1.17, "saturation": 0.89, "brightness": 0.025, "tempo": 112,
                 "grain": 4, "vignette": "PI/5", "flash": 0.72},
    "dark_cinematic": {"contrast": 1.29, "saturation": 0.74, "brightness": -0.04, "tempo": 100,
                       "grain": 6, "vignette": "PI/4", "flash": 0.52},
    "classic_editorial": {"contrast": 1.20, "saturation": 0.0, "brightness": 0.02, "tempo": 94,
                          "grain": 9, "vignette": "PI/6", "flash": 0.4},
}


def create_plan(analysis: dict, style: str = "met_gala", clip_count: int = 4,
                clip_seconds: float = 1.7, shot_lengths: list[float] | None = None) -> dict:
    if style not in STYLES:
        raise ValueError(f"Unknown style {style!r}; choose from: {', '.join(STYLES)}")
    duration = analysis["duration"]
    n = min(clip_count, max(1, int(duration / 0.9)))
    max_length = max(0.45, duration / n - 0.05)
    length = min(clip_seconds, max_length)
    samples = analysis["samples"]
    shots = []
    for i in range(n):
        left = duration * i / n
        right = duration * (i + 1) / n
        middle = (left + right) / 2
        candidates = [s for s in samples if left <= s["timestamp"] < right]
        best = max(candidates, key=lambda s: s["score"]) if candidates else min(
            samples, key=lambda s: abs(s["timestamp"] - middle))
        desired = shot_lengths[i] if shot_lengths is not None and i < len(shot_lengths) else length
        shot_len = min(max_length, max(0.45, desired))
        start = max(left, min(best["timestamp"] - shot_len / 2, right - shot_len))
        end = min(duration, start + shot_len)
        shots.append({"start": round(start, 3), "end": round(end, 3),
                      "score": best["score"]})
    return {"style": style, "profile": STYLES[style], "shots": shots,
            "output_duration": round(sum(x["end"] - x["start"] for x in shots), 3)}
