"""MOGG IMPACT — automatic live music-video editing, no website or API."""
import argparse, hashlib, json, math, platform, shutil, subprocess, tempfile, time
from pathlib import Path
import cv2
import numpy as np
from score import demo_music
from premiere import plan as premiere_plan, dedication, make_title, composite_title
ROOT=Path(__file__).resolve().parent
FPS=30
EDIT_SECONDS=15
CAPTURE_SECONDS=24
cv2.setNumThreads(2)

def log(agent,msg): print(f'[{agent}] {msg}',flush=True)
def run(args):
    p=subprocess.run([str(x) for x in args],capture_output=True)
    if p.returncode: raise RuntimeError(p.stderr.decode(errors='replace')[-1500:])
    return p.stdout

def camera(dest,index=0):
    cap=None
    for candidate in dict.fromkeys([index,0,1]):
        cap=cv2.VideoCapture(candidate,cv2.CAP_AVFOUNDATION) if platform.system()=='Darwin' else cv2.VideoCapture(candidate)
        if cap.isOpened(): break
        cap.release()
    if cap is None or not cap.isOpened():
        if cap is not None: cap.release()
        raise RuntimeError('Camera unavailable. Allow Terminal/Ghostty camera access in macOS Privacy & Security > Camera. Try --camera 1 or --video path/to/clip.mov.')
    cap.set(cv2.CAP_PROP_FRAME_WIDTH,1280); cap.set(cv2.CAP_PROP_FRAME_HEIGHT,720); cap.set(cv2.CAP_PROP_FPS,30)
    writer=None; count=0; start=None; last=None; window='MOGG / LIVE CAPTURE'
    prompts=['LOOK INTO THE LENS','TURN / LOOK AWAY','STEP BACK / CHANGE POSE','MOVE TOWARDS THE CAMERA','HOLD YOUR STRONGEST POSE']
    try:
        cv2.namedWindow(window,cv2.WINDOW_NORMAL); cv2.resizeWindow(window,960,540)
        while True:
            ok,f=cap.read()
            if not ok: raise RuntimeError('Camera stopped returning frames.')
            if start is None: start=time.monotonic()
            elapsed=time.monotonic()-start; frame=cv2.flip(f,1); preview=frame.copy(); h,w=frame.shape[:2]
            if elapsed>=3:
                t=elapsed-3
                if writer is None:
                    writer=cv2.VideoWriter(str(dest),cv2.VideoWriter_fourcc(*'mp4v'),FPS,(w,h))
                    if not writer.isOpened(): raise RuntimeError('Could not create recording file.')
                goal=min(CAPTURE_SECONDS*FPS,max(1,int(t*FPS)+1))
                while count<goal:
                    writer.write(frame if last is None else last); count+=1
                last=frame.copy(); label=prompts[min(len(prompts)-1,int(t/(CAPTURE_SECONDS/len(prompts))))]; detail=f'RECORDING  {max(0,CAPTURE_SECONDS-t):04.1f}s'
            else: label='GET READY'; detail=str(max(1,math.ceil(3-elapsed)))
            cv2.rectangle(preview,(0,0),(w,85),(12,12,12),-1); cv2.putText(preview,label,(24,38),cv2.FONT_HERSHEY_DUPLEX,.85,(245,242,233),2,cv2.LINE_AA); cv2.putText(preview,detail,(24,69),cv2.FONT_HERSHEY_SIMPLEX,.65,(90,100,245),2,cv2.LINE_AA)
            half=min(w//2-2,round(h*9/32)); cv2.rectangle(preview,(w//2-half,0),(w//2+half,h-1),(185,185,185),1); cv2.imshow(window,preview); key=cv2.waitKey(1)&255
            if key==27: raise KeyboardInterrupt('Capture cancelled.')
            if count>=CAPTURE_SECONDS*FPS or (key==32 and count>=FPS*5): break
    finally:
        cap.release()
        if writer is not None: writer.release()
        cv2.destroyAllWindows()
    if count<5*FPS: raise RuntimeError('Recording too short.')
    return dest

class VideoInspector:
    def inspect(self,path):
        cap=cv2.VideoCapture(str(path)); fps=cap.get(cv2.CAP_PROP_FPS); total=int(cap.get(cv2.CAP_PROP_FRAME_COUNT)); frames=[]; prev=None
        if not cap.isOpened() or fps<=0: cap.release(); raise ValueError('Cannot decode footage.')
        cascade=None
        try:
            cascade=cv2.CascadeClassifier(cv2.data.haarcascades+'haarcascade_frontalface_default.xml')
            if cascade.empty(): cascade=None
        except (AttributeError,cv2.error): pass
        smile_detector=None
        try:
            smile_detector=cv2.CascadeClassifier(cv2.data.haarcascades+'haarcascade_smile.xml')
            if smile_detector.empty(): smile_detector=None
        except (AttributeError,cv2.error): pass
        if cascade is None: log('INSPECTOR','Face detection unavailable; using center framing.')
        stride=max(1,round(fps/6)); idx=0; limit=min(total if total>0 else round(fps*60),round(fps*60))
        try:
            while idx<limit:
                ok,f=cap.read()
                if not ok: break
                if idx%stride==0:
                    h,w=f.shape[:2]; scale=min(1,680/max(h,w)); f=cv2.resize(f,(max(2,round(w*scale)),max(2,round(h*scale))))
                    sh,sw=f.shape[:2]; g=cv2.cvtColor(f,cv2.COLOR_BGR2GRAY); small=cv2.resize(g,(160,160)); d=min(1,480/max(sh,sw)); detect=cv2.resize(g,(max(32,round(sw*d)),max(32,round(sh*d)))); dh,dw=detect.shape
                    boxes=cascade.detectMultiScale(cv2.equalizeHist(detect),1.10,4,minSize=(22,22)) if cascade is not None else []; face=None; smile=False
                    if len(boxes):
                        x,y,bw,bh=max(boxes,key=lambda b: (b[2]*b[3]/(dw*dh)) - .7*abs((b[0]+b[2]/2)/dw-.5)); face=((x+bw/2)/dw,(y+bh/2)/dh)
                        if smile_detector is not None and bw>=48 and bh>=48:
                            lower=detect[y+bh//2:y+bh,x:x+bw]
                            if lower.size:
                                smile=bool(len(smile_detector.detectMultiScale(cv2.equalizeHist(lower),1.2,18,minSize=(max(12,bw//4),max(7,bh//9)))))
                    sharp=float(cv2.Laplacian(small,cv2.CV_32F).var()); exposure=max(0,1-abs(float(small.mean())-120)/120); motion=float(np.mean(cv2.absdiff(small,prev))) if prev is not None else 0; prev=small
                    score=.36*min(1,math.log1p(sharp)/7)+.30*exposure+.26*bool(face)+.08*max(0,1-abs(motion-7)/35)
                    hsv=cv2.cvtColor(f,cv2.COLOR_BGR2HSV)
                    color_fraction=float(np.mean((hsv[:,:,1]>45) & (hsv[:,:,2]>35)))
                    frames.append(dict(t=idx/fps,color_fraction=color_fraction,face=face,face_height=float(bh/dh) if face else 0.,score=score,motion=motion,smile=smile,signature=cv2.resize(small,(16,16)).astype(np.float32)))
                idx+=1
        finally: cap.release()
        if idx/fps<2 or len(frames)<6: raise ValueError('Use at least two seconds of footage (ideally 15–25 seconds).')
        faces=[i for i,s in enumerate(frames) if s['face']]
        for i,s in enumerate(frames):
            if not s['face'] and faces:
                j=min(faces,key=lambda j:abs(j-i))
                if abs(frames[j]['t']-s['t'])<.6: s['face']=frames[j]['face']
        log('VIDEO INSPECTOR',f'{len(frames)} sampled frames / {len(faces)} face detections / {idx/fps:.1f}s'); return frames,idx/fps

class MusicDirector:
    def analyze(self,path,target=EDIT_SECONDS):
        sr=22050; hop=220; win=1024
        raw=run(['ffmpeg','-v','error','-i',path,'-t','90','-vn','-ac','1','-ar',sr,'-f','f32le','pipe:1']); a=np.frombuffer(raw,dtype='<f4'); dur=len(a)/sr
        if dur<3 or np.max(np.abs(a))<.001: raise ValueError('Soundtrack too short or silent.')
        f=np.lib.stride_tricks.sliding_window_view(a,win)[::hop]; power=np.abs(np.fft.rfft(f*np.hanning(win),axis=1)); spec=np.log1p(power); delta=np.maximum(0,np.diff(spec,axis=0,prepend=spec[:1])); flux=delta.mean(axis=1)+.9*delta[:,:10].mean(axis=1); energy=np.sqrt(np.mean(f*f,axis=1)); rate=sr/hop
        z=flux-flux.mean(); nfft=1<<(2*len(z)-1).bit_length(); ac=np.fft.irfft(abs(np.fft.rfft(z,nfft))**2,nfft)[:len(z)]; low=round(rate*60/175); high=round(rate*60/85); period_i=max(range(low,high+1),key=lambda i:float(ac[i]+.40*ac[min(len(ac)-1,2*i)]+.10*ac[min(len(ac)-1,3*i)])); strength=max(0,float(ac[period_i]/max(ac[0],1e-9))); period=period_i/rate
        target=min(target,dur-.2); length=max(2,round(target*rate))
        # Normalize musical features within a track; seek a buildup + early accent.
        e=energy/max(1e-8,float(np.percentile(energy,95))); q=flux/max(1e-8,float(np.percentile(flux,95)))
        q=np.clip(q,0,4);e=np.clip(e,0,2)
        choices=range(0,max(1,len(energy)-length+1),max(1,round(rate*.5)))
        def excerpt_score(i):
            ee=e[i:i+length]; ff=q[i:i+length]; split=max(1,min(len(ee)-1,round(rate*2.1)))
            if len(ee)<2:return -1
            early=ff[round(rate*.9):min(len(ff),round(rate*3.6))]
            return float(.52*ee.mean()+.35*ff.mean()+.40*(ee[split:].mean()-ee[:split].mean())+.22*(np.max(early) if len(early) else 0))
        start_i=max(choices,key=excerpt_score); excerpt=flux[start_i:start_i+length]
        phase=int(np.argmax([sum(excerpt[j::period_i]) for j in range(period_i)]));
        grid_origin = start_i + phase
        start_i = min(grid_origin,max(0,len(energy)-length))
        beats=[]; accents=[]
        for nominal in range(grid_origin,min(len(flux),start_i+length),period_i):
            lo=max(start_i,nominal-round(rate*.075)); hi=min(len(flux),nominal+round(rate*.075)+1); peak=lo+int(np.argmax(flux[lo:hi])); t=(peak-start_i)/rate
            if t>.18 and (not beats or t-beats[-1]>.25): beats.append(t)
        # Actual onset peaks as well as beat-grid positions; use them for syncopation.
        local=q[start_i:start_i+length]; threshold=max(.65,float(np.percentile(local,85)))
        for j in range(2,len(local)-2):
            if local[j]>=threshold and local[j]==max(local[j-2:j+3]):
                t=j/rate
                if accents and t-accents[-1][0]<.13:
                    if local[j]>accents[-1][1]:accents[-1]=[float(t),float(local[j])]
                else:accents.append([float(t),float(local[j])])
        return dict(path=str(path),offset=start_i/rate,duration=min(target,dur-start_i/rate),period=period,bpm=60/period,strength=strength,beats=beats,accents=accents)
    def choose(self,paths,work,target=EDIT_SECONDS,motion=5,history=None,cache_dir=None,strict=False):
        results=[]
        for p in paths:
            try:
                item=self.cached(p,target,cache_dir)
                if item['duration'] < min(target-.35, 10): raise ValueError('Too short for this edit')
                results.append(item)
            except Exception as e: log('MUSIC DIRECTOR',f'Skipping {Path(p).name}: {e}')
        if results and not strict:
            # Retire only the exact stock exports shipped with 1.3.
            old_cues = {'Afterimage.m4a': '8c3cfa07379a963481a1f1211c23372b8b78b0b8b8c5b7c61ab8a4265e42ad9b',
                        'Silver Walk.m4a': 'fc9cd7a8630fa768a3b6d3adce2feb8abf0b41aaddb0a5464a6edd92251c58e3'}
            def retired(item):
                file = Path(item['path'])
                return file.name in old_cues and hashlib.sha256(file.read_bytes()).hexdigest()==old_cues[file.name]
            results = [item for item in results if not retired(item)]
        if not results:
            if strict: raise ValueError('Requested soundtrack could not be used.')
            bpm=148 if motion>10 else (106 if motion<2 else 124); p=work/'original.wav'; demo_music(p,target+1,bpm); period=60/bpm; results=[dict(path=str(p),offset=0.,duration=target,period=period,bpm=bpm,strength=1.,beats=[float(x) for x in np.arange(period,target,period)],accents=[[float(x),1.0 if i%4==0 else .65] for i,x in enumerate(np.arange(0,target,period))])]; log('MUSIC DIRECTOR','Using original fallback groove. Add licensed tracks to music/ for real songs.')
        ideal=148 if motion>10 else (106 if motion<2 else 124)
        last_used={}
        if history:
            try:
                last_used.update({str(k).casefold():float(v) for k,v in json.loads((Path(history)/'.music_rotation.json').read_text()).items()})
            except (OSError,ValueError,TypeError,AttributeError): pass
            for report in Path(history).glob('*.json'):
                try:
                    name=Path(json.loads(report.read_text())['music']['track']).name.casefold()
                    last_used[name]=max(last_used.get(name,0),report.stat().st_mtime)
                except (OSError,ValueError,KeyError,TypeError): continue
        def rank(a):
            name=Path(a['path']).name.casefold()
            quality=a['strength']+.025*min(a['duration'],target)-.2*abs(a['bpm']-ideal)/60
            return (-last_used.get(name,0),quality)
        m=max(results,key=rank)
        log('MUSIC DIRECTOR',f'{len(results)} candidate(s) / {Path(m["path"]).name} / {m["bpm"]:.1f} BPM / excerpt {m["offset"]:.1f}s')
        return m
    def cached(self,path,target,cache_dir):
        if not cache_dir: return self.analyze(path,target)
        stat=Path(path).stat()
        key=hashlib.sha256(f'premiere-v3|{Path(path).resolve()}|{stat.st_size}|{stat.st_mtime_ns}|{target:.3f}'.encode()).hexdigest()
        dest=Path(cache_dir)/(key+'.json')
        try:
            obj=json.loads(dest.read_text())
            if all(k in obj for k in ('path','duration','bpm','period','strength','beats','offset')): return obj
        except (OSError,ValueError,TypeError): pass
        obj=self.analyze(path,target)
        try:
            dest.parent.mkdir(parents=True,exist_ok=True)
            temp=dest.with_suffix('.tmp'); temp.write_text(json.dumps(obj)); temp.replace(dest)
        except OSError: pass
        return obj


class QualityController:
    def check(self,path,expected):
        p=json.loads(run(['ffprobe','-v','error','-show_streams','-show_format','-of','json',path])); streams=p['streams']; v=next((s for s in streams if s['codec_type']=='video'),None); a=next((s for s in streams if s['codec_type']=='audio'),None); d=float(p['format']['duration']); ok=bool(v and a and v['codec_name']=='h264' and abs(d-expected)<.22)
        if not ok: raise RuntimeError('Quality control failed: invalid audio/video or duration.')
        run(['ffmpeg','-v','error','-xerror','-i',path,'-f','null','-']); log('QUALITY CONTROLLER',f'PASS / {v["width"]}x{v["height"]} / {d:.2f}s / H.264 + {a["codec_name"].upper()}'); return dict(duration=d,width=v['width'],height=v['height'],audio=a['codec_name'],passed=True)

class CreativeDirector:
    def plan(self,frames,duration,music,style_override=None):
        shots,end,style=premiere_plan(frames,duration,music,EDIT_SECONDS,FPS,style_override)
        log('CREATIVE DIRECTOR',f'{style} / {len(shots)} moving shots / personalized opening → musical reveal → rhythmic montage → hero ending')
        return shots,end,style

def normalize(source,target,portrait=False,mirror=False):
    # AVFoundation preview uses aspect-fill in a 9:16 view. Match that exact central crop.
    prefix="crop=w='trunc(min(iw,ih*9/16)/2)*2':h='trunc(min(ih,iw*16/9)/2)*2'," if portrait else ''
    if mirror: prefix += "hflip,"
    run(['ffmpeg','-nostdin','-v','error','-y','-i',source,'-t','60','-map','0:v:0','-an','-vf',prefix+"scale=w='min(1920,iw)':h='min(1920,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1,fps=30",'-c:v','libx264','-threads','4','-preset','ultrafast','-crf','17','-pix_fmt','yuv420p',target]);return target

class AestheticAnalyst:
    # Curated style references. No facial embeddings, identity inference, or similarity claims.
    PROFILES=(
        ('Relaxed editorial','Francisco Lachowski','RUNWAY',(.30,.55,.45),'Relaxed movement and a balanced editorial mood.'),
        ('Classic cinema','Alain Delon','NOIR',(.15,.37,.30),'Restrained movement and a dramatic cinematic mood.'),
        ('Formal presence','Henry Cavill','RUNWAY',(.36,.48,.18),'Controlled motion and composed framing.'),
        ('Runway energy','Adriana Lima','VELOCITY',(.82,.60,.68),'Expressive movement and energetic visual changes.'),
    )
    def match(self,frames):
        motion=np.array([f['motion'] for f in frames],dtype=float)
        brightness=float(np.mean([np.mean(f['signature'])/255 for f in frames]))
        observed=np.array([np.clip(np.median(motion)/15,0,1),np.clip(brightness,0,1),np.clip(np.std(motion)/10,0,1)])
        weights=np.array([.55,.20,.25])
        best=min(self.PROFILES,key=lambda p:float(np.sum(weights*(observed-np.array(p[3]))**2)))
        distance=float(np.sqrt(np.sum(weights*(observed-np.array(best[3]))**2)))
        return dict(profile=best[0],inspiration=best[1],style=best[2],reason=best[4],distance=round(distance,4),features=dict(motion=round(float(observed[0]),3),brightness=round(float(observed[1]),3),motion_variation=round(float(observed[2]),3)),disclaimer='Style inspiration only; not facial similarity or identity recognition.')

class Renderer:
    def __init__(self,frames,w,h,style,title=None):
        self.w=w;self.h=h;self.style=style;self.previous=None;self.cut_reference=None;self.title_mask=make_title(w,h,title["lines"]) if title else None; self.times=np.array([s['t'] for s in frames]); valid=[s for s in frames if s['face']]
        self.color_fraction = [f.get('color_fraction',1.) for f in frames]
        levels = [0, 45, 105, 175, 225, 255]
        # Colour-print curve for genuinely desaturated source footage.
        self.print_grade = np.stack([np.interp(np.arange(256),levels,channel) for channel in (
            [16,74,122,141,179,217], [5,49,103,161,201,239], [5,25,108,203,248,255]
        )],axis=1).astype(np.uint8)
        self.centers=[]
        for k,default in enumerate((.5,.43)):
            v=np.interp(self.times,[s['t'] for s in valid],[s['face'][k] for s in valid]) if valid else np.full(len(frames),default)
            self.centers.append(np.convolve(np.pad(v,(2,2),mode='edge'),np.ones(5)/5,'valid'))
        y,x=np.ogrid[-1:1:complex(0,h),-1:1:complex(0,w)];self.vignette=(1-.12*np.clip((x*x+y*y-.18)/1.65,0,1)).astype(np.float32)[:,:,None]
        v=np.arange(256)/255.;self.lut=(255*np.clip(v+.19*(v-.5)*4*v*(1-v),0,1)).astype(np.uint8)
        glow=np.exp(-2.2*((x+.1)**2+(y+.14)**2)); self.flash_mask=np.repeat((glow*165).astype(np.uint8)[:,:,None],3,axis=2)
        leak=np.exp(-((x+1.06)**2*4+(y+.25)**2*1.1)); self.leak=np.ascontiguousarray((leak[:,:,None]*np.array([35,120,255])).astype(np.uint8))
    def exposure_transition(self, img, effect, j, n, direction):
        outgoing = self.cut_reference
        if outgoing is None:
            return img
        length = min(n, 20 if effect == 'double' else 13)
        if j >= length or length < 2:
            return img
        phase = j/(length-1)
        if effect == 'shutter':
            # Three blades reveal the new angle at different speeds.
            for band, delay in enumerate((.18, 0., .10)):
                y0, y1 = band*self.h//3, (band+1)*self.h//3
                sweep = float(np.clip((phase-delay)/(1-delay), 0, 1))
                edge = round(self.w*(1-sweep)**2)
                if edge:
                    if (band%2 == 0) == (direction > 0):
                        img[y0:y1,:edge] = outgoing[y0:y1,self.w-edge:]
                    else:
                        img[y0:y1,self.w-edge:] = outgoing[y0:y1,:edge]
        else:
            # A displaced, silver print of the outgoing portrait drifts
            # through the incoming portrait before resolving to full colour.
            matrix = cv2.getRotationMatrix2D((self.w*.5,self.h*.4),0,1.10+.18*phase)
            matrix[0,2] += direction*self.w*(.13+.12*phase)
            ghost = cv2.warpAffine(outgoing,matrix,(self.w,self.h),borderMode=cv2.BORDER_REFLECT_101)
            silver = cv2.cvtColor(cv2.cvtColor(ghost,cv2.COLOR_BGR2GRAY),cv2.COLOR_GRAY2BGR)
            opacity = .76*(1-phase)**.8
            img = cv2.addWeighted(img,1-.62*opacity,silver,opacity,0)
        return img

    def frame(self,f,t,s,i,j,n,g,total):
        h,w=f.shape[:2];p=j/max(1,n-1);ease=math.exp(-j/3.0) if j<11 else 0.;effect=s['effect'];z=s['zoom']
        if j==0:self.cut_reference=self.previous
        if effect=='snapback':z+=.31*ease
        if effect=='echo':z+=.10*ease
        # Secondary musical accents animate the shot itself without a full-screen flash.
        pulse=max([.16*pulse['strength']*math.exp(-(j-pulse['frame'])/3.5) for pulse in s.get('pulses',[]) if 0<=j-pulse['frame']<=10] or [0.])
        z+=pulse
        if effect in ('impact','punch'):z+=.21*ease-.035*math.exp(-((j-7)/2.5)**2)
        if effect in ('whip','shake','rgb'):z+=.18*ease
        if effect=='focus':
            z += .09*(1-math.cos(math.pi*p))*.5
        # Accelerate the crop into the next downbeat, then settle on the face.
        lead = max(0., 1.-(n-1-j)/5.)**2 if s.get('lead_in') else 0.
        z += .20*lead
        if effect in ('intro','hero','cut','motion_print'):
            z += (.16 if effect=='hero' else .10)*(.5-.5*math.cos(math.pi*p))
        if effect=='impact':
            z += .40*(1-min(1.,j/max(1,min(16,n-1))))**2
        if effect=='rewind':
            z += .19*math.sin(math.pi*p)**2
        tx,ty=[float(np.interp(t,self.times,c)) for c in self.centers];ratio=self.w/self.h;cw=min(w,h*ratio)/min(z,1.80);ch=cw/ratio
        direction = (1 if s.get('travel',0.) >= 0 else -1) if effect=='whip' else (1 if i%2 else -1)
        shift = -.16*cw*ease*direction if effect=='whip' else 0.
        if s.get('lead_in')=='whip':
            shift += .12*cw*lead*s['lead_direction']
        x=np.clip(tx*w-cw/2+shift,0,max(0,w-cw));y=np.clip(ty*h-ch*.37,0,max(0,h-ch));M=np.float32([[self.w/cw,0,-x*self.w/cw],[0,self.h/ch,-y*self.h/ch]])
        img=cv2.warpAffine(f,M,(self.w,self.h),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE);img=cv2.LUT(img,self.lut);gray=cv2.cvtColor(img,cv2.COLOR_BGR2GRAY)
        if s['mono']:img=cv2.cvtColor(gray,cv2.COLOR_GRAY2BGR)
        else:
            sat=1.10 if self.style=='VELOCITY' else 1.05;img=cv2.addWeighted(img,sat,cv2.cvtColor(gray,cv2.COLOR_GRAY2BGR),1-sat,0)
            img=np.clip(img.astype(np.int16)+np.array([4,0,-2] if self.style=='NOIR' else [-2,0,4],dtype=np.int16),0,255).astype(np.uint8)
        chroma = np.interp(t,self.times,self.color_fraction)
        if chroma < .13:
            mix = .84*(1.-chroma/.13)
            img = cv2.addWeighted(img,1.-mix,self.print_grade[gray],mix,0.)
        img=(img*self.vignette).astype(np.uint8)
        # Visible, short-lived motion and color accents at cut boundaries.
        if effect in ('impact','shake','whip','rgb') and j<10:
            angle=(2.8 if effect=='shake' else 1.5)*ease*math.sin(j*1.9+1)*direction
            dx=self.w*(.055 if effect=='whip' else .025)*ease*math.cos(j*1.7)*direction
            dy=self.h*.011*ease*math.sin(j*2.1)
            A=cv2.getRotationMatrix2D((self.w/2,self.h/2),angle,1+.035*ease); A[:,2]+=(dx,dy)
            img=cv2.warpAffine(img,A,(self.w,self.h),borderMode=cv2.BORDER_REFLECT_101)
        if effect=='whip' and j<7:
            img=cv2.blur(img,(max(3,(round(41*ease)//2)*2+1),3))
            if self.cut_reference is not None and j<3:img=cv2.addWeighted(img,1-.28*ease,self.cut_reference,.28*ease,0)
        if effect=='rgb' and j<8:
            d=max(1,round(self.w*.024*ease)); b,gc,r=cv2.split(img)
            B=np.float32([[1,0,-d],[0,1,0]]); R=np.float32([[1,0,d],[0,1,0]])
            img=cv2.merge((cv2.warpAffine(b,B,(self.w,self.h),borderMode=cv2.BORDER_REFLECT_101),gc,cv2.warpAffine(r,R,(self.w,self.h),borderMode=cv2.BORDER_REFLECT_101)))
        if effect=='echo' and j<8 and self.cut_reference is not None:
            A=np.float32([[1,0,direction*self.w*.07*ease],[0,1,-self.h*.012*ease]])
            ghost=cv2.warpAffine(self.cut_reference,A,(self.w,self.h),borderMode=cv2.BORDER_REFLECT_101)
            img=cv2.addWeighted(img,1-.34*ease,ghost,.34*ease,0)
        if effect=='snapback' and j<5:
            img=cv2.addWeighted(img,.76,cv2.GaussianBlur(img,(0,0),max(.6,4*ease)),.24,0)
        if effect=='leak' and j<12:
            overlay=self.leak if direction>0 else np.ascontiguousarray(self.leak[:,::-1])
            img=cv2.addWeighted(img,1.,overlay,.38*math.exp(-j/4.),0)
        if s.get('flash') and j<7:
            img=cv2.addWeighted(img,1.,self.flash_mask,.33*math.exp(-j/2.4),0)
        if effect=='punch' and j<4:
            img=cv2.addWeighted(img,.83,cv2.GaussianBlur(img,(0,0),max(.6,3*ease)),.17,0)
        if effect in ('shutter','double'):
            img = self.exposure_transition(img,effect,j,n,direction)
        if effect == 'impact' and j < 14:
            amount = (1-j/14)**.8
            center = (self.w*.5,self.h*.39)
            trail = cv2.getRotationMatrix2D(center,0,1+.13*amount)
            streak = cv2.warpAffine(img,trail,(self.w,self.h),borderMode=cv2.BORDER_REPLICATE)
            img = cv2.addWeighted(img,1-.40*amount,streak,.40*amount,0)
        if s.get('lead_in')=='whip' and lead > 0:
            img = cv2.blur(img,(max(1,round(self.w*.035*lead)),1))
        if effect == 'motion_print':
            # Use earlier frames of this gesture so only moving details leave a trace.
            if j == 0:
                self.motion_history = []
            clean = img
            weight = .56*max(0., 1.-p)**.65
            if len(self.motion_history) >= 3:
                trail = self.motion_history[0]
                diff = cv2.absdiff(clean, trail)
                mask = cv2.cvtColor(diff, cv2.COLOR_BGR2GRAY)
                mask = cv2.GaussianBlur(mask, (7, 7), 0).astype(np.float32)/45.
                alpha = (np.clip(mask, 0., 1.)*weight)[:,:,None]
                img = (clean*(1.-alpha)+trail*alpha).astype(np.uint8)
            self.motion_history.append(clean)
            self.motion_history = self.motion_history[-4:]
        if g<8:img=cv2.convertScaleAbs(img,alpha=.23+.77*g/8)
        if total-g<10:img=cv2.convertScaleAbs(img,alpha=max(.08,(total-g)/10))
        # A brief signature title over the actual moving footage, not a separate card.
        if i==0 and total>=FPS*4:
            img=composite_title(img,self.title_mask,j,min(n,round(FPS*2.2)))
        self.previous=img;return img
    def render(self,source,shots,total,music,out):
        w,h=self.w,self.h;duration=total/FPS;cap=cv2.VideoCapture(str(source)); partial=out.with_suffix('.partial.mp4')
        args=['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-pixel_format','bgr24','-video_size',f'{w}x{h}','-framerate',str(FPS),'-i','pipe:0','-ss',str(music['offset']),'-i',music['path'],'-map','0:v:0','-map','1:a:0','-c:v','libx264','-threads','4','-preset','veryfast','-crf','18','-pix_fmt','yuv420p','-af',f'volume=0.95,afade=t=in:st=0:d=0.04,apad,afade=t=out:st={max(0,duration-.25):.3f}:d=0.25,alimiter=limit=0.95','-c:a','aac','-b:a','192k','-t',str(duration),'-movflags','+faststart',str(partial)]
        with tempfile.TemporaryFile() as err:
            proc=subprocess.Popen(args,stdin=subprocess.PIPE,stderr=err)
            try:
                for i,s in enumerate(shots):
                    first=max(0,math.floor(s['source_start']*FPS));last=math.ceil(s['source_end']*FPS)+1;cap.set(cv2.CAP_PROP_POS_FRAMES,first);frames=[]
                    for _ in range(first,last+1):
                        ok,f=cap.read()
                        if not ok:break
                        frames.append(f)
                    if not frames:raise RuntimeError('Cannot decode selected segment')
                    n=s['end']-s['start'];x=np.linspace(0,1,n);curve=x
                    anchor=s.get('timing_anchor')
                    if anchor:
                        curve=np.interp(x,[0.,anchor[0],1.],[0.,anchor[1],1.])
                    times=s['source_start']+curve*max(0,s['source_end']-s['source_start']-1/FPS)
                    for j,t in enumerate(times):
                        pos=float(np.clip(t*FPS-first,0,len(frames)-1));k=int(pos);frac=pos-k;f=frames[k]
                        if k+1<len(frames) and .05<frac<.95 and s['ramp']:f=cv2.addWeighted(f,1-frac,frames[k+1],frac,0)
                        proc.stdin.write(self.frame(f,t,s,i,j,n,s['start']+j,total).tobytes())
                    log('RENDER ENGINE',f'{round(s["end"]/total*100)}% / {s["effect"]}')
                proc.stdin.close();ret=proc.wait()
                if ret:err.seek(0);raise RuntimeError(err.read().decode(errors='replace')[-1500:])
            except BaseException:
                if proc.poll() is None:proc.kill();proc.wait()
                err.seek(0);detail=err.read().decode(errors='replace')[-1000:]
                if detail:log('FFMPEG',detail)
                raise
            finally:cap.release()
        return partial

def main():
    p=argparse.ArgumentParser(description='MOGG FINAL | local autonomous edit engine')
    p.add_argument('--video',type=Path);p.add_argument('--music',type=Path);p.add_argument('--camera',type=int,default=0);p.add_argument('--output',type=Path);p.add_argument('--no-open',action='store_true');p.add_argument('--full-hd',action='store_true');p.add_argument('--reuse',action='store_true');p.add_argument('--no-flash',action='store_true',help='Disable exposure pops and film burns');p.add_argument('--portrait',action='store_true',help='Crop to the central 9:16 area before inspection');p.add_argument('--mirror',action='store_true',help='Mirror native camera footage once before analysis');p.add_argument('--save-portrait',action='store_true',help='Keep only the normalized portrait recovery copy');p.add_argument('--library',type=Path,default=ROOT/'music');p.add_argument('--history',type=Path);p.add_argument('--cache',type=Path);p.add_argument('--compact',action='store_true',help='540p diagnostic render');a=p.parse_args()
    if not shutil.which('ffmpeg') or not shutil.which('ffprobe'):p.error('Install FFmpeg: brew install ffmpeg')
    out=(a.output or ROOT/'outputs'/f'MOGG_{time.strftime("%Y%m%d_%H%M%S")}.mp4').resolve();out.parent.mkdir(parents=True,exist_ok=True)
    if a.reuse:
        old=sorted(out.parent.glob('*_source.mp4'),key=lambda x:x.stat().st_mtime)
        if not old:p.error('No recordings found')
        source=old[-1]
    else:source=a.video.resolve() if a.video else camera(out.with_name(out.stem+'_source.mp4'),a.camera)
    if not source.is_file():p.error(f'Video not found: {source}')
    if source.resolve()==out:p.error('Output cannot overwrite the input.')
    if a.music and not a.music.is_file():p.error(f'Music not found: {a.music}')
    a.library.mkdir(parents=True,exist_ok=True);tracks=[a.music.resolve()] if a.music else sorted(p for p in a.library.iterdir() if p.is_file() and p.suffix.lower() in {'.mp3','.wav','.m4a','.aac','.flac','.mp4','.ogg'})
    with tempfile.TemporaryDirectory(prefix='mogg_final_') as d:
        work=Path(d);log('MOGG','Preparing moving footage');src=normalize(source,work/'normalized.mp4',portrait=a.portrait or not a.video,mirror=a.mirror)
        if a.save_portrait:
            recovery=out.with_name(out.stem+'_source.mp4');temp=recovery.with_suffix('.tmp.mp4');shutil.copyfile(src,temp);temp.replace(recovery)
        frames,duration=VideoInspector().inspect(src)
        match=AestheticAnalyst().match(frames);log('AESTHETIC ANALYST',match['profile']+' / '+match['inspiration'])
        music=MusicDirector().choose(tracks,work,min(EDIT_SECONDS,max(3.,duration*.9)),float(np.median([s['motion'] for s in frames])),history=a.history or out.parent,cache_dir=a.cache,strict=bool(a.music))
        title=dedication(frames,match);log('CREATIVE DIRECTOR','Opening dedication: '+' / '.join(title['lines']))
        shots,total,style=CreativeDirector().plan(frames,duration,music,style_override=match['style']);w,h=(540,960) if a.compact else ((1080,1920) if a.full_hd else (720,1280))
        if a.no_flash:
            for shot in shots:
                shot['flash']=False
                if shot['effect']=='leak':shot['effect']='cut'
        partial=Renderer(frames,w,h,style,title=title).render(src,shots,total,music,out);report=QualityController().check(partial,total/FPS);partial.replace(out)
        report_path=out.with_suffix('.json');temp=report_path.with_suffix('.tmp')
        temp.write_text(json.dumps({'source':str(out.with_name(out.stem+'_source.mp4') if a.save_portrait else source),'music':{**{k:v for k,v in music.items() if k!='path'},'track':Path(music['path']).name},'match':match,'dedication':title,'style':style,'shots':shots,'quality':report,'flashes_disabled':a.no_flash},indent=2));temp.replace(report_path)
        # Keep only non-personal song history, even if a participant deletes their session.
        history=a.history or out.parent
        history.mkdir(parents=True,exist_ok=True)
        ledger=history/'.music_rotation.json'
        try: played=json.loads(ledger.read_text()); assert isinstance(played,dict)
        except (OSError,ValueError,AssertionError): played={}
        played[Path(music['path']).name.casefold()]=time.time()
        try:
            tmp=ledger.with_suffix('.tmp');tmp.write_text(json.dumps(played));tmp.replace(ledger)
        except OSError as e: log('MUSIC DIRECTOR',f'Could not save rotation history: {e}')
        log('MOGG',f'READY: {out}')
    if not a.no_open and platform.system()=='Darwin':subprocess.run(['open',str(out)],check=False)

if __name__=='__main__':
    try:main()
    except KeyboardInterrupt:print('MOGG cancelled.',flush=True);raise SystemExit(130)
    except Exception as e:print(f'[MOGG ERROR] {e}',flush=True);raise SystemExit(1)
