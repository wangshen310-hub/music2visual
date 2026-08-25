"""Dependency-free audio decoding and lightweight music analysis.

The default analyzer is intentionally deterministic and small enough to run in
CI.  Optional heavyweight analyzers (Demucs, SongFormer, RMVPE, librosa, or
Qwen3-ASR) can replace individual outputs through adapters later.
"""

from __future__ import annotations

import math
import shutil
import struct
import subprocess
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from .models import Beat, FeatureCurve, Section


@dataclass
class AudioData:
    sample_rate: int
    samples: list[float]
    channels: int = 1

    @property
    def duration(self) -> float:
        return len(self.samples) / self.sample_rate if self.sample_rate else 0.0


@dataclass
class AudioAnalysis:
    duration: float
    sample_rate: int
    bpm: float
    beats: list[Beat]
    sections: list[Section]
    curves: dict[str, FeatureCurve]


def _pcm_to_float(raw: bytes, sample_width: int, channels: int) -> list[float]:
    if sample_width == 1:
        values = [(byte - 128) / 128.0 for byte in raw]
    elif sample_width == 2:
        count = len(raw) // 2
        values = [value / 32768.0 for value in struct.unpack("<" + "h" * count, raw)]
    elif sample_width == 3:
        values = []
        for index in range(0, len(raw) - 2, 3):
            value = raw[index] | (raw[index + 1] << 8) | (raw[index + 2] << 16)
            if value & 0x800000:
                value -= 1 << 24
            values.append(value / 8388608.0)
    elif sample_width == 4:
        count = len(raw) // 4
        values = [value / 2147483648.0 for value in struct.unpack("<" + "i" * count, raw)]
    else:
        raise ValueError(f"Unsupported PCM sample width: {sample_width} bytes")
    if channels <= 1:
        return values
    return [sum(values[index : index + channels]) / channels for index in range(0, len(values), channels)]


def read_wav(path: str | Path) -> AudioData:
    """Read a PCM WAV and downmix it to a mono float list."""

    with wave.open(str(path), "rb") as handle:
        channels = handle.getnchannels()
        sample_rate = handle.getframerate()
        sample_width = handle.getsampwidth()
        frames = handle.readframes(handle.getnframes())
    return AudioData(sample_rate, _pcm_to_float(frames, sample_width, channels), 1)


def decode_audio(path: str | Path, sample_rate: int = 16000) -> AudioData:
    """Decode WAV directly or use FFmpeg for common compressed formats."""

    path = Path(path)
    if path.suffix.lower() == ".wav":
        audio = read_wav(path)
        if audio.sample_rate == sample_rate:
            return audio
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError(
            f"Cannot decode {path}. Install FFmpeg or provide a {sample_rate} Hz PCM WAV."
        )
    command = [
        ffmpeg,
        "-v",
        "error",
        "-i",
        str(path),
        "-f",
        "f32le",
        "-ac",
        "1",
        "-ar",
        str(sample_rate),
        "-",
    ]
    result = subprocess.run(command, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    count = len(result.stdout) // 4
    samples = list(struct.unpack("<" + "f" * count, result.stdout))
    return AudioData(sample_rate, samples, 1)


def write_wav(path: str | Path, samples: Iterable[float], sample_rate: int = 16000) -> None:
    """Write mono 16-bit PCM. Useful for reproducible demos and tests."""

    clipped = [max(-1.0, min(1.0, float(value))) for value in samples]
    raw = struct.pack("<" + "h" * len(clipped), *(int(value * 32767) for value in clipped))
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sample_rate)
        handle.writeframes(raw)


def synthetic_audio(duration: float = 24.0, sample_rate: int = 16000, bpm: float = 100.0) -> AudioData:
    """Create a small deterministic song-like signal without external assets."""

    length = max(1, int(duration * sample_rate))
    beat_period = 60.0 / bpm
    samples: list[float] = []
    for index in range(length):
        time = index / sample_rate
        tone = 0.18 * math.sin(2 * math.pi * 220 * time)
        tone += 0.08 * math.sin(2 * math.pi * 329.63 * time)
        phase = time % beat_period
        click = 0.45 * math.exp(-phase * 75.0) if phase < 0.12 else 0.0
        bass_phase = time % (beat_period * 2)
        bass = 0.12 * math.exp(-bass_phase * 22.0) if bass_phase < 0.18 else 0.0
        samples.append(tone + click + bass)
    return AudioData(sample_rate, samples)


def _window_rms(samples: list[float], window: int, hop: int) -> list[float]:
    values: list[float] = []
    for start in range(0, max(1, len(samples) - window + 1), hop):
        chunk = samples[start : start + window]
        if not chunk:
            break
        values.append(math.sqrt(sum(value * value for value in chunk) / len(chunk)))
    return values


def _normalize(values: list[float]) -> list[float]:
    if not values:
        return []
    low = min(values)
    high = max(values)
    if high - low < 1e-9:
        return [0.5 for _ in values]
    return [(value - low) / (high - low) for value in values]


def _resample(values: list[float], source_rate: float, target_rate: float, length: int) -> list[float]:
    if not values:
        return [0.0] * length
    result: list[float] = []
    for index in range(length):
        source_index = index * source_rate / target_rate
        left = min(len(values) - 1, int(source_index))
        right = min(len(values) - 1, left + 1)
        fraction = source_index - left
        result.append(values[left] * (1.0 - fraction) + values[right] * fraction)
    return result


