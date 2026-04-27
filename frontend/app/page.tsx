'use client';

import { useMemo, useState } from 'react';

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || 'http://localhost:8000';

type Candidate = {
  candidate_id: string;
  start: number;
  end: number;
  text: string;
  score: number;
  metrics: Record<string, number>;
};

type Sentence = {
  sentence_index: number;
  sentence_text: string;
  candidates: Candidate[];
};

type ProcessResponse = {
  job_id: string;
  audio_file: string;
  sentences: Sentence[];
};

export default function Page() {
  const [scriptFile, setScriptFile] = useState<File | null>(null);
  const [audioFile, setAudioFile] = useState<File | null>(null);
  const [processing, setProcessing] = useState(false);
  const [result, setResult] = useState<ProcessResponse | null>(null);
  const [selected, setSelected] = useState<Record<number, string>>({});
  const [exportInfo, setExportInfo] = useState<{ final_audio_url: string; timeline_url: string } | null>(null);

  const allSelected = useMemo(() => {
    if (!result) return false;
    return result.sentences.every((s) => !!selected[s.sentence_index]);
  }, [result, selected]);

  const onProcess = async () => {
    if (!scriptFile || !audioFile) return;
    setProcessing(true);
    setExportInfo(null);
    const fd = new FormData();
    fd.append('script_file', scriptFile);
    fd.append('audio_file', audioFile);

    const res = await fetch(`${API_BASE}/api/process`, {
      method: 'POST',
      body: fd,
    });

    const data = (await res.json()) as ProcessResponse;
    setResult(data);

    const initSel: Record<number, string> = {};
    data.sentences.forEach((s) => {
      if (s.candidates[0]) initSel[s.sentence_index] = s.candidates[0].candidate_id;
    });
    setSelected(initSel);
    setProcessing(false);
  };

  const onExport = async () => {
    if (!result) return;
    const payload = {
      selections: Object.entries(selected).map(([sentence_index, candidate_id]) => ({
        sentence_index: Number(sentence_index),
        candidate_id,
      })),
    };

    const res = await fetch(`${API_BASE}/api/export/${result.job_id}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });

    const data = await res.json();
    setExportInfo(data);
  };

  return (
    <main>
      <h1>口播音频智能择优剪辑 MVP</h1>
      <div className="card">
        <div className="row">
          <label>文稿 TXT: <input type="file" accept=".txt" onChange={(e) => setScriptFile(e.target.files?.[0] || null)} /></label>
          <label>音频 WAV/MP3: <input type="file" accept=".wav,.mp3,audio/*" onChange={(e) => setAudioFile(e.target.files?.[0] || null)} /></label>
          <button className="primary" onClick={onProcess} disabled={processing || !scriptFile || !audioFile}>
            {processing ? '处理中...' : '上传并分析'}
          </button>
        </div>
      </div>

      {result && (
        <div className="card">
          <h2>候选 take</h2>
          <p className="small">Job ID: {result.job_id}</p>
          {result.sentences.map((s) => (
            <div key={s.sentence_index} className="sentence">
              <h3>#{s.sentence_index}：{s.sentence_text}</h3>
              {s.candidates.map((c) => {
                const isSelected = selected[s.sentence_index] === c.candidate_id;
                const audioSrc = `${API_BASE}/files/${result.audio_file}#t=${c.start},${c.end}`;
                return (
                  <div key={c.candidate_id} className={`candidate ${isSelected ? 'selected' : ''}`}>
                    <div className="row">
                      <strong>{c.candidate_id}</strong>
                      <span>score={c.score}</span>
                      <span>{c.start}s ~ {c.end}s</span>
                      <button onClick={() => setSelected((prev) => ({ ...prev, [s.sentence_index]: c.candidate_id }))}>
                        {isSelected ? '已选择' : '选这个'}
                      </button>
                    </div>
                    <p>{c.text}</p>
                    <audio controls src={audioSrc} />
                    <p className="small">sim={c.metrics.text_similarity} / filler={c.metrics.filler_penalty} / speed={c.metrics.speed_score} / pause={c.metrics.pause_penalty} / vol={c.metrics.volume_stability}</p>
                  </div>
                );
              })}
            </div>
          ))}

          <div style={{ marginTop: 16 }}>
            <button className="primary" disabled={!allSelected} onClick={onExport}>导出 final.wav + timeline.json</button>
          </div>

          {exportInfo && (
            <div className="card" style={{ marginTop: 12 }}>
              <h3>导出完成</h3>
              <p><a href={`${API_BASE}${exportInfo.final_audio_url}`} target="_blank">下载 final.wav</a></p>
              <p><a href={`${API_BASE}${exportInfo.timeline_url}`} target="_blank">下载 timeline.json</a></p>
            </div>
          )}
        </div>
      )}
    </main>
  );
}
