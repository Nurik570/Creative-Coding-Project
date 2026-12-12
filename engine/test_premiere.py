import unittest
import numpy as np
from premiere import dedication, make_title, composite_title, plan
from mogg import Renderer, FPS

class PremiereTests(unittest.TestCase):
    def frames(self,smile=False,motion=3):
        rng=np.random.default_rng(22)
        return [dict(t=i/6,score=.75,motion=motion+i%3,smile=smile and i<9,face=(.5,.4),signature=rng.uniform(0,255,(16,16)).astype(np.float32)) for i in range(144)]
    def music(self):
        return dict(duration=15,period=.5,bpm=120,beats=[i*.5 for i in range(1,30)],accents=[[i*.5,1. if i%4==0 else .8] for i in range(1,30)])
    def test_dedication_uses_visible_cues(self):
        self.assertEqual(dedication(self.frames(smile=True),{'style':'RUNWAY'})['family'],'SMILE')
        self.assertEqual(dedication(self.frames(),{'style':'NOIR'})['family'],'NOIR')
        self.assertEqual(dedication(self.frames(motion=10),{'style':'RUNWAY'})['family'],'ENERGY')
    def test_title_pixels_and_fade(self):
        mask=make_title(360,640,['Made for','the spotlight.']);self.assertGreater(mask.max(),200)
        src=np.full((640,360,3),90,np.uint8);img=composite_title(src.copy(),mask,15,50)
        self.assertGreater(np.abs(img.astype(float)-src).sum(),10000)
        np.testing.assert_array_equal(img[:390],src[:390]);np.testing.assert_array_equal(composite_title(src.copy(),mask,50,50),src)
    def test_three_act_plan_and_valid_pulses(self):
        shots,total,_=plan(self.frames(motion=8),24,self.music());self.assertEqual(total,450)
        self.assertEqual(shots[0]['phase'],'opening');self.assertEqual(shots[1]['phase'],'reveal');self.assertEqual(shots[-1]['phase'],'finale')
        self.assertGreaterEqual(len({s['framing'] for s in shots}),3);self.assertGreaterEqual(len(shots),10)
        self.assertTrue(all(s['end']==z['start'] for s,z in zip(shots,shots[1:])))
        self.assertTrue(all(s['source_end']<=z['source_start']+.001 for s,z in zip(shots,shots[1:])))
        for s in shots:
            self.assertTrue(all(9<=p['frame']<=s['end']-s['start']-8 for p in s['pulses']))
    def test_in_shot_pulse_changes_pixels(self):
        rng=np.random.default_rng(11);img=rng.integers(0,256,(320,180,3),dtype=np.uint8)
        shot=dict(effect='cut',zoom=1.12,mono=False,flash=False,pulses=[])
        base=Renderer(self.frames(),180,320,'RUNWAY').frame(img,3.,shot,3,12,30,100,450)
        pulse=Renderer(self.frames(),180,320,'RUNWAY').frame(img,3.,{**shot,'pulses':[{'frame':12,'strength':1}]},3,12,30,100,450)
        self.assertGreater(np.mean(np.abs(base.astype(float)-pulse.astype(float))),2)
    def test_smile_title_requires_multiple_cues(self):
        frames=self.frames();frames[0]['smile']=True
        self.assertNotEqual(dedication(frames,{'style':'RUNWAY'})['family'],'SMILE')

if __name__=='__main__':unittest.main()
