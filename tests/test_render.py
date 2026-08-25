import tempfile
import unittest
from pathlib import Path

from music2visual.audio import analyze_audio, synthetic_audio
from music2visual.pipeline import build_project
from music2visual.render import render_storyboard


class RenderTests(unittest.TestCase):
    def test_storyboard_is_a_self_contained_html_artifact(self):
        with tempfile.TemporaryDirectory() as directory:
            audio = synthetic_audio(3.0)
            project = build_project("synthetic.wav", analyze_audio(audio, bpm_hint=100.0, fps=12), "[00:00.00]hello", "HTML test", "paper-cut", 12, 1)
            path = render_storyboard(project, Path(directory) / "storyboard.html")
            html = path.read_text(encoding="utf-8")
            self.assertIn("HTML test", html)
            self.assertIn("shot-", html)
            self.assertIn("Project JSON", html)
