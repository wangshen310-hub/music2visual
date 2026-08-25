import shutil
import tempfile
import unittest
from pathlib import Path

from music2visual.audio import analyze_audio, synthetic_audio, write_wav
from music2visual.pipeline import build_project
from music2visual.render import render_video


@unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg is not installed")
class VideoTests(unittest.TestCase):
    def test_short_svg_video_render(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            audio = synthetic_audio(1.0, bpm=120.0)
            audio_path = root / "song.wav"
            write_wav(audio_path, audio.samples, audio.sample_rate)
            project = build_project(str(audio_path), analyze_audio(audio, bpm_hint=120.0, fps=6), "[00:00.00]hello", "Video test", "minimal-kinetic", 6, 4)
            output = render_video(project, root / "preview.mp4", fps=6, width=160, height=90)
            self.assertGreater(output.stat().st_size, 1000)
