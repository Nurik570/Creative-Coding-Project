"""FFmpeg renderer with editorial push-ins, beat flashes, grain and soundtrack."""
import shutil
import subprocess
import tempfile
from pathlib import Path
from .soundtrack import make_demo_music


def _run(args: list[str]) -> None:
    proc = subprocess.run(args, capture_output=True, text=True)
    if proc.returncode:
        raise RuntimeError(f"FFmpeg error:\n{proc.stderr[-2500:]}")


def _visual_filters(width: int, height: int, length: float, frames: int, i: int,
                    style: dict) -> str:
    # Alternate zoom-in and zoom-out; zoompan animates every rendered frame.
    zoom = "min(1.08,1.01+0.0008*on)" if i % 2 == 0 else "max(1.01,1.08-0.0008*on)"
    vf = [
        "fps=30",
        f"scale={width*2}:{height*2}:force_original_aspect_ratio=increase",
        f"crop={width*2}:{height*2}",
        (f"zoompan=z='{zoom}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
         f":d=1:s={width}x{height}:fps=30"),
        f"eq=contrast={style['contrast']}:saturation={style['saturation']}:brightness={style['brightness']}",
        f"vignette={style['vignette']}",
        "unsharp=3:3:0.3:3:3:0",
        f"noise=alls={style['grain']}:allf=t+u",
    ]
    if i > 0:
        vf.append(f"drawbox=x=0:y=0:w=iw:h=ih:color=white@{style['flash']}:t=fill:enable='lt(t,0.067)'")
    else:
        vf.append("fade=t=in:st=0:d=0.12")
    if i == frames - 1:
        vf.append(f"fade=t=out:st={max(0.0,length-0.25):.3f}:d=0.25")
    vf.append("format=yuv420p")
    return ",".join(vf)


def render(video_path: str, plan: dict, output: str, music_path: str | None = None,
           demo_music: bool = True, resolution: tuple[int, int] = (540, 960),
           music_start: float = 0.0) -> str:
    if not shutil.which("ffmpeg"):
        raise RuntimeError("FFmpeg not installed. On macOS run: brew install ffmpeg")
    if music_start < 0:
        raise ValueError("Music start must be >= 0")
    out = Path(output).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    width, height = resolution
    if width % 2 or height % 2:
        raise ValueError("Width and height must be even")
    cfg = plan["profile"]
    with tempfile.TemporaryDirectory(prefix="mogg_") as td:
        clips = []
        count = len(plan["shots"])
        for i, shot in enumerate(plan["shots"]):
            length = max(0.1, shot["end"] - shot["start"])
            target = Path(td) / f"shot_{i:03d}.mp4"
            vf = _visual_filters(width, height, length, count, i, cfg)
            _run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                  "-ss", str(shot["start"]), "-i", video_path, "-t", f"{length:.3f}",
                  "-an", "-vf", vf, "-r", "30", "-c:v", "libx264", "-preset", "veryfast",
                  "-crf", "23", "-pix_fmt", "yuv420p", str(target)])
            clips.append(target)
        concat_file = Path(td) / "list.txt"
        concat_file.write_text("".join(f"file '{c.as_posix()}'\n" for c in clips))
        silent = Path(td) / "silent.mp4"
        _run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0",
              "-i", str(concat_file), "-c", "copy", str(silent)])
        if music_path is None and demo_music:
            music_path = str(Path(td) / "music.wav")
            make_demo_music(music_path, plan["output_duration"], cfg["tempo"])
        if music_path:
            if not Path(music_path).is_file():
                raise FileNotFoundError(f"Music not found: {music_path}")
            duration = plan["output_duration"]
            fade_start = max(0.0, duration - 0.45)
            filters = (f"volume=0.85,afade=t=in:st=0:d=0.06,"
                       f"afade=t=out:st={fade_start:.3f}:d={min(0.45,duration):.3f},"
                       "alimiter=limit=0.95")
            _run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(silent),
                  "-stream_loop", "-1", "-ss", str(music_start), "-i", str(music_path),
                  "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-af", filters,
                  "-c:a", "aac", "-b:a", "192k", "-t", str(duration), "-shortest",
                  "-movflags", "+faststart", str(out)])
        else:
            shutil.copy2(silent, out)
    return str(out)
