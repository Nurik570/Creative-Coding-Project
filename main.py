"""MOGG AI v0.2 — music-responsive video-first cinematic editor."""
import argparse
import json
from pathlib import Path
from mogg.inspector import inspect
from mogg.director import STYLES, create_plan
from mogg.beats import detect_beats, synchronized_lengths
from mogg.renderer import render


def main() -> None:
    parser = argparse.ArgumentParser(description="MOGG AI — cinematic video editor")
    parser.add_argument("video", help="Input MP4/MOV")
    parser.add_argument("--style", choices=STYLES.keys(), default="met_gala")
    parser.add_argument("--output", default="outputs/mogg_edit.mp4")
    parser.add_argument("--music", help="Licensed soundtrack in MP3/WAV/M4A")
    parser.add_argument("--music-start", type=float, default=0.0,
                        help="Seconds to skip in soundtrack, e.g. to start at the drop")
    parser.add_argument("--bpm", type=float, default=None,
                        help="Optional manual BPM override for beat alignment")
    parser.add_argument("--silent", action="store_true", help="No soundtrack")
    args = parser.parse_args()
    if args.silent and args.music:
        parser.error("Choose either --music or --silent")
    if args.music_start < 0:
        parser.error("--music-start must not be negative")
    if args.bpm is not None and not 40 <= args.bpm <= 240:
        parser.error("--bpm must be 40–240")

    print("MOGG / Inspecting footage...")
    analysis = inspect(args.video)
    print(f"Video: {analysis['duration']:.1f}s, {analysis['width']}x{analysis['height']} at {analysis['fps']}fps")
    n = min(4, max(1, int(analysis['duration'] / 0.9)))
    beat_times = []
    lengths = None
    if args.music:
        print("MOGG / Listening for beats...")
        beat_times = detect_beats(args.music, args.music_start, bpm=args.bpm)
        lengths = synchronized_lengths(beat_times, n)
        print(f"MOGG / Found {len(beat_times)} audio transients; aligning cuts")
    plan = create_plan(analysis, args.style, shot_lengths=lengths)
    print("MOGG / Shots:", [(s['start'], s['end']) for s in plan['shots']])
    dest = Path(args.output)
    dest.parent.mkdir(parents=True, exist_ok=True)
    print("MOGG / Rendering with effects...")
    result = render(args.video, plan, args.output, args.music, not args.silent, music_start=args.music_start)
    dest.with_suffix(".json").write_text(json.dumps({
        "analysis": {k: v for k, v in analysis.items() if k != "samples"},
        "plan": plan, "audio_beats": beat_times, "music_start": args.music_start
    }, indent=2))
    print("MOGG / Done:", result)


if __name__ == "__main__":
    main()
