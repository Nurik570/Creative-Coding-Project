"""Original procedural editorial timing and typography for MOGG Premiere.
No remote models, assets, biometric embeddings or downloaded templates.
"""
import hashlib
import math
from pathlib import Path
import cv2
import numpy as np


def dedication(frames, match):
    """A creative dedication, not an attractiveness or personality assessment."""
    smiles = [f for f in frames if f.get('smile')]
    # Only use a smile-specific title if cues recur over a meaningful interval.
    smile = len(smiles) >= 4 and smiles[-1]['t'] - smiles[0]['t'] >= .5
    motion = float(np.median([f['motion'] for f in frames]))
    variety = float(np.percentile([f['motion'] for f in frames], 85))
    if smile:
        choices = [('That smile.', 'Worth the spotlight.'), ('A smile worth', 'a thousand frames.')]
        reason = 'Repeated visible smile cues (approximate)'; family = 'SMILE'
    elif motion >= 6 or variety >= 13:
        choices = [('The spotlight', 'is yours.'), ('Some entrances', 'are unforgettable.'), ('Own the moment.', 'Every frame.')]
        reason = 'More movement in the recording'; family = 'ENERGY'
    elif match.get('style') == 'NOIR':
        choices = [('Quiet confidence.', 'Unforgettable presence.'), ('Less noise.', 'More presence.'), ('A moment', 'worth remembering.')]
        reason = 'Restrained movement / cinematic style'; family = 'NOIR'
    else:
        choices = [('Made for', 'the spotlight.'), ('Your moment.', 'Your rules.'), ('Some moments', 'stay with you.')]
        reason = 'Balanced editorial style'; family = 'EDITORIAL'
    # Vary wording by this recording; no personal identity data is stored.
    digest = hashlib.sha256(np.asarray([f['motion'] for f in frames], dtype=np.float32).tobytes()).digest()
    lines = choices[digest[0] % len(choices)]
    return dict(lines=list(lines), family=family, reason=reason, disclaimer='Creative dedication, not a measured personal trait or appearance ranking.')


def font_path(serif=True):
    names = (['/System/Library/Fonts/Supplemental/Georgia.ttf', '/System/Library/Fonts/Baskerville.ttc', '/System/Library/Fonts/Supplemental/Times New Roman.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf'] if serif else ['/System/Library/Fonts/Supplemental/Arial.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'])
    return next((p for p in names if Path(p).is_file()), None)


