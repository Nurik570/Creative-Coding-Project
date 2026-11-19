"""Explainable video inspection using OpenCV. Not a trained AI model."""
from pathlib import Path
import cv2
import numpy as np


def inspect(video_path: str, sample_interval: float = 0.35) -> dict:
    source = Path(video_path)
    if not source.is_file():
        raise FileNotFoundError(f"Video file not found: {source}")
    cap = cv2.VideoCapture(str(source))
    try:
        if not cap.isOpened():
            raise ValueError(f"Cannot open video: {source}")
        fps = float(cap.get(cv2.CAP_PROP_FPS))
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if fps <= 0 or frame_count <= 0 or width <= 0 or height <= 0:
            raise ValueError("Video has missing or invalid metadata")
        duration = frame_count / fps
        if duration < 1.1:
            raise ValueError("Please provide video at least 1.1 seconds long")
        timestamps = np.arange(0, max(0.01, duration - 0.1), sample_interval)
        raw = []
        previous = None
        for t in timestamps:
            cap.set(cv2.CAP_PROP_POS_MSEC, float(t * 1000))
            ok, frame = cap.read()
            if not ok:
                continue
            small = cv2.resize(frame, (320, max(1, round(320 * height / width))))
            gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
            sharp = float(cv2.Laplacian(gray, cv2.CV_64F).var())
            brightness = float(gray.mean())
            motion = float(np.mean(cv2.absdiff(gray, previous))) if previous is not None else 0.0
            previous = gray
            exposure = max(0.0, 1.0 - abs(brightness - 125) / 125)
            clarity = min(sharp / 250.0, 1.0)
            movement = min(motion / 35.0, 1.0)
            score = round(0.48 * clarity + 0.34 * exposure + 0.18 * movement, 4)
            raw.append({"timestamp": round(float(t), 3), "score": score,
                        "sharpness": round(sharp, 2), "brightness": round(brightness, 2),
                        "motion": round(motion, 2)})
        if not raw:
            raise ValueError("No decodable frames found")
        return {"source": str(source.absolute()), "fps": round(fps, 3),
                "width": width, "height": height, "duration": round(duration, 3),
                "samples": raw}
    finally:
        cap.release()
