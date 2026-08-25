"""Small deterministic SVG scene generator for the no-model preview path."""

from __future__ import annotations

import hashlib
import html
from pathlib import Path

from .models import Project, Shot

PALETTE = {
    "midnight blue": "#101a45",
    "amber light": "#eaa84f",
    "violet haze": "#7856c8",
    "electric cyan": "#20d8df",
    "magenta": "#e75baf",
    "deep indigo": "#1d1b59",
    "warm paper": "#e9d5a4",
    "forest green": "#315b4c",
    "coral red": "#dd6e5e",
    "black": "#0b0c11",
    "white": "#f5f5eb",
    "one accent color": "#8d77ff",
}


def _palette_color(value: str) -> str:
    return PALETTE.get(value, "#6f78c9")


def render_scene_svg(shot: Shot, bible: dict, lyric_text: str = "", width: int = 640, height: int = 360) -> str:
    digest = hashlib.sha256(f"{shot.seed}:{shot.id}:{shot.melody_arc}".encode()).hexdigest()
    palette = [_palette_color(str(item)) for item in bible.get("palette", [])] or ["#11162e", "#6f78c9", "#f3b562"]
    while len(palette) < 3:
        palette.append(palette[-1])
    x = 90 + int(digest[0:2], 16) % 460
    y = 80 + int(digest[2:4], 16) % 180
    radius = 42 + int(shot.energy * 80)
    direction = 1 if shot.melody_arc != "falling" else -1
    motif = html.escape(", ".join(str(item) for item in bible.get("themes", [])[:3]))
    lyric = html.escape(lyric_text[:48] or shot.section)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{lyric}">
<defs><linearGradient id="g-{shot.id}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{palette[0]}"/><stop offset="0.55" stop-color="{palette[1]}"/><stop offset="1" stop-color="{palette[2]}"/></linearGradient>
<filter id="glow-{shot.id}"><feGaussianBlur stdDeviation="14" result="blur"/><feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>
<rect width="{width}" height="{height}" fill="url(#g-{shot.id})"/>
<circle cx="{x}" cy="{y}" r="{radius}" fill="{palette[2]}" opacity="0.62" filter="url(#glow-{shot.id})"/>
<circle cx="{width-x//2}" cy="{height-y//3}" r="{max(16, radius//3)}" fill="{palette[1]}" opacity="0.72"/>
<path d="M0 {height-70} Q {width//3} {height-170 + direction*18} {width//2} {height-90} T {width} {height-150 + direction*26}" fill="none" stroke="{palette[0]}" stroke-width="18" opacity="0.65"/>
<text x="32" y="42" fill="#ffffff" opacity="0.72" font-family="sans-serif" font-size="14" letter-spacing="2">{html.escape(shot.section.upper())} · {html.escape(shot.melody_arc.upper())}</text>
<text x="32" y="{height-34}" fill="#ffffff" font-family="sans-serif" font-size="20">{lyric}</text>
<text x="32" y="{height-12}" fill="#ffffff" opacity="0.56" font-family="sans-serif" font-size="11">motifs: {motif} · motion: {html.escape(shot.motion)}</text>
</svg>"""


def write_scene_assets(project: Project, directory: str | Path) -> list[Path]:
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for shot in project.timeline.shots:
        lyric_text = " ".join(project.timeline.lyrics[index].text for index in shot.lyric_indices)
        path = directory / f"{shot.id}.svg"
        path.write_text(render_scene_svg(shot, project.bible, lyric_text), encoding="utf-8")
        paths.append(path)
    return paths
