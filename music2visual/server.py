"""Small local HTTP API for inspecting and rendering projects."""

from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .pipeline import analyze_project, load_project, save_project
from .render import render_storyboard, render_video


INDEX = Path(__file__).with_name("web") / "index.html"


class Music2VisualHandler(BaseHTTPRequestHandler):
    server_version = "Music2Visual/0.1"

    def _send(self, status: int, payload: object, content_type: str = "application/json") -> None:
        body = payload.encode("utf-8") if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path == "/":
            self._send(200, INDEX.read_text(encoding="utf-8"), "text/html")
        elif path == "/api/health":
            self._send(200, {"ok": True, "service": "music2visual", "version": "0.1.0"})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        try:
            size = int(self.headers.get("Content-Length", "0"))
            data = json.loads(self.rfile.read(size) or b"{}")
            if path == "/api/analyze":
                self._analyze(data)
            elif path == "/api/render":
                self._render(data)
            else:
                self._send(404, {"error": "not found"})
        except Exception as error:  # local API should return actionable errors
            self._send(400, {"error": str(error)})

    def _analyze(self, data: dict) -> None:
        audio_path = str(data.get("audio_path", ""))
        if not audio_path:
            raise ValueError("audio_path is required; use `demo` for a generated fixture")
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        output_dir = Path(data.get("output_dir") or f"outputs/web-{timestamp}")
        project = analyze_project(
            audio_path,
            str(data.get("lyrics", "")),
            str(data.get("title", "Untitled song")),
            str(data.get("style", "cinematic-illustration")),
            int(data.get("fps", 24)),
            int(data.get("seed", 0)),
            float(data["bpm_hint"]) if data.get("bpm_hint") else None,
        )
        project_path = save_project(project, output_dir)
        storyboard_path = render_storyboard(project, output_dir / "storyboard.html")
        self._send(200, {"project": project.to_dict(), "project_path": str(project_path), "storyboard": str(storyboard_path)})

    def _render(self, data: dict) -> None:
        project = load_project(data["project_path"])
        output = render_video(
            project,
            data.get("output_path") or str(Path(data["project_path"]).with_name("preview.mp4")),
            int(data.get("fps", project.timeline.fps)),
            int(data.get("width", 1280)),
            int(data.get("height", 720)),
        )
        self._send(200, {"video": str(output)})

    def log_message(self, format: str, *args: object) -> None:
        print(f"[music2visual] {format % args}")


def serve(host: str = "127.0.0.1", port: int = 8765) -> None:
    httpd = ThreadingHTTPServer((host, port), Music2VisualHandler)
    print(f"Music2Visual UI: http://{host}:{port}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
