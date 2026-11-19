"""Run with: python main.py samples/clip.mp4 --style met_gala"""
import argparse
import json
from pathlib import Path
from mogg.inspector import inspect
from mogg.director import STYLES, create_plan
from mogg.renderer import render


def main() -> None:
    parser = argparse.ArgumentParser(description='MOGG AI — cinematic editor')
    parser.add_argument('video', help='Input video (MP4/MOV)')
    parser.add_argument('--style', choices=STYLES.keys(), default='met_gala')
    parser.add_argument('--output', default='outputs/mogg_edit.mp4')
    parser.add_argument('--music', help='Optional soundtrack (MP3/WAV) with permission')
    parser.add_argument('--silent', action='store_true', help='Skip demo beat')
    args = parser.parse_args()
    print('MOGG / Inspecting footage...')
    analysis = inspect(args.video)
    print(f"Video: {analysis['duration']:.1f}s, {analysis['width']}x{analysis['height']} at {analysis['fps']}fps")
    plan = create_plan(analysis, args.style)
    print('MOGG / Planned shots:', [(s['start'], s['end']) for s in plan['shots']])
    dest = Path(args.output)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.with_suffix('.json').write_text(json.dumps(
        {'analysis': {k:v for k,v in analysis.items() if k != 'samples'}, 'plan': plan}, indent=2))
    print('MOGG / Rendering...')
    result = render(args.video, plan, args.output, args.music, not args.silent)
    print('MOGG / Done:', result)


if __name__ == '__main__':
    main()
