import unittest

from music2visual.audio import analyze_audio, synthetic_audio


class AudioTests(unittest.TestCase):
    def test_synthetic_analysis_is_deterministic(self):
        audio = synthetic_audio(6.0, bpm=100.0)
        first = analyze_audio(audio, bpm_hint=100.0, fps=12)
        second = analyze_audio(audio, bpm_hint=100.0, fps=12)
        self.assertAlmostEqual(first.duration, 6.0, places=2)
        self.assertAlmostEqual(first.bpm, second.bpm)
        self.assertEqual(first.beats, second.beats)
        self.assertEqual(len(first.curves["energy"].values), 72)
        self.assertGreaterEqual(len(first.sections), 1)
