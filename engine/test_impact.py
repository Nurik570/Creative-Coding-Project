import unittest
import numpy as np
from mogg import CreativeDirector, Renderer, FPS, EDIT_SECONDS, CAPTURE_SECONDS

class ImpactTests(unittest.TestCase):
    def setUp(self):
        self.frames=[dict(t=i/6,score=.8,motion=5,face=(.5,.43),signature=np.full((16,16),i%200,dtype=np.float32)) for i in range(144)]
        self.music=dict(duration=15,period=.5,bpm=120,beats=[i/2 for i in range(1,30)],accents=[[2.,5.]])
    def test_plan(self):
        shots,total,style=CreativeDirector().plan(self.frames,24,self.music)
        self.assertEqual(total,EDIT_SECONDS*FPS)
        self.assertEqual(shots[0]['start'],0)
        self.assertEqual(shots[-1]['end'],total)
        self.assertTrue(all(a['end']==b['start'] for a,b in zip(shots,shots[1:])))
        self.assertTrue(all(0<=s['source_start']<s['source_end']<=24 for s in shots))
        self.assertEqual(shots[1]['effect'], 'impact')
        self.assertTrue({'whip', 'rgb', 'motion_print'}.issubset({s['effect'] for s in shots}))
        self.assertFalse(any(s['mono'] for s in shots))
        self.assertEqual(shots[0]['lead_in'], 'impact')
        self.assertFalse(any(s['ramp'] for s in shots))
        flashes=[s['start'] for s in shots if s['flash']]
        self.assertTrue(all(b-a>=FPS*1.2 for a,b in zip(flashes,flashes[1:])))
        self.assertGreater(CAPTURE_SECONDS,EDIT_SECONDS)
    def test_effects_change_pixels(self):
        img=np.random.default_rng(4).integers(0,255,(320,180,3),dtype=np.uint8)
        base=dict(zoom=1.08,mono=False,flash=False,effect='cut')
        plain=Renderer(self.frames,180,320,'RUNWAY').frame(img,2.,base,2,0,15,40,450)
        for effect in ('punch','shake','whip','rgb','leak','impact'):
            edit=Renderer(self.frames,180,320,'RUNWAY').frame(img,2.,{**base,'effect':effect,'flash':effect=='impact'},2,0,15,40,450)
            self.assertEqual(edit.shape,plain.shape)
            self.assertGreater(np.mean(np.abs(edit.astype(float)-plain.astype(float))),1.,effect)
    def test_short_input(self):
        shots,total,_=CreativeDirector().plan(self.frames[:18],3,{**self.music,'duration':3})
        self.assertLessEqual(total,3*FPS)
        self.assertEqual(shots[-1]['end'],total)
if __name__=='__main__': unittest.main()
