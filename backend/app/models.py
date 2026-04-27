from __future__ import annotations

from pydantic import BaseModel, Field


class CandidateMetrics(BaseModel):
    text_similarity: float
    filler_penalty: float
    speed_score: float
    pause_penalty: float
    volume_stability: float


class Candidate(BaseModel):
    candidate_id: str
    start: float
    end: float
    text: str
    score: float
    metrics: CandidateMetrics


class SentenceCandidates(BaseModel):
    sentence_index: int
    sentence_text: str
    candidates: list[Candidate] = Field(default_factory=list)


class ProcessResponse(BaseModel):
    job_id: str
    audio_file: str
    sentences: list[SentenceCandidates]


class SelectionItem(BaseModel):
    sentence_index: int
    candidate_id: str


class ExportRequest(BaseModel):
    selections: list[SelectionItem]


class ExportResponse(BaseModel):
    job_id: str
    final_audio_url: str
    timeline_url: str


class ASRSegment(BaseModel):
    start: float
    end: float
    text: str
