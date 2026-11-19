"""Creative Director: choose high-scoring moments from different time regions."""
STYLES = {
    "met_gala": {"contrast": 1.15, "saturation": 0.86, "brightness": 0.02, "tempo": 112},
    "dark_cinematic": {"contrast": 1.25, "saturation": 0.69, "brightness": -0.045, "tempo": 100},
    "classic_editorial": {"contrast": 1.18, "saturation": 0.0, "brightness": 0.025, "tempo": 94},
}


def create_plan(analysis: dict, style: str = "met_gala", clip_count: int = 4,
                clip_seconds: float = 1.7) -> dict:
    if style not in STYLES:
        raise ValueError(f"Unknown style {style!r}; choose from: {', '.join(STYLES)}")
    duration = analysis["duration"]
    n = min(clip_count, max(1, int(duration / 0.9)))
    length = min(clip_seconds, max(0.8, duration / n - 0.05))
    samples = analysis["samples"]
    shots = []
    for i in range(n):
        left = duration * i / n
        right = duration * (i + 1) / n
        middle = (left + right) / 2
        candidates = [s for s in samples if left <= s["timestamp"] < right]
        best = max(candidates, key=lambda s: s["score"]) if candidates else min(
            samples, key=lambda s: abs(s["timestamp"] - middle))
        start = max(left, min(best["timestamp"] - length / 2, right - length))
        end = min(duration, start + length)
        shots.append({"start": round(start, 3), "end": round(end, 3),
                      "score": best["score"]})
    return {"style": style, "profile": STYLES[style], "shots": shots,
            "output_duration": round(sum(x["end"] - x["start"] for x in shots), 3)}
