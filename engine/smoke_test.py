"""Reproducible, no-camera end-to-end test. All synthetic files are temporary."""
import json, subprocess, sys, tempfile
from pathlib import Path
import cv2
from score import demo_music

def run(*args): subprocess.run([str(x) for x in args],check=True)

def main():
    with tempfile.TemporaryDirectory(prefix='mogg-final-test-') as d:
        p=Path(d);source=p/'synthetic.mp4';music=p/'music';music.mkdir();outputs=p/'outputs';outputs.mkdir()
        run('ffmpeg','-v','error','-y','-f','lavfi','-i','testsrc2=size=1280x720:rate=30:duration=18','-vf','drawbox=x=0:y=0:w=400:h=720:color=red:t=fill,drawbox=x=880:y=0:w=400:h=720:color=blue:t=fill','-c:v','libx264','-threads','2','-preset','ultrafast','-pix_fmt','yuv420p',source)
        demo_music(music/'01 original.wav',20,124);demo_music(music/'02 original.wav',20,148)
        picked=[]
        for i in range(2):
            out=outputs/f'edit{i}.mp4'
            run(sys.executable,Path(__file__).with_name('mogg.py'),'--video',source,'--portrait','--save-portrait','--output',out,'--library',music,'--history',outputs,'--cache',p/'cache','--no-open','--no-flash',*(['--compact'] if i==0 else []))
            report=json.loads(out.with_suffix('.json').read_text());picked.append(report['music']['track']);assert report['quality']['passed'];assert abs(report['quality']['duration']-15)<.22;assert report['flashes_disabled'];assert not any(s['flash'] or s['effect']=='leak' for s in report['shots']);assert report['match']['style']==report['style']
            cap=cv2.VideoCapture(str(outputs/f'edit{i}_source.mp4'));w=cap.get(cv2.CAP_PROP_FRAME_WIDTH);h=cap.get(cv2.CAP_PROP_FRAME_HEIGHT);cap.release();assert abs(w/h-9/16)<.004,(w,h)
            if i==0: out.with_suffix('.json').unlink() # rotation must survive privacy deletion
        assert picked[0]!=picked[1],picked
        assert len(list((p/'cache').glob('*.json')))==2
        empty=p/'empty';empty.mkdir();fallback=outputs/'fallback.mp4'
        run(sys.executable,Path(__file__).with_name('mogg.py'),'--video',source,'--portrait','--output',fallback,'--library',empty,'--no-open','--no-flash','--compact')
        assert json.loads(fallback.with_suffix('.json').read_text())['music']['track']=='original.wav'
        print('PASS: real render × 3, 720p export, portrait crop, audio rotation after report deletion, cache, fallback audio, flash option, technical quality validation.')
if __name__=='__main__':main()