def _estimate_bpm(envelope: list[float], hop_seconds: float, hint: float | None = None) -> float:
    if hint and hint > 0:
        return float(hint)
    if len(envelope) < 8:
        return 120.0
    mean = sum(envelope) / len(envelope)
    centered = [value - mean for value in envelope]
    best_score = float("-inf")
    best_lag = int(0.5 / hop_seconds)
    min_lag = max(1, int(60.0 / 180.0 / hop_seconds))
    max_lag = min(len(envelope) - 1, int(60.0 / 55.0 / hop_seconds))
    for lag in range(min_lag, max_lag + 1):
        score = sum(centered[index] * centered[index - lag] for index in range(lag, len(centered)))
        score /= max(1, len(centered) - lag)
        if score > best_score:
            best_score, best_lag = score, lag
    return max(55.0, min(180.0, 60.0 / (best_lag * hop_seconds)))


def _detect_beats(envelope: list[float], hop_seconds: float, duration: float, bpm: float) -> list[Beat]:
    if not envelope:
        return [Beat(0.0, 1.0, "downbeat")]
    onset = [0.0]
    for index in range(1, len(envelope)):
        onset.append(max(0.0, envelope[index] - envelope[index - 1]))
    mean = sum(onset) / len(onset)
    variance = sum((value - mean) ** 2 for value in onset) / len(onset)
    threshold = mean + math.sqrt(variance) * 0.25
    period = 60.0 / bpm
    min_gap = max(1, int(period * 0.45 / hop_seconds))
    peaks: list[int] = []
    for index in range(1, len(onset) - 1):
        if onset[index] < threshold:
            continue
        if onset[index] >= onset[index - 1] and onset[index] >= onset[index + 1]:
            if not peaks or index - peaks[-1] >= min_gap:
                peaks.append(index)
            elif onset[index] > onset[peaks[-1]]:
                peaks[-1] = index
    if len(peaks) < max(2, int(duration / period * 0.35)):
        count = max(1, int(math.ceil(duration / period)))
        return [Beat(min(duration, index * period), 1.0, "downbeat" if index % 4 == 0 else "beat") for index in range(count)]
    strengths = _normalize([onset[index] for index in peaks])
    return [
        Beat(min(duration, index * hop_seconds), 0.45 + 0.55 * strength, "beat")
        for index, strength in zip(peaks, strengths)
    ]


def _sectionize(duration: float, beats: list[Beat], energy: FeatureCurve) -> list[Section]:
    period = 60.0 / 120.0
    if len(beats) >= 2:
        period = max(0.25, beats[1].time - beats[0].time)
    segment_length = max(4.0, period * 16.0)
    labels = ["intro", "verse", "pre-chorus", "chorus", "verse", "bridge", "chorus", "outro"]
    sections: list[Section] = []
    start = 0.0
    index = 0
    while start < duration - 1e-6:
        end = min(duration, start + segment_length)
        samples = [energy.value_at(time) for time in (start, (start + end) / 2.0, max(start, end - 0.01))]
        sections.append(Section(labels[index % len(labels)], start, end, sum(samples) / len(samples), index))
        start = end
        index += 1
    if sections:
        sections[-1].end = duration
    return sections


def analyze_audio(audio: AudioData, bpm_hint: float | None = None, fps: int = 24) -> AudioAnalysis:
    """Extract deterministic energy, onset, beat, section and pitch proxies."""

    if not audio.samples:
        raise ValueError("Audio contains no samples")
    window = max(16, int(audio.sample_rate * 0.05))
    hop = max(8, int(audio.sample_rate * 0.05))
    rms = _window_rms(audio.samples, window, hop)
    normalized_rms = _normalize(rms)
    hop_seconds = hop / audio.sample_rate
    bpm = _estimate_bpm(normalized_rms, hop_seconds, bpm_hint)
    beats = _detect_beats(normalized_rms, hop_seconds, audio.duration, bpm)
    frame_count = max(1, int(round(audio.duration * fps)))
    energy = FeatureCurve("energy", _resample(normalized_rms, 1.0 / hop_seconds, fps, frame_count), fps)
    onset = [0.0] + [max(0.0, normalized_rms[index] - normalized_rms[index - 1]) for index in range(1, len(normalized_rms))]
    onset = _normalize(onset)
    onset_curve = FeatureCurve("onset", _resample(onset, 1.0 / hop_seconds, fps, frame_count), fps)
    zero_crossings: list[float] = []
    for index in range(0, len(audio.samples), hop):
        chunk = audio.samples[index : index + window]
        crossings = sum(1 for left, right in zip(chunk, chunk[1:]) if (left < 0) != (right < 0))
        zero_crossings.append(min(1.0, crossings / max(1, len(chunk)) * 8.0))
    pitch_curve = FeatureCurve("pitch_proxy", _resample(zero_crossings, 1.0 / hop_seconds, fps, frame_count), fps, "normalized-zero-crossing")
    sections = _sectionize(audio.duration, beats, energy)
    return AudioAnalysis(
        duration=audio.duration,
        sample_rate=audio.sample_rate,
        bpm=bpm,
        beats=beats,
        sections=sections,
        curves={"energy": energy, "onset": onset_curve, "pitch_proxy": pitch_curve},
    )
