import json
import tempfile
import unittest
from pathlib import Path

from music2visual.audio import analyze_audio, synthetic_audio, write_wav
from music2visual.pipeline import build_project, load_project, save_project


class PipelineTests(unittest.TestCase):
    def test_project_round_trip_and_shot_coverage(self):
        with tempfile.TemporaryDirectory() as directory:
            audio_path = Path(directory) / "song.wav"
            audio = synthetic_audio(8.0, bpm=120.0)
            write_wav(audio_path, audio.samples, audio.sample_rate)
            project = build_project(str(audio_path), analyze_audio(audio, bpm_hint=120.0, fps=12), "[00:00.00]hello\n[00:04.00]world", "Test", "neon-dream", 12, 7)
            self.assertEqual(project.timeline.validate(), [])
            project_path = save_project(project, Path(directory) / "out")
            self.assertTrue((Path(directory) / "out" / "shots" / "shot-000.svg").exists())
            reloaded = load_project(project_path)
            self.assertEqual(reloaded.timeline.to_dict(), project.timeline.to_dict())
            self.assertEqual(json.loads(project_path.read_text())["id"], project.id)
