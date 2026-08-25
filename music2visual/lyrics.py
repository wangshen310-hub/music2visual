"""Lyrics parsing, alignment and subtitle export."""

from __future__ import annotations

import re
from pathlib import Path

from .models import LyricLine, WordCue

_LRC_TAG = re.compile(r"\[(?P<minutes>\d{1,3}):(?P<seconds>\d{2})(?:[.:](?P<fraction>\d{1,3}))?\]")
_WORD = re.compile(r"[A-Za-z0-9_']+|[\u4e00-\u9fff]|[^\s]")


def _timestamp(match: re.Match[str]) -> float:
    fraction = match.group("fraction") or "0"
    milliseconds = int(fraction.ljust(3, "0")[:3])
    return int(match.group("minutes")) * 60 + int(match.group("seconds")) + milliseconds / 1000.0


def _word_cues(text: str, start: float, end: float) -> list[WordCue]:
    tokens = _WORD.findall(text)
    if not tokens:
        return []
    duration = max(0.05, end - start)
    weights = [max(1, len(token)) for token in tokens]
    total = sum(weights)
    cursor = start
    cues: list[WordCue] = []
    for index, (token, weight) in enumerate(zip(tokens, weights)):
        token_duration = duration * weight / total
        token_end = end if index == len(tokens) - 1 else min(end, cursor + token_duration)
        cues.append(WordCue(token, cursor, token_end, 1.0))
        cursor = token_end
    return cues


def parse_lrc(text: str, duration: float | None = None) -> list[LyricLine]:
    """Parse LRC timestamps, including multiple timestamps on one line."""

    timed: list[tuple[float, str]] = []
    offset = 0.0
    for raw_line in text.splitlines():
        offset_match = re.search(r"\[offset\s*:\s*(-?\d+)\]", raw_line, re.I)
        if offset_match:
            offset = int(offset_match.group(1)) / 1000.0
        tags = list(_LRC_TAG.finditer(raw_line))
        if not tags:
            continue
        content = _LRC_TAG.sub("", raw_line).strip()
        for tag in tags:
            timed.append((max(0.0, _timestamp(tag) + offset), content))
    timed.sort(key=lambda item: item[0])
    if not timed:
        return []
    inferred_duration = max(duration or 0.0, timed[-1][0] + 3.0)
    lines: list[LyricLine] = []
    for index, (start, content) in enumerate(timed):
        next_start = timed[index + 1][0] if index + 1 < len(timed) else inferred_duration
        end = max(start + 0.25, min(inferred_duration, next_start - 0.03))
        if duration is not None:
            end = min(duration, end)
        lines.append(LyricLine(content, start, end, _word_cues(content, start, end), 1.0, "lrc"))
    return [line for line in lines if line.start <= (duration if duration is not None else float("inf"))]


def align_plain_lyrics(text: str, duration: float, source: str = "plain") -> list[LyricLine]:
    """Allocate untimed lines across a song using character/word weights.

    This is a transparent fallback. It never pretends to be a forced aligner;
    the UI marks these cues as estimated so a user can correct them.
    """

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        return []
    duration = max(0.25, duration)
    weights = [max(1, len(_WORD.findall(line))) for line in lines]
    total = sum(weights)
    gap = min(0.12, duration / max(100, len(lines) * 20))
    cursor = 0.0
    result: list[LyricLine] = []
    for index, (line, weight) in enumerate(zip(lines, weights)):
        remaining = len(lines) - index
        available = max(0.2, duration - cursor - gap * max(0, remaining - 1))
        line_duration = available * weight / max(1, sum(weights[index:]))
        end = duration if index == len(lines) - 1 else min(duration, cursor + max(0.25, line_duration))
        result.append(LyricLine(line, cursor, end, _word_cues(line, cursor, end), 0.45, source))
        cursor = min(duration, end + gap)
    return result


def parse_lyrics(text: str, duration: float, source: str = "provided") -> list[LyricLine]:
    parsed = parse_lrc(text, duration)
    if parsed:
        return parsed
    return align_plain_lyrics(text, duration, source)


def load_lyrics(path: str | Path, duration: float) -> list[LyricLine]:
    path = Path(path)
    return parse_lyrics(path.read_text(encoding="utf-8"), duration, "file")


def to_srt(lines: list[LyricLine]) -> str:
    def stamp(seconds: float) -> str:
        milliseconds = max(0, int(round(seconds * 1000)))
        hours, remainder = divmod(milliseconds, 3_600_000)
        minutes, remainder = divmod(remainder, 60_000)
        seconds_value, millis = divmod(remainder, 1000)
        return f"{hours:02d}:{minutes:02d}:{seconds_value:02d},{millis:03d}"

    blocks: list[str] = []
    for index, line in enumerate(lines, 1):
        blocks.append(f"{index}\n{stamp(line.start)} --> {stamp(line.end)}\n{line.text}\n")
    return "\n".join(blocks)
