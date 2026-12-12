# MOGG AI Premiere 1.8

Everyone deserves an edit. A local, native Mac exhibition by Mukashov Nurazim and Shixin Dong for HKUST(GZ) Creative Coding.

## Install

Quit MOGG AI, unzip this release, and double-click `install.command`. Alternatively, type `bash ` in Terminal, drag the extracted installer into the window, and press Return. The installer builds and signs the app locally. It backs up the prior app in Application Support before replacing it. The installed path is still `~/Applications/MOGG AI.app`. Requirements are the Apple Command Line Tools, Python 3, FFmpeg, and ffprobe. The existing Python environment, music and sessions carry forward. Recordings and recovery copies remain on the local machine until deleted.

## Exhibition

Select the audience display from the operator’s ellipsis menu, then select Begin. At consent, choose Men, Women, or Anyone for the celebrity draw. After consent, the participant follows six illustrated English directions over 24 seconds. The mirrored camera portrait occupies the center of the Mac display. The audience sees directions, the film, then a randomly selected celebrity from the selected pool (not a facial similarity result). The finished film plays through one audio output. Replay and Next participant appear on the operator screen. Flashes are off by default.

Before doors open, do one complete take with the actual projector and speakers. Use extended display with the lid open. The operator menu includes camera selection, consent-based video import, retry, open in external player, music refresh and current-session deletion. Outputs and recovery copies live under `~/Library/Application Support/MOGG AI/outputs`. Imported videos keep their original orientation.

## Picture and music

Premiere 1.8 uses a close crop of the original emblem on both welcome screens. The source artwork and Dock icon are included. Native controls and pose illustrations sit outside the operator portrait. Rendering and the style reveal have their own centered typography.

The welcome screen shows the emblem, motto and Begin button. Capture progress appears during recording. A setup failure still appears on the operator display.

Shots follow the take in chronological order. Playback stays at the recorded speed unless an isolated movement peak falls close enough to an audio accent for a small retime. The upper speed limit for that adjustment is 1.30×. The crop anticipates the first downbeat. The edit follows lateral movement through a whip, assigns a brief RGB split to an accent, and adds lens pulses inside longer shots. Low-colour footage receives a cool-shadow, warm-highlight grade.

After the film, the draw settles on a full-bleed portrait with the name below the eyes. The gallery contains 12 offline portraits. Sources are listed in assets/portraits/CREDITS.txt.

## Music

The app rotates usable local audio in `~/Library/Application Support/MOGG AI/music`. Use music you have permission to use. The offline synthesized fallback works with an empty music folder. Commercial tracks are not bundled. The portrait source links are in `assets/portraits/CREDITS.txt`; redistribution rights have not been verified. Keep distribution restricted until permissions are confirmed.

## Implementation and checks

Swift/AppKit and AVFoundation handle capture, consent and playback. Python/OpenCV samples motion and approximate face and smile cues. The local rule-based planner chooses an aesthetic reference and an opening dedication. FFmpeg encodes and checks the film.

Run `bash verify.command` from the extracted folder to check dependencies, run the regression suite and render three temporary films. See TEST_RESULTS.txt for the original exhibition release checks and cleanup verification status.

## Development attribution

Developed by Mukashov Nurazim and Shixin Dong with AI-assisted coding (OpenAI Codex). See the course documentation for the team’s specific contributions and external resources.
