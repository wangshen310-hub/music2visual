"""End-to-end analysis pipeline and project persistence."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from .audio import AudioAnalysis, analyze_audio, decode_audio, synthetic_audio, write_wav
from .creative import build_bible, compile_shots
from .lyrics import parse_lyrics, to_srt
from .models import Project, Timeline


def _project_id(title: str, audio_path: str, duration: float, seed: int) -> str:
    source = f"{title}|{audio_path}|{duration:.6f}|{seed}".encode("utf-8")
    return hashlib.sha256(source).hexdigest()[:12]


def build_project(
    audio_path: str,
    analysis: AudioAnalysis,
    lyrics_text: str = "",
    title: str = "Untitled song",
    style: str = "cinematic-illustration",
    fps: int = 24,
    seed: int = 0,
) -> Project:
    lyrics = parse_lyrics(lyrics_text, analysis.duration, "provided") if lyrics_text.strip() else []
    timeline = Timeline(
        duration=analysis.duration,
        fps=fps,
        sample_rate=analysis.sample_rate,
        lyrics=lyrics,
        beats=analysis.beats,
        sections=analysis.sections,
        curves=analysis.curves,
        metadata={"bpm": round(analysis.bpm, 3), "analyzer": "music2visual-lite"},
    )
    bible = build_bible(title, lyrics, analysis.sections, style, seed)
    timeline.shots = compile_shots(timeline, bible, seed)
    timeline.assert_valid()
    return Project(
        id=_project_id(title, audio_path, analysis.duration, seed),
        title=title,
        audio_path=str(Path(audio_path).expanduser()),
        timeline=timeline,
        bible=bible,
        provenance={
            "pipeline": "music2visual-lite",
            "version": "0.1.0",
            "seed": seed,
            "audio_analysis": "energy/onset/autocorrelation beat proxy",
            "lyrics_alignment": "LRC or transparent duration estimate",
        },
    )


def analyze_project(
    audio_path: str,
    lyrics_text: str = "",
    title: str = "Untitled song",
    style: str = "cinematic-illustration",
    fps: int = 24,
    seed: int = 0,
    bpm_hint: float | None = None,
) -> Project:
    audio = decode_audio(audio_path)
    analysis = analyze_audio(audio, bpm_hint=bpm_hint, fps=fps)
    return build_project(audio_path, analysis, lyrics_text, title, style, fps, seed)


def save_project(project: Project, output_dir: str | Path) -> Path:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    (output / "project.json").write_text(json.dumps(project.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    (output / "timeline.json").write_text(json.dumps(project.timeline.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    (output / "bible.json").write_text(json.dumps(project.bible, ensure_ascii=False, indent=2), encoding="utf-8")
    (output / "subtitles.srt").write_text(to_srt(project.timeline.lyrics), encoding="utf-8")
    from .visuals import write_scene_assets

    write_scene_assets(project, output / "shots")
    return output / "project.json"


def load_project(path: str | Path) -> Project:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    project = Project.from_dict(data)
    project.timeline.assert_valid()
    return project


def run_demo(output_dir: str | Path, duration: float = 24.0, render: bool = False) -> Project:
    """Create a reproducible project without downloading any model or asset."""

    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    audio_path = output / "demo.wav"
    audio = synthetic_audio(duration=duration, bpm=100.0)
    write_wav(audio_path, audio.samples, audio.sample_rate)
    lyrics = "[00:00.00]夜色落在窗边\n[00:04.00]一颗星沿着旋律远行\n[00:08.00]当副歌点亮沉默\n[00:12.00]我们在光里重新相遇\n[00:16.00]风把旧梦写成新的颜色\n[00:20.00]让每一次呼吸都变成画面"
    project = build_project(str(audio_path), analyze_audio(audio, bpm_hint=100.0), lyrics, "Demo: 夜色沿着旋律", "neon-dream", 12, 2026)
    save_project(project, output)
    if render:
        from .render import render_storyboard, render_video

        render_storyboard(project, output / "storyboard.html")
        render_video(project, output / "demo.mp4", fps=12, width=640, height=360)
    return project
