"""Test the exported orientation, including retries from a normalized portrait."""
import tempfile, unittest, subprocess
from pathlib import Path
import cv2
from mogg import normalize

class MirrorTests(unittest.TestCase):
    def test_mirror_and_recovery(self):
        with tempfile.TemporaryDirectory() as directory:
            d=Path(directory); original=d/'raw.mp4'; normal=d/'normal.mp4'; mirrored=d/'mirror.mp4'; retry=d/'retry.mp4'
            subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','color=red:size=640x360:rate=30:duration=1','-vf','drawbox=x=320:y=0:w=320:h=360:color=blue:t=fill','-c:v','libx264','-threads','2','-pix_fmt','yuv420p',str(original)],check=True)
            normalize(original,normal,portrait=True)
            normalize(original,mirrored,portrait=True,mirror=True)
            normalize(mirrored,retry,portrait=True,mirror=False)
            def sides(p):
                c=cv2.VideoCapture(str(p));ok,f=c.read();c.release();self.assertTrue(ok)
                h,w=f.shape[:2];self.assertAlmostEqual(w/h,9/16,delta=.008)
                # OpenCV is BGR. Sample the interior of each half.
                return [int(f[h//2,x].argmax()) for x in (w//4,w*3//4)]
            self.assertEqual(sides(normal),[2,0]);self.assertEqual(sides(mirrored),[0,2]);self.assertEqual(sides(retry),[0,2])
if __name__=='__main__': unittest.main()
