from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile

from .models import ExportRequest, ExportResponse, ProcessResponse
from .pipeline import DATA_DIR, OUTPUTS_DIR, UPLOADS_DIR, export_selected, process_job

router = APIRouter(prefix="/api", tags=["mvp"])


@router.post("/process", response_model=ProcessResponse)
async def process(script_file: UploadFile = File(...), audio_file: UploadFile = File(...)):
    if not script_file.filename.endswith(".txt"):
        raise HTTPException(status_code=400, detail="script_file 必须是 txt")

    if not any(audio_file.filename.lower().endswith(ext) for ext in [".wav", ".mp3"]):
        raise HTTPException(status_code=400, detail="audio_file 必须是 wav/mp3")

    script_path = UPLOADS_DIR / script_file.filename
    audio_path = UPLOADS_DIR / audio_file.filename

    script_path.write_bytes(await script_file.read())
    audio_path.write_bytes(await audio_file.read())

    return process_job(script_path, audio_path)


@router.get("/jobs/{job_id}")
def get_job(job_id: str):
    p = OUTPUTS_DIR / job_id / "process_result.json"
    if not p.exists():
        raise HTTPException(status_code=404, detail="job not found")
    return json.loads(p.read_text(encoding="utf-8"))


@router.post("/export/{job_id}", response_model=ExportResponse)
def export(job_id: str, body: ExportRequest):
    p = OUTPUTS_DIR / job_id / "process_result.json"
    if not p.exists():
        raise HTTPException(status_code=404, detail="job not found")

    selections = {item.sentence_index: item.candidate_id for item in body.selections}
    final_path, timeline_path = export_selected(job_id, selections)

    final_rel = final_path.relative_to(DATA_DIR)
    timeline_rel = timeline_path.relative_to(DATA_DIR)
    return ExportResponse(
        job_id=job_id,
        final_audio_url=f"/files/{final_rel}",
        timeline_url=f"/files/{timeline_rel}",
    )
