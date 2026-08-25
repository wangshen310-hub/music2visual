"""Portable data structures for the music-to-visual timeline.

The timeline is deliberately model-agnostic.  A shot can be rendered by a
local illustration renderer, a video diffusion model, a remote API, or an
editorial tool without changing the audio analysis artifacts.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class WordCue:
    text: str
    start: float
    end: float
    confidence: float = 1.0


@dataclass
class LyricLine:
    text: str
    start: float
    end: float
    words: list[WordCue] = field(default_factory=list)
    confidence: float = 1.0
    source: str = "provided"


@dataclass
class Beat:
    time: float
    strength: float = 1.0
    kind: str = "beat"


@dataclass
class Section:
    label: str
    start: float
    end: float
    energy: float = 0.5
    index: int = 0


@dataclass
class FeatureCurve:
    name: str
    values: list[float]
    sample_rate: float
    unit: str = "normalized"

    def value_at(self, time: float) -> float:
        if not self.values:
            return 0.0
        index = int(max(0.0, time) * self.sample_rate)
        return float(self.values[min(index, len(self.values) - 1)])


@dataclass
class Shot:
    id: str
    start_frame: int
    end_frame: int
    section: str
    lyric_indices: list[int] = field(default_factory=list)
    prompt: str = ""
    style: str = "cinematic-illustration"
    energy: float = 0.5
    motion: str = "slow-push"
    melody_arc: str = "steady"
    feature_snapshot: dict[str, float] = field(default_factory=dict)
    backend: str = "illustration"
    seed: int = 0
    status: str = "draft"
    takes: list[dict[str, Any]] = field(default_factory=list)

    @property
    def duration_frames(self) -> int:
        return max(0, self.end_frame - self.start_frame)


@dataclass
class Timeline:
    duration: float
    fps: int = 24
    sample_rate: int = 16000
    lyrics: list[LyricLine] = field(default_factory=list)
    beats: list[Beat] = field(default_factory=list)
    sections: list[Section] = field(default_factory=list)
    curves: dict[str, FeatureCurve] = field(default_factory=dict)
    shots: list[Shot] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def frame_count(self) -> int:
        return max(1, int(round(self.duration * self.fps)))

    def validate(self) -> list[str]:
        errors: list[str] = []
        if self.duration <= 0:
            errors.append("duration must be positive")
        if self.fps <= 0:
            errors.append("fps must be positive")
        if self.sample_rate <= 0:
            errors.append("sample_rate must be positive")
        last = -1e-9
        for index, line in enumerate(self.lyrics):
            if line.start < -1e-6 or line.end < line.start - 1e-6:
                errors.append(f"lyric {index} has invalid range")
            if line.start < last - 1e-6:
                errors.append(f"lyrics are not sorted at index {index}")
            last = line.start
            if line.end > self.duration + 0.1:
                errors.append(f"lyric {index} exceeds duration")
        last = -1e-9
        for index, beat in enumerate(self.beats):
            if beat.time < -1e-6 or beat.time > self.duration + 0.1:
                errors.append(f"beat {index} is outside the timeline")
            if beat.time < last - 1e-6:
                errors.append(f"beats are not sorted at index {index}")
            last = beat.time
        for index, section in enumerate(self.sections):
            if section.start < -1e-6 or section.end <= section.start:
                errors.append(f"section {index} has invalid range")
            if section.end > self.duration + 0.1:
                errors.append(f"section {index} exceeds duration")
        if self.shots:
            if self.shots[0].start_frame != 0:
                errors.append("shots must start at frame 0")
            expected = 0
            for index, shot in enumerate(self.shots):
                if shot.start_frame != expected:
                    errors.append(f"shot {index} does not start where the previous shot ends")
                if shot.end_frame <= shot.start_frame:
                    errors.append(f"shot {index} has an empty range")
                if shot.end_frame > self.frame_count:
                    errors.append(f"shot {index} exceeds frame_count")
                expected = shot.end_frame
            if expected != self.frame_count:
                errors.append("shots do not cover the complete timeline")
        return errors

    def assert_valid(self) -> None:
        errors = self.validate()
        if errors:
            raise ValueError("Invalid timeline: " + "; ".join(errors))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Timeline":
        lyrics = []
        for item in data.get("lyrics", []):
            words = [WordCue(**word) for word in item.get("words", [])]
            lyrics.append(LyricLine(words=words, **{k: v for k, v in item.items() if k != "words"}))
        curves = {name: FeatureCurve(**value) for name, value in data.get("curves", {}).items()}
        return cls(
            duration=float(data["duration"]),
            fps=int(data.get("fps", 24)),
            sample_rate=int(data.get("sample_rate", 16000)),
            lyrics=lyrics,
            beats=[Beat(**item) for item in data.get("beats", [])],
            sections=[Section(**item) for item in data.get("sections", [])],
            curves=curves,
            shots=[Shot(**item) for item in data.get("shots", [])],
            metadata=data.get("metadata", {}),
        )


@dataclass
class Project:
    id: str
    title: str
    audio_path: str
    timeline: Timeline
    bible: dict[str, Any] = field(default_factory=dict)
    provenance: dict[str, Any] = field(default_factory=dict)
    version: str = "0.1.0"

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "audio_path": self.audio_path,
            "timeline": self.timeline.to_dict(),
            "bible": self.bible,
            "provenance": self.provenance,
            "version": self.version,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Project":
        return cls(
            id=str(data["id"]),
            title=str(data.get("title", "Untitled")),
            audio_path=str(data.get("audio_path", "")),
            timeline=Timeline.from_dict(data["timeline"]),
            bible=data.get("bible", {}),
            provenance=data.get("provenance", {}),
            version=str(data.get("version", "0.1.0")),
        )
