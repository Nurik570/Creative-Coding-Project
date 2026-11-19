# MOGG AI v0.2 — Music-responsive cinematic editor

MOGG AI turns a recorded video into a vertical cinematic montage. It currently uses rule-based selection rather than trained AI.

## Setup on Mac

Install FFmpeg with Homebrew: brew install ffmpeg

Create and activate a Python virtual environment, then install requirements:

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt

## Try it with a video

Save your recording at samples/test.mov or samples/test.mp4. Run:

    python main.py samples/test.mov --style met_gala --output outputs/first_edit.mp4
    open outputs/first_edit.mp4

Available styles: met_gala, dark_cinematic, classic_editorial.

## Use your own audio and synchronize cuts

Use only a song you have the right to use in the exported video. Keep the audio file local (for example, samples/music.mp3).

    python main.py samples/test.mov --style met_gala --music samples/music.mp3 --output outputs/met_gala_music.mp4

MOGG estimates strong audio transients and adjusts clip lengths to the detected rhythmic hits. If the song has a long intro, jump to the good part:

    python main.py samples/test.mov --style dark_cinematic --music samples/music.mp3 --music-start 13.5 --output outputs/dark_edit.mp4

For songs with difficult rhythm, provide a manual BPM override:

    python main.py samples/test.mov --style met_gala --music samples/music.mp3 --music-start 13.5 --bpm 120 --output outputs/beats.mp4

For no sound: --silent. Without --music or --silent, MOGG includes the newly composed dark-runway *demo groove*.

## What's improved in v0.2

- Approximate automatic beat/onset detection; optional BPM override and music start offset.
- Brief paparazzi-style flashes on cuts.
- Animated per-frame zoom, film grain, sharpening, and vignette.
- Stronger differentiated color grades, punchier cuts.
- Audio fades and limiter.
- Saves the output MP4 and a JSON shot plan with detected beats.

## Limitations

This is an explainable rule-based prototype. Beat detection is approximate. Styles do not magically add Met Gala backgrounds or make people move in ways they never moved. User videos and audio are excluded by .gitignore. Do not commit copyrighted music, others' private footage, or secrets.

## Tests

    python -m pytest -q
