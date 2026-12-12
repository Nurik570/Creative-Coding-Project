import json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from mogg import AestheticAnalyst, MusicDirector, CreativeDirector, EDIT_SECONDS, FPS

class FinalTests(unittest.TestCase):
    def setUp(self):
        self.frames=[dict(t=i/6,score=.8,motion=3,face=(.5,.43),signature=np.full((16,16),125,dtype=np.float32)) for i in range(144)]
    def test_aesthetic_is_explainable_and_changes_style(self):
        slow=AestheticAnalyst().match(self.frames)
        fast=AestheticAnalyst().match([{**f,'motion':12+(i%3)*3} for i,f in enumerate(self.frames)])
        self.assertNotEqual(slow['profile'],fast['profile'])
        self.assertEqual(fast['style'],'VELOCITY')
        self.assertIn('not facial similarity',slow['disclaimer'])
        music=dict(duration=15,period=.5,bpm=120,beats=[i/2 for i in range(1,30)])
        _,length,style=CreativeDirector().plan(self.frames,24,music,style_override=fast['style'])
        self.assertEqual(length,EDIT_SECONDS*FPS); self.assertEqual(style,'VELOCITY')
    def test_rotation_survives_deleted_reports(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); songs=[p/'a.mp3',p/'b.mp3',p/'c.mp3']; ledger=p/'.music_rotation.json'
            def analyze(path,target,cache):
                return dict(path=str(path),duration=target,period=.5,bpm=120,strength=1 if path==songs[0] else .1,beats=[],offset=0)
            director=MusicDirector()
            with patch.object(director,'cached',side_effect=analyze):
                played={}; seen=[]
                for i in range(6):
                    chosen=Path(director.choose(songs,p,history=p)['path']).name; seen.append(chosen);played[chosen]=100+i;ledger.write_text(json.dumps(played))
                self.assertEqual(len(set(seen[:3])),3);self.assertEqual(seen[:3],seen[3:])
    def test_cache_uses_file_metadata(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); song=p/'song.wav';song.write_bytes(b'abc');cache=p/'cache';director=MusicDirector()
            obj=dict(path=str(song),duration=15,bpm=120,period=.5,strength=.5,beats=[],offset=0)
            with patch.object(director,'analyze',return_value=obj) as mock:
                director.cached(song,15,cache);director.cached(song,15,cache);self.assertEqual(mock.call_count,1)
                song.write_bytes(b'changed file');director.cached(song,15,cache);self.assertEqual(mock.call_count,2)
    def test_explicit_unusable_music_fails(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); director=MusicDirector()
            with patch.object(director,'cached',side_effect=ValueError('silent')):
                with self.assertRaises(ValueError):director.choose([p/'bad.mp3'],p,strict=True)
if __name__=='__main__': unittest.main()
