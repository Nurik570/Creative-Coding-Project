from mogg.beats import synchronized_lengths, detect_beats


def test_synchronizes_to_beats():
    lengths = synchronized_lengths([0.0, 0.5, 1.5, 2.0, 3.5, 4.0, 5.5, 6.0, 7.0], 4)
    assert len(lengths) == 4
    assert abs(sum(lengths) - 7.0) < 0.001
    assert all(0.8 <= x <= 2.3 for x in lengths)


def test_bpm_override():
    beats = detect_beats('not-present.mp3', bpm=120, seconds=4)
    assert beats[:4] == [0.0, 0.5, 1.0, 1.5]
