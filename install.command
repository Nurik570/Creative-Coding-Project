#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:$PATH"
[[ "$(uname -s)" == Darwin ]] || { echo 'This installer must run on macOS.'; exit 1; }
if pgrep -x MOGG >/dev/null; then echo 'Quit MOGG AI first, then run this installer again.'; exit 1; fi
if ! xcode-select -p >/dev/null 2>&1 || ! xcrun --find swiftc >/dev/null 2>&1; then
  echo 'Apple Command Line Tools are needed once. Run: xcode-select --install'; echo 'After installation completes, rerun this installer.'; exit 1
fi
for cmd in python3 ffmpeg ffprobe; do
  if ! command -v "$cmd" >/dev/null; then echo "Missing $cmd. With Homebrew: brew install python ffmpeg"; exit 1; fi
done
SUPPORT="$HOME/Library/Application Support/MOGG AI"
APP="$HOME/Applications/MOGG AI.app"
mkdir -p "$HOME/Applications" "$SUPPORT/music" "$SUPPORT/outputs" "$SUPPORT/cache" "$SUPPORT/captures"
if [[ ! -x "$SUPPORT/.venv/bin/python" ]]; then
  echo '[1/5] Creating isolated Python environment'; python3 -m venv "$SUPPORT/.venv"
fi
PY="$SUPPORT/.venv/bin/python"
if ! "$PY" "$PWD/engine/diagnostics.py" >/dev/null 2>&1; then
  echo '[2/5] Installing NumPy and compatible OpenCV 4'; "$PY" -m pip install -r engine/requirements.txt
fi
"$PY" "$PWD/engine/diagnostics.py"
# Optional typography enhancement; an OpenCV fallback is built in.
if ! "$PY" -c 'import PIL' >/dev/null 2>&1; then
  "$PY" -m pip install --timeout 10 --retries 1 --only-binary=:all: 'Pillow>=10,<14' || echo 'Pillow unavailable; using built-in title lettering.'
fi
# Import the existing music library without overwriting any files.
"$PY" - "$SUPPORT/music" <<'PY'
from pathlib import Path
import sys, shutil
home=Path.home(); dest=Path(sys.argv[1]); count=0
for old in [home/'Downloads/MOGG_VELOCITY/music',home/'Downloads/MOGG_IMPACT/music',home/'Downloads/MOGG_LIVE/music',home/'HKUST/Creative-Coding-Project/samples']:
    if not old.is_dir(): continue
    for p in old.iterdir():
        if p.is_file() and p.suffix.lower() in {'.mp3','.wav','.m4a','.aac','.flac','.ogg'} and not (dest/p.name).exists():
            shutil.copy2(p,dest/p.name);count+=1
print(f'[3/5] Imported {count} soundtrack(s); existing files preserved.')
PY
# Build into a temporary bundle; only replace a previous release after a successful compile/sign.
STAGING="$(mktemp -d "$SUPPORT/build.XXXXXX")"
trap 'rm -rf "$STAGING"' EXIT
BUNDLE="$STAGING/MOGG AI.app"
mkdir -p "$BUNDLE/Contents/MacOS" "$BUNDLE/Contents/Resources/engine"
cp mac/Info.plist "$BUNDLE/Contents/Info.plist"
cp assets/logo.png assets/marquee.png assets/MOGG.icns "$BUNDLE/Contents/Resources/"
cp -R assets/portraits "$BUNDLE/Contents/Resources/portraits"
cp -R assets/poses "$BUNDLE/Contents/Resources/poses"
cp engine/mogg.py engine/premiere.py engine/score.py engine/diagnostics.py "$BUNDLE/Contents/Resources/engine/"
/usr/bin/plutil -lint "$BUNDLE/Contents/Info.plist"
echo '[4/5] Compiling native macOS app'
xcrun swiftc -module-cache-path "$STAGING/module-cache" -swift-version 5 -parse-as-library -O -target "$(uname -m)-apple-macos13.0" mac/MOGG.swift -framework AppKit -framework AVFoundation -framework CoreGraphics -framework CoreMedia -framework QuartzCore -o "$BUNDLE/Contents/MacOS/MOGG"
/usr/bin/codesign --force --sign - "$BUNDLE"
/usr/bin/codesign --verify --strict "$BUNDLE"
if [[ -e "$APP" ]]; then
  BACKUP="$SUPPORT/previous-$(date +%Y%m%d-%H%M%S)-MOGG AI.app"
  mv "$APP" "$BACKUP"
  echo "Previous version saved: $BACKUP"
fi
mv "$BUNDLE" "$APP"
echo '[5/5] Installed in ~/Applications/MOGG AI.app'
echo "Music and sessions: $SUPPORT"
if ! open "$APP"; then
  echo "Automatic launch was unavailable. Open MOGG AI from your Applications folder."
fi
