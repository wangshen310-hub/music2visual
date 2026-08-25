"""Command-line interface."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .pipeline import analyze_project, load_project, run_demo, save_project
from .render import render_storyboard, render_video
from .server import serve


def _common_project_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--title", default="Untitled song")
    parser.add_argument("--style", default="cinematic-illustration", choices=["cinematic-illustration", "neon-dream", "paper-cut", "minimal-kinetic"])
    parser.add_argument("--fps", type=int, default=24)
    parser.add_argument("--seed", type=int, default=2026)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="music2visual", description="Compile music, lyrics and melody into an editable visual timeline.")
    sub = parser.add_subparsers(dest="command", required=True)

    demo = sub.add_parser("demo", help="Generate a synthetic, reproducible demo project")
    demo.add_argument("--output-dir", default="outputs/demo")
    demo.add_argument("--duration", type=float, default=24.0)
    demo.add_argument("--render", action="store_true", help="Also render a small FFmpeg preview")

    analyze = sub.add_parser("analyze", help="Analyze an audio file and write project artifacts")
    analyze.add_argument("--audio", required=True)
    lyrics_group = analyze.add_mutually_exclusive_group()
    lyrics_group.add_argument("--lyrics-file")
    lyrics_group.add_argument("--lyrics-text", default="")
    analyze.add_argument("--output-dir", default="outputs/project")
    analyze.add_argument("--bpm-hint", type=float)
    _common_project_args(analyze)

    render = sub.add_parser("render", help="Render a project JSON with FFmpeg")
    render.add_argument("--project", required=True)
    render.add_argument("--output", required=True)
    render.add_argument("--fps", type=int)
    render.add_argument("--width", type=int, default=1280)
    render.add_argument("--height", type=int, default=720)

    storyboard = sub.add_parser("storyboard", help="Render an interactive HTML storyboard")
    storyboard.add_argument("--project", required=True)
    storyboard.add_argument("--output")

    validate = sub.add_parser("validate", help="Validate project timeline invariants")
    validate.add_argument("--project", required=True)

    server = sub.add_parser("serve", help="Run the local web UI/API")
    server.add_argument("--host", default="127.0.0.1")
    server.add_argument("--port", type=int, default=8765)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "demo":
        project = run_demo(args.output_dir, args.duration, args.render)
        print(json.dumps({"project": project.id, "output_dir": args.output_dir, "shots": len(project.timeline.shots), "duration": project.timeline.duration}, ensure_ascii=False))
        return 0
    if args.command == "analyze":
        lyrics = args.lyrics_text
        if args.lyrics_file:
            lyrics = Path(args.lyrics_file).read_text(encoding="utf-8")
        project = analyze_project(args.audio, lyrics, args.title, args.style, args.fps, args.seed, args.bpm_hint)
        project_path = save_project(project, args.output_dir)
        storyboard = render_storyboard(project, Path(args.output_dir) / "storyboard.html")
        print(json.dumps({"project": str(project_path), "storyboard": str(storyboard), "shots": len(project.timeline.shots), "bpm": project.timeline.metadata.get("bpm")}, ensure_ascii=False))
        return 0
    if args.command == "render":
        output = render_video(load_project(args.project), args.output, args.fps, args.width, args.height)
        print(output)
        return 0
    if args.command == "storyboard":
        project = load_project(args.project)
        output = args.output or str(Path(args.project).with_name("storyboard.html"))
        print(render_storyboard(project, output))
        return 0
    if args.command == "validate":
        project = load_project(args.project)
        print(json.dumps({"valid": True, "project": project.id, "duration": project.timeline.duration, "shots": len(project.timeline.shots)}))
        return 0
    if args.command == "serve":
        serve(args.host, args.port)
        return 0
    return 2
