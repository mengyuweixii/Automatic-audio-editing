from __future__ import annotations

import json
import os
import re
import uuid
from pathlib import Path

from pydub import AudioSegment

from .models import ASRSegment, Candidate, CandidateMetrics, ProcessResponse, SentenceCandidates
from .scoring import (
    aggregate_score,
    filler_penalty,
    pause_penalty,
    speed_score,
    text_similarity,
    volume_stability_score,
)

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
UPLOADS_DIR = DATA_DIR / "uploads"
OUTPUTS_DIR = DATA_DIR / "outputs"

UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)


def split_sentences_zh(text: str) -> list[str]:
    chunks = re.split(r"(?<=[。！？；])", text)
    return [c.strip() for c in chunks if c.strip()]


def transcribe_with_whisperx(audio_path: Path) -> list[ASRSegment]:
    if os.getenv("USE_MOCK_ASR", "0") == "1":
        return [
            ASRSegment(start=0.2, end=2.5, text="大家好今天我们来讲第一部分"),
            ASRSegment(start=2.6, end=5.0, text="这个内容主要是一个MVP演示"),
            ASRSegment(start=5.3, end=8.4, text="然后我们看看最后的导出效果"),
        ]

    try:
        import whisperx
    except Exception as exc:
        raise RuntimeError(
            "WhisperX 不可用。请先安装依赖，或设置 USE_MOCK_ASR=1 进行本地联调。"
        ) from exc

    model = whisperx.load_model("small", device="cpu", compute_type="int8")
    result = model.transcribe(str(audio_path), language="zh")

    aligned = []
    for seg in result.get("segments", []):
        aligned.append(
            ASRSegment(
                start=float(seg["start"]),
                end=float(seg["end"]),
                text=str(seg["text"]).strip(),
            )
        )
    return aligned


def build_candidates(
    sentence: str,
    sentence_idx: int,
    asr_segments: list[ASRSegment],
    audio: AudioSegment,
    topk: int = 3,
) -> list[Candidate]:
    cands: list[Candidate] = []

    for i in range(len(asr_segments)):
        merged_text = ""
        start = asr_segments[i].start
        end = asr_segments[i].end
        for j in range(i, min(i + 4, len(asr_segments))):
            merged_text += asr_segments[j].text
            end = asr_segments[j].end
            dur = max(0.01, end - start)
            sim = text_similarity(sentence, merged_text)
            filler = filler_penalty(merged_text)
            spd = speed_score(merged_text, dur)
            pause = pause_penalty(merged_text, dur)
            vol = volume_stability_score(audio, start, end)
            score = aggregate_score(sim, filler, spd, pause, vol)
            cid = f"s{sentence_idx}_c{i}_{j}"

            cands.append(
                Candidate(
                    candidate_id=cid,
                    start=round(start, 3),
                    end=round(end, 3),
                    text=merged_text,
                    score=round(score, 4),
                    metrics=CandidateMetrics(
                        text_similarity=round(sim, 4),
                        filler_penalty=round(filler, 4),
                        speed_score=round(spd, 4),
                        pause_penalty=round(pause, 4),
                        volume_stability=round(vol, 4),
                    ),
                )
            )

    cands.sort(key=lambda x: x.score, reverse=True)
    return cands[:topk]


def process_job(script_path: Path, audio_path: Path) -> ProcessResponse:
    job_id = uuid.uuid4().hex[:12]
    script_text = script_path.read_text(encoding="utf-8")
    sentences = split_sentences_zh(script_text)
    asr_segments = transcribe_with_whisperx(audio_path)
    audio = AudioSegment.from_file(audio_path)

    result_items: list[SentenceCandidates] = []
    for idx, sent in enumerate(sentences):
        cands = build_candidates(sent, idx, asr_segments, audio)
        result_items.append(
            SentenceCandidates(
                sentence_index=idx,
                sentence_text=sent,
                candidates=cands,
            )
        )

    result = ProcessResponse(
        job_id=job_id,
        audio_file=str(audio_path.relative_to(DATA_DIR)),
        sentences=result_items,
    )

    job_dir = OUTPUTS_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    (job_dir / "process_result.json").write_text(
        json.dumps(result.model_dump(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return result


def export_selected(job_id: str, selections: dict[int, str]) -> tuple[Path, Path]:
    job_dir = OUTPUTS_DIR / job_id
    payload = json.loads((job_dir / "process_result.json").read_text(encoding="utf-8"))
    audio_rel = payload["audio_file"]
    audio_path = DATA_DIR / audio_rel
    source = AudioSegment.from_file(audio_path)

    sentence_map = {s["sentence_index"]: s for s in payload["sentences"]}
    timeline = []
    final_audio = AudioSegment.silent(duration=0)

    for idx in sorted(selections.keys()):
        chosen_id = selections[idx]
        sentence_obj = sentence_map[idx]
        cand = next(c for c in sentence_obj["candidates"] if c["candidate_id"] == chosen_id)
        start_ms = int(cand["start"] * 1000)
        end_ms = int(cand["end"] * 1000)
        clip = source[start_ms:end_ms]
        out_start = len(final_audio) / 1000
        final_audio += clip
        out_end = len(final_audio) / 1000
        timeline.append(
            {
                "sentence_index": idx,
                "sentence_text": sentence_obj["sentence_text"],
                "candidate_id": chosen_id,
                "source_start": cand["start"],
                "source_end": cand["end"],
                "final_start": round(out_start, 3),
                "final_end": round(out_end, 3),
            }
        )

    final_path = job_dir / "final.wav"
    timeline_path = job_dir / "timeline.json"
    final_audio.export(final_path, format="wav")
    timeline_path.write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")
    return final_path, timeline_path
