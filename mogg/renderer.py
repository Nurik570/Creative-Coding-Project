"""FFmpeg renderer. Normalize clips, color them, apply zoom/fades, and concatenate."""
import shutil
import subprocess
import tempfile
from pathlib import Path
from .soundtrack import make_demo_music


def _run(args: list[str]) -> None:
    proc = subprocess.run(args, capture_output=True, text=True)
    if proc.returncode:
        raise RuntimeError(f"FFmpeg error:\n{proc.stderr[-2500:]}")


def render(video_path: str, plan: dict, output: str, music_path: str | None = None,
           demo_music: bool = True, resolution: tuple[int, int] = (540, 960)) -> str:
    if not shutil.which('ffmpeg'):
        raise RuntimeError('FFmpeg not installed. On macOS run: brew install ffmpeg')
    out = Path(output).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    W, H = resolution
    if W % 2 or H % 2:
        raise ValueError('Width and height must be even')
    cfg = plan['profile']
    with tempfile.TemporaryDirectory(prefix='mogg_') as td:
        clips = []
        for i, shot in enumerate(plan['shots']):
            length = max(0.1, shot['end'] - shot['start'])
            target = Path(td) / f'shot_{i:03d}.mp4'
            frames = max(1, round(length * 30))
            zoom = f"1+0.06*n/{frames}"
            vf = (
                f"fps=30,scale={W}:{H}:force_original_aspect_ratio=increase,"
                f"crop=iw/({zoom}):ih/({zoom}):(iw-out_w)/2:(ih-out_h)/2,"
                f"scale={W}:{H},setsar=1,"
                f"eq=contrast={cfg['contrast']}:saturation={cfg['saturation']}:brightness={cfg['brightness']},"
                f"fade=t=in:st=0:d=0.12,fade=t=out:st={max(0, length-0.15):.3f}:d=0.15,"
                f"format=yuv420p"
            )
            _run(['ffmpeg','-hide_banner','-loglevel','error','-y',
                  '-ss',str(shot['start']),'-i',video_path,'-t',f'{length:.3f}',
                  '-an','-vf',vf,'-r','30','-c:v','libx264','-preset','veryfast',
                  '-crf','24','-pix_fmt','yuv420p',str(target)])
            clips.append(target)
        concat_file = Path(td) / 'list.txt'
        concat_file.write_text(''.join(f"file '{c.as_posix()}'\n" for c in clips))
        silent = Path(td) / 'silent.mp4'
        _run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','concat','-safe','0',
              '-i',str(concat_file),'-c','copy',str(silent)])
        if music_path is None and demo_music:
            music_path = str(Path(td) / 'music.wav')
            make_demo_music(music_path, plan['output_duration'], cfg['tempo'])
        if music_path:
            if not Path(music_path).is_file():
                raise FileNotFoundError(f'Music not found: {music_path}')
            _run(['ffmpeg','-hide_banner','-loglevel','error','-y','-i',str(silent),
                  '-stream_loop','-1','-i',str(music_path),'-map','0:v:0','-map','1:a:0',
                  '-c:v','copy','-c:a','aac','-b:a','160k','-t',str(plan['output_duration']),
                  '-movflags','+faststart',str(out)])
        else:
            shutil.copy2(silent, out)
    return str(out)
