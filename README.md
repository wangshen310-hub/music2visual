# Music2Visual

Music2Visual is a local-first, timeline-driven open-source music-video
workbench. It turns a song, lyrics and lightweight music features into an
editable project containing:

- synchronized lyric, beat, section and feature timelines;
- a creative bible with recurring motifs and a consistent style;
- frame-locked storyboard cards with prompts, seeds, backends and costs ready
  for model adapters;
- deterministic preview rendering through FFmpeg; and
- JSON, SRT and HTML artifacts that can be reviewed or handed to an editor.

The core is intentionally model-agnostic. The repository does **not** bundle
model weights, copyrighted songs or API keys. The same timeline can drive
illustration animation, Wan2.2/HuMo adapters, ComfyUI, Blender or a remote
generation worker.

## Quick start

The dependency-free MVP runs with Python 3.10+.

```bash
python3 -m music2visual demo --output-dir outputs/demo
python3 -m music2visual validate --project outputs/demo/project.json
python3 -m music2visual storyboard --project outputs/demo/project.json
```

If FFmpeg is installed, create a small deterministic preview:

```bash
python3 -m music2visual demo --duration 8 --render --output-dir outputs/demo-8s
```

The preview is a real MP4 with deterministic SVG scenes derived from the
lyrics, style, energy and melody arc, plus burned-in lyric subtitles. It is an
end-to-end renderer smoke test; diffusion models are optional adapters and are
deliberately not downloaded by the default command.

## Analyze your own song

```bash
python3 -m music2visual analyze \
  --audio /path/to/song.wav \
  --lyrics-file examples/demo.lrc \
  --title "My song" \
  --style neon-dream \
  --output-dir outputs/my-song

python3 -m music2visual render \
  --project outputs/my-song/project.json \
  --output outputs/my-song/preview.mp4 \
  --width 1280 --height 720
```

LRC timestamps are used as authoritative cues. Untimed lyrics receive a
transparent duration estimate and a lower confidence score so that a UI can
ask the user to correct them. For MP3/M4A/FLAC, install FFmpeg; WAV files can
be read directly.

## Local web UI

```bash
python3 -m music2visual serve --host 127.0.0.1 --port 8765
```

Open <http://127.0.0.1:8765>. The current UI accepts a local path visible to
the server, runs the analysis pipeline and writes a storyboard. A future
upload endpoint can be added without changing the Timeline IR.

## Timeline design

The project is compiled into three synchronized axes:

1. semantic: lyric lines/words, confidence and visual themes;
2. musical: beats, sections, energy, onset and a pitch proxy; and
3. visual: contiguous integer-frame shots, prompts, references, seeds, takes,
   backend and review status.

All shot boundaries are integer frames. `timeline.assert_valid()` rejects
overlaps, gaps, out-of-range cues and duration drift before rendering.

```json
{
  "start_frame": 192,
  "end_frame": 288,
  "section": "chorus",
  "lyric_indices": [2, 3],
  "motion": "pulse-and-parallax",
  "backend": "wan2.2-optional",
  "seed": 39281012
}
```

The visual compiler maps musical signals to motion curves rather than
illustrating every note literally: rising pitch can push the camera upward,
sustained notes can hold a shot, and dense onsets can increase motion or cut
frequency. Repeated chorus sections reuse motifs to improve coherence.

## Optional model adapters

The clean core is Apache-2.0. Suggested adapters are intentionally separate:

| Capability | Candidate | Integration rule |
| --- | --- | --- |
| vocal separation | [Demucs](https://github.com/facebookresearch/demucs) | external model download |
| music/song ASR | [Qwen3-ASR](https://github.com/QwenLM/Qwen3-ASR) | record model-card terms |
| song structure | [SongFormer](https://github.com/ASLP-lab/SongFormer) | preserve CC-BY attribution |
| pitch | [RMVPE](https://github.com/Dream-High/RMVPE) | optional local worker |
| image/video | [Wan2.2](https://github.com/Wan-Video/Wan2.2) | verify code and weight terms separately |
| human/audio video | [HuMo](https://github.com/Phantom-video/HuMo) | optional high-memory worker |

AGPL projects such as [OpenMontage](https://github.com/calesthio/OpenMontage)
and [BeatSync-Engine](https://github.com/Merserk/BeatSync-Engine) are useful
references but are not copied into the Apache-2.0 core. [MusicVision](https://github.com/tsondo/musicvision)
and [LTX-2](https://github.com/Lightricks/LTX-2) have additional license
constraints; keep them behind explicitly labeled adapters.

## Tencent Cloud GPU test

The local MVP needs no GPU. Full diffusion generation should run on a Tencent
Cloud GPU instance with enough VRAM for the selected model. The official
Wan2.2 examples document 24 GB for the 5B TI2V path and substantially more for
the larger/S2V paths; check the upstream model card before choosing an
instance.

On an Ubuntu GPU instance:

```bash
git clone https://github.com/wangshen310-hub/music2visual.git
cd music2visual
sudo apt-get update && sudo apt-get install -y ffmpeg python3-venv
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m music2visual demo --duration 8 --render --output-dir outputs/tencent-smoke
```

For a containerized worker:

```bash
docker build -t music2visual:latest .
docker run --rm --gpus all -v "$PWD:/workspace" -w /workspace \
  music2visual:latest python -m music2visual demo --duration 8 --render \
  --output-dir outputs/container-smoke
```

See [`deploy/tencentcloud/README.md`](deploy/tencentcloud/README.md) for
storage, GPU, logs and model-cache guidance. Keep model caches on a mounted
data disk rather than the system disk.

## Development

```bash
python3 -m unittest discover -s tests -v
python3 -m compileall -q music2visual
```

The default tests create synthetic audio and do not download models. Tests for
FFmpeg are kept small; production video generation belongs on the cloud worker.

## Repository and data policy

- Core code: Apache-2.0.
- Model weights: never bundled; see [`MODEL_LICENSES.md`](MODEL_LICENSES.md).
- Third-party code: see [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).
- Example media: public-domain/CC0 or user-owned only; see [`DATA_LICENSE.md`](DATA_LICENSE.md).

Users are responsible for rights to music, lyrics, recordings, performances,
images, likenesses and generated outputs they publish.
