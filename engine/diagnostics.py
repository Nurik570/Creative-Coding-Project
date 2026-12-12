"""Small preflight invoked by the native app; no camera permissions needed."""
import shutil
import subprocess
import sys
try:
    import numpy as np
    import cv2
    assert cv2.__version__.startswith('4.'), 'OpenCV 4 required'
    assert hasattr(cv2, 'CascadeClassifier'), 'Face detector unavailable'
    for command in ('ffmpeg','ffprobe'):
        if not shutil.which(command): raise RuntimeError(f'{command} missing. Install with brew install ffmpeg')
    result=subprocess.run(['ffmpeg','-hide_banner','-encoders'],capture_output=True,text=True,check=True)
    if 'libx264' not in result.stdout or ' aac ' not in result.stdout:
        raise RuntimeError('FFmpeg needs H.264 (libx264) and AAC encoders')
    print(f'OK: Python {sys.version.split()[0]} / OpenCV {cv2.__version__} / NumPy {np.__version__} / FFmpeg')
except Exception as exc:
    print(str(exc));raise SystemExit(1)

if len(sys.argv)>2:
    from pathlib import Path
    from mogg import MusicDirector, EDIT_SECONDS
    library, cache = map(Path,sys.argv[1:3]); director=MusicDirector(); count=0; skipped=[]
    for p in sorted(library.iterdir()):
        if not p.is_file() or p.suffix.lower() not in {'.mp3','.wav','.m4a','.aac','.flac','.mp4','.ogg'}: continue
        try:
            song=director.cached(p,EDIT_SECONDS,cache)
            if song['duration']<10: raise ValueError('too short')
            count+=1
        except Exception: skipped.append(p.name)
    print(f'{count} usable music tracks prepared. ' + ('Original synthesized fallback available.' if count==0 else 'Rotation ready.'))
    if skipped: print('Skipped: '+', '.join(skipped)[:300])
