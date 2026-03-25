"""
Talend Copilot AI — main.py v3.0
Changes:
  - /analyze now accepts `mode` param (fast / smart / pro)
  - Rule hints return structured dicts (not plain strings)
  - Version bump and clean startup
"""
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Literal

from app.ai import analyze_log
from app.database import init_db, save_analysis, get_history
from app.rules import get_rule_suggestions

app = FastAPI(title="Talend Copilot AI", version="3.0.0")


@app.on_event("startup")
def startup():
    init_db()


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── Request models ────────────────────────────────────

class LogRequest(BaseModel):
    log: str
    mode: Literal["fast", "smart", "pro"] = "pro"   # default: cloud model
    job_name: str | None = None
    job_id: str | None = None
    execution_id: str | None = None


# ─── Routes ───────────────────────────────────────────

@app.post("/analyze")
def analyze(request: LogRequest):
    log_text = request.log.strip()
    if not log_text:
        raise HTTPException(status_code=400, detail="Log text is empty")

    # Layer 1 — rule engine (always runs, <1 ms)
    rule_hints = get_rule_suggestions(log_text)

    # Layer 2 — AI (skipped in fast mode, run in smart/pro)
    ai_result = analyze_log(log_text, mode=request.mode)

    # Merge
    ai_result["rule_hints"] = rule_hints
    ai_result["mode"] = request.mode

    # Persist
    save_analysis(log_text, ai_result, request.job_name, request.job_id, request.execution_id)

    return {"result": ai_result}


@app.post("/upload-log")
async def upload_log(file: UploadFile = File(...)):
    """Accept .log/.txt upload; return text (up to 10k chars)."""
    if not (file.filename or "").endswith((".log", ".txt")):
        raise HTTPException(status_code=400, detail="Only .log and .txt files are accepted")

    content = await file.read()
    text = content.decode("utf-8", errors="replace")
    return {"content": text[:10_000]}


@app.get("/history")
def history(q: str = None):
    return {"history": get_history(limit=100, search_query=q)}


@app.get("/health")
def health():
    return {"status": "ok", "version": "3.0.0"}