from __future__ import annotations

import re
from difflib import SequenceMatcher

import numpy as np
from pydub import AudioSegment

FILLER_WORDS = ["嗯", "啊", "这个", "那个", "就是", "然后", "呃"]


def normalize_text(text: str) -> str:
    text = text.strip()
    text = re.sub(r"\s+", "", text)
    return text


def text_similarity(a: str, b: str) -> float:
    a_n = normalize_text(a)
    b_n = normalize_text(b)
    if not a_n or not b_n:
        return 0.0
    return SequenceMatcher(None, a_n, b_n).ratio()


def filler_penalty(text: str) -> float:
    if not text:
        return 0.0
    count = sum(text.count(w) for w in FILLER_WORDS)
    return min(1.0, count / 3.0)


def speed_score(text: str, duration_sec: float, target_cps: float = 4.5) -> float:
    if duration_sec <= 0:
        return 0.0
    chars = len(normalize_text(text))
    cps = chars / duration_sec if duration_sec > 0 else 0.0
    delta = abs(cps - target_cps)
    return max(0.0, 1.0 - (delta / target_cps))


def pause_penalty(text: str, duration_sec: float, target_cps: float = 4.5) -> float:
    chars = len(normalize_text(text))
    expected = chars / target_cps if target_cps > 0 else duration_sec
    if duration_sec <= 0:
        return 1.0
    extra = max(0.0, duration_sec - expected)
    return min(1.0, extra / max(duration_sec, 1e-6))


def volume_stability_score(audio: AudioSegment, start_sec: float, end_sec: float) -> float:
    clip = audio[int(start_sec * 1000) : int(end_sec * 1000)]
    if len(clip) < 200:
        return 0.3
    window = 100
    rms_vals = []
    for i in range(0, len(clip), window):
        chunk = clip[i : i + window]
        rms_vals.append(max(chunk.rms, 1))
    arr = np.array(rms_vals, dtype=np.float32)
    cv = float(arr.std() / max(arr.mean(), 1e-6))
    return float(max(0.0, min(1.0, 1.0 - cv)))


def aggregate_score(
    sim: float,
    filler: float,
    speed: float,
    pause: float,
    volume: float,
) -> float:
    score = (
        0.45 * sim
        + 0.2 * speed
        + 0.2 * volume
        - 0.1 * filler
        - 0.05 * pause
    )
    return float(max(0.0, min(1.0, score)))
