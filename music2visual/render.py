"""Storyboard and FFmpeg renderers.

The renderer deliberately produces a useful video without model weights: each
shot becomes a deterministic color field and lyrics are burned in as ASS
subtitles. Model adapters can replace a shot asset later while keeping the
same frame-locked timeline.
"""

from __future__ import annotations

import hashlib
import html
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from .models import Project, Shot
from .visuals import render_scene_svg


def _shot_color(shot: Shot) -> str:
    digest = hashlib.sha256(f"{shot.id}:{shot.seed}:{shot.section}".encode()).hexdigest()
    # Keep values dark enough for white subtitles.
    red = 24 + int(digest[0:2], 16) // 3
    green = 20 + int(digest[2:4], 16) // 3
    blue = 44 + int(digest[4:6], 16) // 2
    return f"{red:02x}{green:02x}{blue:02x}"


def _ass_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    remainder = seconds % 60
    return f"{hours}:{minutes:02d}:{remainder:05.2f}"


def _write_ass(project: Project, path: Path) -> None:
    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: 1280",
        "PlayResY: 720",
        "WrapStyle: 2",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Default,DejaVu Sans,28,&H00FFFFFF,&H00FFFFFF,&H00101018,&H64000000,0,0,0,0,100,100,0,0,1,2,1,2,60,60,42,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for line in project.timeline.lyrics:
        text = line.text.replace("{", "\\{").replace("}", "\\}").replace("\n", "\\N")
        lines.append(
            f"Dialogue: 0,{_ass_time(line.start)},{_ass_time(line.end)},Default,,0,0,0,,{text}"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def render_storyboard(project: Project, path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    timeline = project.timeline
    rows: list[str] = []
    for shot in timeline.shots:
        lyrics = " ".join(timeline.lyrics[index].text for index in shot.lyric_indices)
        scene = render_scene_svg(shot, project.bible, lyrics, 640, 360)
        rows.append(
            "<article class='shot' style='--accent:#%s'><div class='scene'>%s</div>"
            "<div class='shot-head'><span>%s</span><span>%s → %s</span></div>"
            "<h3>%s · %s</h3><p>%s</p><code>%s</code>"
            "<div class='meta'>energy %.2f · melody %s · %s · backend %s · seed %s</div></article>"
            % (
                _shot_color(shot),
                scene,
                html.escape(shot.id),
                f"{shot.start_frame / timeline.fps:.2f}s",
                f"{shot.end_frame / timeline.fps:.2f}s",
                html.escape(shot.section),
                html.escape(shot.motion),
                html.escape(lyrics or "(no lyric cue)"),
                html.escape(shot.prompt),
                shot.energy,
                html.escape(shot.melody_arc),
                html.escape(shot.status),
                html.escape(shot.backend),
                shot.seed,
            )
        )
    payload = html.escape(json.dumps(project.to_dict(), ensure_ascii=False, indent=2))
    document = f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(project.title)} · Music2Visual</title>
<style>
:root {{ color-scheme: dark; font-family: Inter, system-ui, sans-serif; background:#090a12; color:#f5f6ff; }}
body {{ margin:0; padding:32px; max-width:1200px; margin-inline:auto; }}
.hero {{ border:1px solid #2c3154; border-radius:20px; padding:28px; background:linear-gradient(135deg,#171936,#0f1122); }}
h1 {{ margin:0 0 8px; font-size:clamp(28px,5vw,52px); }}
.summary {{ color:#afb6dc; display:flex; gap:18px; flex-wrap:wrap; }}
.grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(280px,1fr)); gap:14px; margin-top:22px; }}
.shot {{ border:1px solid #2c3154; border-top:5px solid var(--accent); border-radius:14px; padding:16px; background:#121426; min-height:210px; }}
.scene {{ border-radius:10px; overflow:hidden; margin-bottom:12px; background:#080914; }} .scene svg {{ display:block; width:100%; height:auto; }}
.shot-head,.meta {{ color:#9da5d1; font-size:12px; display:flex; justify-content:space-between; gap:8px; }}
.shot h3 {{ margin:18px 0 8px; }} .shot p {{ color:#e6e8ff; min-height:40px; }}
code {{ display:block; color:#aeb8ff; font-size:11px; line-height:1.45; max-height:78px; overflow:auto; white-space:pre-wrap; }}
details {{ margin-top:30px; }} pre {{ max-height:400px; overflow:auto; background:#05060c; padding:16px; border-radius:10px; }}
</style></head><body>
<section class="hero"><h1>{html.escape(project.title)}</h1>
<div class="summary"><span>{timeline.duration:.2f}s</span><span>{timeline.fps} fps</span><span>{len(timeline.lyrics)} lyric lines</span><span>{len(timeline.beats)} beats</span><span>{len(timeline.shots)} shots</span><span>BPM {timeline.metadata.get('bpm','—')}</span></div>
<p>{html.escape(str(project.bible.get('logline','')))}</p></section>
<main class="grid">{''.join(rows)}</main>
<details><summary>Project JSON / provenance</summary><pre>{payload}</pre></details>
</body></html>"""
    path.write_text(document, encoding="utf-8")
    return path


def render_video(
    project: Project,
    output_path: str | Path,
    fps: int | None = None,
    width: int = 1280,
    height: int = 720,
    ffmpeg_bin: str = "ffmpeg",
) -> Path:
    """Render a deterministic preview video and burn in lyric subtitles."""

    project.timeline.assert_valid()
    ffmpeg = shutil.which(ffmpeg_bin)
    if not ffmpeg:
        raise RuntimeError("FFmpeg is required for video output. Install it or run `analyze` for timeline-only output.")
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    render_fps = int(fps or project.timeline.fps)
    ass_path = output.with_suffix(".ass")
    _write_ass(project, ass_path)
    with tempfile.TemporaryDirectory(prefix="music2visual-scenes-") as scene_dir:
        scene_paths: list[Path] = []
        for shot in project.timeline.shots:
            lyrics = " ".join(project.timeline.lyrics[index].text for index in shot.lyric_indices)
            scene_path = Path(scene_dir) / f"{shot.id}.svg"
            scene_path.write_text(render_scene_svg(shot, project.bible, lyrics, width, height), encoding="utf-8")
            scene_paths.append(scene_path)
        cmd: list[str] = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error"]
        durations: list[float] = []
        for shot, scene_path in zip(project.timeline.shots, scene_paths):
            duration = max(1.0 / render_fps, shot.duration_frames / project.timeline.fps)
            durations.append(duration)
            cmd.extend(["-loop", "1", "-framerate", str(render_fps), "-t", f"{duration:.6f}", "-i", str(scene_path)])
        audio_index = len(project.timeline.shots)
        audio_path = Path(project.audio_path)
        if audio_path.exists():
            cmd.extend(["-i", str(audio_path)])
        else:
            cmd.extend(["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"])
        segment_filters: list[str] = []
        for index, duration in enumerate(durations):
            segment_filters.append(
                f"[{index}:v]fps={render_fps},format=yuv420p,trim=duration={duration:.6f},setpts=PTS-STARTPTS[s{index}]"
            )
        segments = "".join(f"[s{index}]" for index in range(audio_index))
        escaped_ass = str(ass_path.resolve()).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
        filter_complex = (
            ";".join(segment_filters)
            + f";{segments}concat=n={audio_index}:v=1:a=0[base];"
            f"[base]subtitles='{escaped_ass}':force_style='FontName=DejaVu Sans,FontSize=28'[vout]"
        )
        cmd.extend(
            [
                "-filter_complex",
                filter_complex,
                "-map",
                "[vout]",
                "-map",
                f"{audio_index}:a:0",
                "-t",
                f"{project.timeline.duration:.6f}",
                "-r",
                str(render_fps),
                "-c:v",
                "libx264",
                "-preset",
                "ultrafast",
                "-crf",
                "28",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "128k",
                "-shortest",
                "-movflags",
                "+faststart",
                str(output),
            ]
        )
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg render failed:\n{result.stderr[-4000:]}")
    return output
