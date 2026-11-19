# MOGG AI — First Video Editing Prototype

Video-first cinematic editing system. First version is rule-based, not a trained AI.

## Setup (Mac)

```bash
brew install ffmpeg
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Make an edit

Record a video and save it as `samples/clip.mp4`, then run:

```bash
python main.py samples/clip.mp4 --style met_gala --output outputs/met_gala.mp4
```

Other styles: `dark_cinematic`, `classic_editorial`. Provide licensed audio with `--music music.mp3` or use `--silent`. Without either option, an original synthetic placeholder beat is generated.

Output: 540x960 H.264 MP4 with AAC audio, plus JSON shot plan.

## Tests

```bash
python -m pytest -q
```

## Architecture

- `mogg/inspector.py`: read MP4, score sampled frames for exposure, sharpness, motion.
- `mogg/director.py`: select separated strong moments; style parameters.
- `mogg/renderer.py`: apply zoom, color, fades and concatenate with FFmpeg.
- `mogg/soundtrack.py`: original synthesized beat for development only.
- `main.py`: CLI entry point.

Current limits: heuristic selection (not trained AI), no face/semantic recognition, very simple music, no true generative motion. Real footage and quality shot composition matter. Never commit private videos or others' photos without permission.
