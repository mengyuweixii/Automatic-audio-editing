from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .api import router
from .pipeline import DATA_DIR

app = FastAPI(title="Audio Take Selector MVP", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
app.mount("/files", StaticFiles(directory=str(DATA_DIR)), name="files")


@app.get("/")
def health():
    return {"ok": True}
