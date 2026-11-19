import wave
from mogg.soundtrack import make_demo_music


def test_original_demo_music_is_stereo_wav(tmp_path):
    path = tmp_path / 'demo.wav'
    make_demo_music(str(path), 1.0, bpm=120)
    with wave.open(str(path), 'rb') as wav:
        assert wav.getnchannels() == 2
        assert wav.getsampwidth() == 2
        assert wav.getframerate() == 44100
        assert wav.getnframes() == 44100
