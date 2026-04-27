# 口播音频智能择优剪辑工具 MVP

这是一个本地可跑的 MVP：
- **前端**：Next.js（上传文稿和音频、查看每句候选 take、手动选择、导出）
- **后端**：FastAPI（WhisperX 转写、句子对齐、候选打分、FFmpeg/Pydub 裁切拼接）

## 项目结构

```bash
.
├── backend/
│   ├── app/
│   │   ├── api.py
│   │   ├── main.py
│   │   ├── models.py
│   │   ├── pipeline.py
│   │   └── scoring.py
│   ├── requirements.txt
│   └── run.sh
├── frontend/
│   ├── app/
│   │   ├── globals.css
│   │   ├── layout.tsx
│   │   └── page.tsx
│   ├── next.config.js
│   ├── package.json
│   ├── tsconfig.json
│   └── run.sh
└── README.md
```

## 快速启动

### 1) 后端

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
./run.sh
```

默认监听：`http://localhost:8000`

> 若本机暂时没装 WhisperX 大模型，可先用 mock 模式验证全链路：
>
> ```bash
> USE_MOCK_ASR=1 ./run.sh
> ```

### 2) 前端

```bash
cd frontend
npm install
./run.sh
```

默认监听：`http://localhost:3000`

## API 设计（MVP）

### `POST /api/process`
上传文稿和音频，返回按句子的候选 takes 与评分。

- `multipart/form-data`
  - `script_file`: `.txt`
  - `audio_file`: `.wav` / `.mp3`

返回：
- `job_id`
- `sentences[]`
  - `sentence_index`
  - `sentence_text`
  - `candidates[]`
    - `candidate_id`
    - `start`, `end`, `text`
    - `metrics`
    - `score`

### `POST /api/export/{job_id}`
提交每句选择的 candidate，导出最终音频。

请求体：
```json
{
  "selections": [
    {"sentence_index": 0, "candidate_id": "s0_c1"}
  ]
}
```

返回：
- `final_audio_url`
- `timeline_url`

### `GET /api/jobs/{job_id}`
查询任务当前结果。

## 核心逻辑说明

1. **转写**：WhisperX（或 mock）输出带时间戳 segment。
2. **切句**：按中文标点（`。！？；`）切分文稿。
3. **对齐与候选生成**：
   - 以转写 segments 的连续窗口作为候选区间。
   - 用文本相似度 + 时间顺序约束筛出每句 Top-K 候选。
4. **候选评分**：综合以下维度：
   - 文本相似度
   - 废话词惩罚
   - 语速（接近目标语速加分）
   - 停顿惩罚
   - 音量稳定性（短窗 RMS 变异系数）
5. **导出**：按照用户选择的时间片段裁切并拼接，输出：
   - `final.wav`
   - `timeline.json`

## 依赖说明

- 后端要求本机可用 `ffmpeg`（Pydub 依赖）
- WhisperX 模型较大，首次运行会下载

