"""Deterministic lyric-to-storyboard compilation."""

from __future__ import annotations

import hashlib
import re
from typing import Any

from .models import LyricLine, Section, Shot, Timeline

STYLE_PRESETS: dict[str, dict[str, Any]] = {
    "cinematic-illustration": {
        "palette": ["midnight blue", "amber light", "violet haze"],
        "camera": "slow cinematic camera with layered depth",
        "texture": "hand-painted grain and soft atmospheric light",
    },
    "neon-dream": {
        "palette": ["electric cyan", "magenta", "deep indigo"],
        "camera": "fluid parallax with neon trails",
        "texture": "glowing particles and glass refraction",
    },
    "paper-cut": {
        "palette": ["warm paper", "forest green", "coral red"],
        "camera": "gentle multiplane paper movement",
        "texture": "visible paper fibers and cutout shadows",
    },
    "minimal-kinetic": {
        "palette": ["black", "white", "one accent color"],
        "camera": "precise graphic movement synchronized to beats",
        "texture": "clean typography and geometric shapes",
    },
}


def _keywords(lines: list[LyricLine]) -> list[str]:
    text = " ".join(line.text for line in lines)
    tokens = re.findall(r"[A-Za-z][A-Za-z'-]{2,}|[\u4e00-\u9fff]", text.lower())
    stop = {"the", "and", "you", "that", "with", "from", "this", "在", "的", "了", "是", "我", "你"}
    counts: dict[str, int] = {}
    for token in tokens:
        if token not in stop:
            counts[token] = counts.get(token, 0) + 1
    return [token for token, _ in sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:12]]


def build_bible(title: str, lines: list[LyricLine], sections: list[Section], style: str, seed: int = 0) -> dict[str, Any]:
    preset = STYLE_PRESETS.get(style, STYLE_PRESETS["cinematic-illustration"])
    keywords = _keywords(lines)
    hook = keywords[:3] or ["light", "motion", "memory"]
    return {
        "title": title,
        "logline": f"A visual journey through {', '.join(hook)} shaped by the song's emotional arc.",
        "themes": hook,
        "characters": [{"id": "protagonist", "description": "a consistent solitary traveler", "reference": None}],
        "locations": ["a dreamlike city at night", "an open horizon", "a room filled with moving light"],
        "style": style,
        "palette": preset["palette"],
        "camera_language": preset["camera"],
        "texture": preset["texture"],
        "section_arc": [section.label for section in sections],
        "seed": seed,
        "anti_literalization": "Use recurring visual motifs and emotional metaphors; do not illustrate every lyric literally.",
    }


def _nearest_beat(time: float, beats: list[float], minimum: float) -> float:
    candidates = [beat for beat in beats if beat >= minimum - 1e-6]
    if not candidates:
        return time
    return min(candidates, key=lambda beat: abs(beat - time))


def compile_shots(timeline: Timeline, bible: dict[str, Any], seed: int = 0) -> list[Shot]:
    """Compile section/lyric/beat information into contiguous shot cards."""

    sections = timeline.sections or [Section("song", 0.0, timeline.duration, 0.5, 0)]
    beat_times = [beat.time for beat in timeline.beats]
    if len(beat_times) >= 2:
        beat_period = max(0.25, beat_times[1] - beat_times[0])
    else:
        beat_period = 0.5
    step = max(2.5, beat_period * 8.0)  # two bars at a common 4/4 meter
    style = str(bible.get("style", "cinematic-illustration"))
    shots: list[Shot] = []
    shot_index = 0
    for section in sections:
        cursor = section.start
        while cursor < section.end - 1e-6:
            target_end = min(section.end, cursor + step)
            if target_end < section.end - 0.2 and beat_times:
                target_end = _nearest_beat(target_end, beat_times, cursor + 1.0)
                target_end = min(section.end, max(cursor + 1.0, target_end))
            lyric_indices = [
                index
                for index, line in enumerate(timeline.lyrics)
                if line.end > cursor + 1e-6 and line.start < target_end - 1e-6
            ]
            energy = sum(section.energy for _ in [0])
            if timeline.curves.get("energy"):
                samples = [timeline.curves["energy"].value_at(cursor), timeline.curves["energy"].value_at(target_end)]
                energy = sum(samples) / len(samples)
            melody_arc = "steady"
            melody_curve = timeline.curves.get("pitch_proxy")
            if melody_curve:
                pitch_start = melody_curve.value_at(cursor)
                pitch_end = melody_curve.value_at(target_end)
                delta = pitch_end - pitch_start
                if delta > 0.08:
                    melody_arc = "rising"
                elif delta < -0.08:
                    melody_arc = "falling"
            onset_curve = timeline.curves.get("onset")
            onset_value = onset_curve.value_at(cursor) if onset_curve else 0.0
            if energy > 0.72:
                motion = "pulse-and-parallax"
            elif energy > 0.48:
                motion = "orbit-and-push"
            else:
                motion = "slow-push"
            if melody_arc == "rising" and motion == "slow-push":
                motion = "lift-and-reveal"
            elif melody_arc == "falling" and motion == "slow-push":
                motion = "descend-and-dissolve"
            if section.label in {"chorus", "bridge"} and energy > 0.58:
                backend = "wan2.2-optional"
            else:
                backend = "illustration"
            lyric_text = " ".join(timeline.lyrics[index].text for index in lyric_indices) or section.label
            prompt = (
                f"{style} music-video shot; {bible.get('texture', '')}; "
                f"palette {', '.join(bible.get('palette', []))}; "
                f"recurring protagonist and visual motifs {', '.join(bible.get('themes', []))}; "
                f"emotion of {section.label}; lyric idea: {lyric_text}; melody arc {melody_arc}; "
                f"onset intensity {onset_value:.2f}; {motion}; no text in generated image"
            )
            digest = hashlib.sha256(f"{seed}:{shot_index}:{cursor:.3f}:{prompt}".encode()).hexdigest()
            shot_seed = int(digest[:8], 16)
            shots.append(
                Shot(
                    id=f"shot-{shot_index:03d}",
                    start_frame=int(round(cursor * timeline.fps)),
                    end_frame=int(round(target_end * timeline.fps)),
                    section=section.label,
                    lyric_indices=lyric_indices,
                    prompt=prompt,
                    style=style,
                    energy=max(0.0, min(1.0, energy)),
                    motion=motion,
                    melody_arc=melody_arc,
                    feature_snapshot={"energy": round(float(energy), 4), "onset": round(float(onset_value), 4)},
                    backend=backend,
                    seed=shot_seed,
                )
            )
            cursor = target_end
            shot_index += 1
    if not shots:
        shots.append(Shot("shot-000", 0, timeline.frame_count, "song", prompt="abstract music visual"))
    shots[0].start_frame = 0
    shots[-1].end_frame = timeline.frame_count
    for index in range(1, len(shots)):
        shots[index].start_frame = shots[index - 1].end_frame
    return shots
