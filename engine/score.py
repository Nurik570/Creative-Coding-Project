"""Original stereo electronic instrumentals; no commercial recordings or samples."""
import math, wave
import numpy as np

def demo_music(path,seconds,bpm):
    sr=44100; beat=60/bpm; duration=seconds+1; n=round(duration*sr); rng=np.random.default_rng(160+int(bpm)); mix=np.zeros((n,2),np.float32)
    root=42 if bpm>137 else (50 if bpm<110 else 45)
    def add(at,s,vol=1,pan=0):
        i=round(at*sr); k=min(len(s),n-i)
        if i>=0 and k>0:mix[i:i+k]+=s[:k,None]*vol*np.array([np.sqrt(1-pan),np.sqrt(1+pan)])
    def t(sec):return np.arange(round(sec*sr))/sr
    def hz(m):return 440*2**((m-69)/12)
    def env(x,a,r):return np.minimum(1,x/max(.001,a))*np.exp(-x/r)
    x=t(.4); kick=np.sin(2*np.pi*(46*x+65*(1-np.exp(-x*42))/42))*np.exp(-x*11)+.075*rng.normal(size=len(x))*np.exp(-x*230)
    x=t(.22);r=rng.normal(size=len(x));snare=(r-np.convolve(r,np.ones(12)/12,'same'))*np.exp(-x*23)+.35*np.sin(2*np.pi*180*x)*np.exp(-x*32)
    x=t(.11);r=rng.normal(size=len(x));hat=(r-np.convolve(r,np.ones(9)/9,'same'))*np.exp(-x*70)
    x=t(.34);r=rng.normal(size=len(x));oh=(r-np.convolve(r,np.ones(9)/9,'same'))*np.exp(-x*13)
    progression=[0,0,8,7,0,0,3,7]; beats=math.ceil(duration/beat)
    for i in range(beats):
        at=i*beat;k=i%4;bar=i//4;key=root+progression[bar%len(progression)];drop=i>=4
        if (bpm>=110 or k in (0,2) or (bar%2 and k==3)):add(at,kick,.46 if not drop else .78)
        if k in (1,3):add(at,snare,.11 if not drop else .20);add(at+.013,snare,.045,-.35)
        add(at+.5*beat,oh if k%2 and drop else hat,.12,.32 if k%2 else -.32)
        if drop:
            for sub in (0,.25,.5,.75):
                if bpm>137 or sub in (0,.5):add(at+sub*beat,hat,.065,(-1)**round(sub*4)*.42)
            x=t(.44*beat);f=hz(key-12+(12 if k==3 and bar%2 else 0));p=2*np.pi*f*x;bass=np.tanh(2*(np.sin(p)+.30*np.sin(2*p)+.12*np.sin(3*p)))*env(x,.014,.21);add(at+.06*beat,bass,.29)
        x=t(.9*beat);chord=np.zeros_like(x)
        for interval in (0,3,7,12):
            f=hz(key+12+interval);chord+=(np.sin(2*np.pi*f*x)+.20*np.sin(2*np.pi*f*1.003*x)+.12*np.sin(4*np.pi*f*x))/4
        add(at+.25*beat,chord*env(x,.018,.22 if bpm>=110 else .38),.11 if drop else .17,-.2)
        for off,inter in ((.5,[12,19,15,22][k]),(.75,[19,15,24,19][k])):
            if off==.75 and i%2==0:continue
            x=t(.37*beat);f=hz(key+inter+12);p=2*np.pi*f*x;lead=(np.sin(p+.45*np.sin(2*p)*np.exp(-x*17))+.24*np.sin(2*p))*env(x,.008,.11)
            add(at+off*beat,lead,.11 if drop else .07,.32 if k%2 else -.32);add(at+(off+.75)*beat,lead,.03,-.48 if k%2 else .48)
        if i in (3,15):
            x=t(beat*.97);r=rng.normal(size=len(x));r=np.convolve(r,np.ones(12)/12,'same');add(at,r*(x/max(x))**2,.22)
    delay=round(.019*sr);mix[delay:,1]+=.07*mix[:-delay,0];mix[delay:,0]+=.07*mix[:-delay,1];mix=np.tanh(mix*1.6);mix*=.91/max(.91,float(np.max(np.abs(mix))))
    fade=np.minimum(1,np.minimum(np.arange(n)/(.035*sr),(n-np.arange(n))/(.12*sr)));pcm=(mix*fade[:,None]*32767).astype('<i2')
    with wave.open(str(path),'wb') as f:f.setnchannels(2);f.setsampwidth(2);f.setframerate(sr);f.writeframes(pcm.tobytes())