def make_title(width, height, lines):
    """Rasterize clean typography once, then composite only a small lower-third."""
    hh=round(height*.24); mask=np.zeros((hh,width),np.uint8)
    try:
        from PIL import Image, ImageDraw, ImageFont
        image=Image.new('L',(width,hh)); draw=ImageDraw.Draw(image)
        path=font_path(True); small_path=font_path(False)
        if not path or not small_path: raise OSError('system font unavailable')
        size=round(width*.084)
        while size>=12:
            font=ImageFont.truetype(path,size)
            if max(draw.textlength(t,font=font) for t in lines)<width*.86: break
            size-=1
        small=ImageFont.truetype(small_path,max(10,round(width*.023)))
        draw.text((width/2,hh*.14),'M O G G   /   A   F I L M   F O R   Y O U',font=small,anchor='mm',fill=205)
        for i,line in enumerate(lines):
            draw.text((width/2,hh*(.43+.27*i)),line,font=font,anchor='mm',fill=255)
        mask=np.array(image)
    except (ImportError,OSError,AttributeError):
        # The video remains usable even if Pillow or a system font is unavailable.
        for i,line in enumerate(lines):
            font=cv2.FONT_HERSHEY_COMPLEX; scale=width/710*1.30
            while cv2.getTextSize(line,font,scale,1)[0][0]>width*.85: scale*=.92
            tw,th=cv2.getTextSize(line,font,scale,1)[0]; cv2.putText(mask,line,((width-tw)//2,round(hh*(.46+.27*i))),font,scale,255,max(1,round(width/540)),cv2.LINE_AA)
        cv2.putText(mask,'MOGG / A FILM FOR YOU',(round(width*.08),round(hh*.16)),cv2.FONT_HERSHEY_SIMPLEX,width/1500,200,1,cv2.LINE_AA)
    return mask


def composite_title(img, mask, frame, duration):
    """Fade up over moving footage; disappear before the first musical reveal."""
    if mask is None or frame>=duration: return img
    alpha=min(1.,(frame+1)/7,max(0.,(duration-frame)/8))
    h,w=img.shape[:2]; y=round(h*.64); hh=mask.shape[0]
    roi=img[y:y+hh]
    gradient=(np.sin(np.linspace(0,np.pi,hh))**.7*.48*alpha)[:,None,None]
    roi[:]=np.clip(roi.astype(np.float32)*(1-gradient),0,255).astype(np.uint8)
    a=mask.astype(np.float32)[:,:,None]/255*alpha
    roi[:]=(roi*(1-a)+np.array([218,234,245],np.float32)*a).astype(np.uint8)
    return img


def plan(frames,duration,music,max_seconds=15,fps=30,style_override=None):
    """Plan three acts, musical subdivisions, diverse source windows and effects.
    Times are output frames. Source windows do not depend on output FPS rounding.
    """
    end=max(1,round(min(music['duration'],max_seconds,duration*.94)*fps))
    period=max(8,round(music['period']*fps)); bpm=music['bpm']
    style=style_override or ('VELOCITY' if bpm>=137 else ('NOIR' if bpm<110 else 'RUNWAY'))
    if end<fps*4:
        bounds=[0,end]; drop=end
    else:
        grid=sorted(set(round(t*fps) for t in music.get('beats',[]) if .25<t<end/fps-.25))
        if len(grid)<5: grid=list(range(period,end,period))
        accents={round(t*fps):float(v) for t,v in music.get('accents',[])}
        maximum=max([v for v in accents.values()] or [1.]); maximum=max(maximum,1e-9)
        def accent(g):
            near=[v for t,v in accents.items() if abs(t-g)<=4]
            return max(near or [0.])/maximum
        early=[g for g in grid if 1.20*fps<=g<=min(2.45*fps,end*.40)]
        drop=max(early,key=lambda g:accent(g)-.06*abs(g/fps-1.75)) if early else min(grid or [round(end*.32)],key=lambda g:abs(g-min(end*.32,2.3*fps)))
        drop=max(10,min(end-15,drop))
        bounds=[0,drop]
        # Reserve an ending hold. Start with a fast burst, breathe in the middle,
        # then accelerate again. Subdivide only near a real musical onset.
        hero=max((g for g in reversed(grid) if end-g>=max(30,period*2)),default=max(drop+10,end-round(fps*1.4)))
        hero=max(drop+9,min(end-9,hero))
        moving = np.percentile([f['motion'] for f in frames], 75) >= 8
        while bounds[-1]<hero:
            a = bounds[-1]
            # With a quiet take, give the gesture time to finish. A strong
            # nearby onset can interrupt that hold, especially in a moving take.
            quiet = style == 'NOIR' or not moving
            beats_to_hold = 2 if quiet else 1
            if a == drop or (accent(a) >= .92 and moving):
                beats_to_hold = 1
            desired = a + beats_to_hold*period
            candidates = [g for g in grid if a+8 <= g <= hero-8]
            strong = [g for g in candidates if g <= desired and g >= a+period*0.8 and accent(g) >= .92]
            if strong:
                desired = max(strong,key=lambda g:accent(g)-.18*abs(g-desired)/period)
            if not candidates or desired>=hero-5: break
            b=min(candidates,key=lambda g:abs(g-desired)/period-.18*accent(g))
            bounds.append(b)
        if hero-bounds[-1]>=8: bounds.append(hero)
        bounds.append(end)
    n=len(bounds)-1; shots=[];used=[]; windows=[]; last_flash=-1000
    motion_values=np.array([s['motion'] for s in frames]); motion_scale=max(4.,float(np.percentile(motion_values,85)))
    accent_values=[float(v) for _,v in music.get('accents',[])]; peak=max(accent_values or [1.]);peak=max(1e-9,peak)
    for i,(a,b) in enumerate(zip(bounds,bounds[1:])):
        length=(b-a)/fps; first=i==0; final=i==n-1; impact=i==1 and not final
        phase='opening' if first else ('finale' if final else ('reveal' if impact else 'montage'))
        beat_strength=max([v/peak for t,v in music.get('accents',[]) if abs(t-a/fps)<.12] or [.45])
        span=min(max(.12,duration-.08),max(.16,length))
        ideal=duration*(.12+.78*i/max(1,n-1)); center_available=[s for s in frames if span/2<=s['t']<=duration-span/2] or frames
        # Reserve the remaining running time so a later cut never has to
        # jump backwards to accommodate the ending.
        earliest = shots[-1]['source_end'] if shots else 0.
        latest = duration - (end-b)/fps - span
        ordered = [f for f in center_available if earliest <= f['t']-span/2 <= latest]
        center_available = ordered or [min(center_available,key=lambda f:abs(f['t']-(earliest+span/2)))]
        def merit(s):
            sep=min([abs(s['t']-u['t']) for u in used] or [duration]); distinct=min([float(np.mean(np.abs(s['signature']-u['signature']))) for u in used[-4:]] or [25.])/25
            overlap=sum(max(0.,min(s['t']+span/2,u['t']+sp/2)-max(s['t']-span/2,u['t']-sp/2)) for u,sp in windows)/max(span,.1)
            cuts=sum(1 for z in frames if z['motion']>34 and s['t']-span/2+.10<z['t']<s['t']+span/2-.10)
            action=min(1.,s['motion']/motion_scale); action_reward=(.22*action if not(first or final) else .16*(1-action))
            smile_bonus=.09*bool(s.get('smile')) if first or final else 0
            entry = s['t']-span/2
            arrival = min(frames,key=lambda f:abs(f['t']-entry))
            landing = min(1.,arrival['motion']/motion_scale)
            # Align a change in the recorded gesture with the musical entrance.
            match_action = .30*landing*beat_strength if not(first or final) else 0
            opening_order = .50*s['t']/duration if first else 0
            return match_action-opening_order+.96*s['score']+.30*min(1,sep/1.4)+.25*min(1,distinct)+action_reward+smile_bonus-.65*overlap-.35*abs(s['t']-ideal)/max(duration,1)-.40*cuts
        s=max(center_available,key=merit); used.append(s); windows.append((s,span))
        start=float(np.clip(s['t']-span/2,earliest,max(earliest,latest))); stop=min(duration,start+span)
        active=s['motion']>max(2.5,motion_scale*.50)
        face = s.get('face')
        size = s.get('face_height', 0.)
        if first:
            framing = 'wide'
        elif final:
            framing = 'medium' if face and size < .32 else 'wide'
        elif impact and face and size < .26:
            framing = 'tight'
        elif active and not impact:
            framing = 'wide' if shots[-1]['framing'] != 'wide' else 'medium'
        elif face and size < .27 and shots[-1]['framing'] != 'close':
            framing = 'close'
        else:
            framing = 'medium'
        zoom={'wide':1.01,'medium':1.20,'close':1.38,'tight':1.52}[framing]
        if not s.get('face'):zoom=min(zoom,1.24)
        effect = 'intro' if first else ('hero' if final else 'cut')
        if impact and face and beat_strength >= .68:
            effect = 'focus'
        # Brightness jumps at existing source cuts do not qualify as gestures.
        inner = [f for f in frames if start+.16 < f['t'] < stop-.16]
        anchor = None
        if not(first or final) and len(inner)>=4 and not (shots and shots[-1]['ramp']):
            strongest = max(inner,key=lambda f:f['motion'])
            values = [f['motion'] for f in inner]
            peak_time = strongest['t']-start
            onsets = [t-a/fps for t,v in music.get('accents',[]) if v/peak >= .72 and .20<t-a/fps<length-.20]
            if onsets and 5 < strongest['motion'] < 30 and strongest['motion'] > 1.55*np.median(values):
                beat = min(onsets,key=lambda t:abs(t-peak_time))
                rates = (peak_time/beat,(length-peak_time)/(length-beat))
                if .04 <= abs(beat-peak_time) <= .16 and min(rates)>=.78 and max(rates)<=1.30:
                    anchor = [beat/length,peak_time/length]
        shots.append(dict(pulses=[],start=a,end=b,source_start=round(start,4),source_end=round(stop,4),
                          face=s['face'],effect=effect,zoom=zoom,mono=False,ramp=anchor is not None,
                          timing_anchor=anchor,flash=False,framing=framing,phase=phase,accent=round(beat_strength,3),
                          action=round(float(s['motion']),3),hold=0))
    if len(shots) >= 3:
        shots[1]['effect'] = 'impact'
        mids = shots[2:-1]
        if mids:
            # Pick the gesture with the most lateral travel for the directional cut.
            for shot in mids:
                track = [f['face'][0] for f in frames if f.get('face') and
                         shot['source_start'] <= f['t'] <= shot['source_end']]
                shot['travel'] = round(track[-1]-track[0], 4) if len(track)>1 else 0.
            turn = max(mids, key=lambda s: abs(s['travel'])*10+s['action']/motion_scale)
            turn['effect'] = 'whip'
            remaining = [s for s in mids if s is not turn]
            if remaining:
                accent_shot = max(remaining, key=lambda s:s['accent'])
                accent_shot['effect'] = 'rgb'
            long_shots = [s for s in remaining if s['effect']=='cut' and s['end']-s['start'] >= fps*.55]
            if long_shots:
                max(long_shots,key=lambda s:s['action'])['effect'] = 'motion_print'
        # The outgoing image starts to move toward a strong incoming cut.
        for before,after in zip(shots,shots[1:]):
            if after['effect'] in ('whip','impact'):
                before['lead_in'] = after['effect']
                before['lead_direction'] = 1 if after.get('travel',0.) >= 0 else -1
        for shot in mids:
            hits = [(round(t*fps)-shot['start'],v/peak) for t,v in music.get('accents',[])
                    if 9 <= round(t*fps)-shot['start'] <= shot['end']-shot['start']-8]
            if hits:
                frame,strength = max(hits,key=lambda hit:hit[1])
                if strength >= .32:
                    shot['pulses'] = [dict(frame=frame,strength=round(strength,3))]
    elif shots:
        shots[0]['effect'] = 'focus'
    return shots,end,style
