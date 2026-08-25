# Tencent Cloud GPU smoke test

This runbook keeps heavyweight model generation off a constrained laptop.
The repository itself remains lightweight; model weights live on a mounted
Tencent Cloud data disk and are downloaded only by an explicitly selected
adapter.

## Instance preparation

Use an Ubuntu 22.04 GPU image with NVIDIA drivers and `nvidia-smi` working.
Choose VRAM based on the exact model card. Start with the dependency-free
preview to validate storage, FFmpeg and audio I/O before downloading models.

```bash
git clone https://github.com/wangshen310-hub/music2visual.git /data/music2visual
cd /data/music2visual
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m music2visual demo --duration 8 --render --output-dir /data/outputs/smoke
```

## Model cache

Use a data disk, not the boot disk:

```bash
export HF_HOME=/data/model-cache/huggingface
export TORCH_HOME=/data/model-cache/torch
mkdir -p "$HF_HOME" "$TORCH_HOME" /data/outputs
```

The current repository does not automatically download Wan2.2, HuMo, Qwen3-ASR
or Demucs. Add and test one adapter at a time, record its commit and model
license in `MODEL_LICENSES.md`, and keep its cache outside Git.

## Container smoke test

```bash
docker build -t music2visual:latest .
docker run --rm --gpus all \
  -v /data/music2visual:/workspace \
  -v /data/model-cache:/root/.cache \
  -v /data/outputs:/workspace/outputs \
  -w /workspace music2visual:latest \
  demo --duration 8 --render --output-dir outputs/docker-smoke
```

For a long run, use `tmux` or a supervisor, write logs to `/data/outputs`, and
resume at shot boundaries. The Timeline IR makes it possible to regenerate a
failed shot without re-running audio analysis.
