# Third-party notices

Music2Visual is an orchestration project. Optional adapters download or call
third-party models and tools; those artifacts are **not** bundled in this
repository. Users must accept each upstream license before downloading them.

The default, dependency-free MVP intentionally uses deterministic Python
analysis and FFmpeg when available. Suggested optional integrations include:

- Demucs (MIT): source separation.
- Qwen3-ASR (Apache-2.0): multilingual speech/music recognition and timestamps.
- all-in-one (MIT): beat, downbeat and song-section analysis.
- RMVPE (Apache-2.0): vocal pitch estimation.
- Wan2.2 (repository Apache-2.0; verify model-card terms): video generation.
- HuMo (verify repository and model-card terms): human-centric audio/video generation.
- SongFormer (CC-BY-4.0): song structure analysis; preserve attribution when used.

Code licenses and model-weight/data licenses can differ. Check the upstream
repository and model card at download time and update `MODEL_LICENSES.md`.
