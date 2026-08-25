import unittest

from music2visual.lyrics import align_plain_lyrics, parse_lrc, to_srt


class LyricsTests(unittest.TestCase):
    def test_lrc_multiple_timestamps_and_word_cues(self):
        lines = parse_lrc("[00:01.00][00:02.00]hello\n[00:03.50]world", 5.0)
        self.assertEqual([line.text for line in lines], ["hello", "hello", "world"])
        self.assertAlmostEqual(lines[0].start, 1.0)
        self.assertLessEqual(lines[0].end, lines[1].start)
        self.assertEqual(lines[0].words[0].text, "hello")

    def test_plain_lyrics_are_marked_estimated(self):
        lines = align_plain_lyrics("第一句\nsecond line", 10.0)
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[0].confidence, 0.45)
        self.assertAlmostEqual(lines[-1].end, 10.0)
        self.assertIn("00:00:00,000", to_srt(lines))
