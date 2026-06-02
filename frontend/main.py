"""
Long Content Bot — FastAPI backend
SSE streaming endpoint using asyncio.Queue fan-out architecture.
"""

import asyncio
import json
import re
import uuid
from pathlib import Path

from docx import Document as _Docx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, FileResponse

from pydantic import BaseModel

from models.schemas import ChatRequest, ChatSession, MessageRole
from streaming.fan_out import FanOut
from crew.document_crew import DocumentCrew
from docx_builder.builder import docx_consumer, build_docx

app = FastAPI(title="Long Content Bot API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory session store (swap for Redis in production)
sessions: dict[str, ChatSession] = {}
OUTPUT_DIR = Path("outputs")
OUTPUT_DIR.mkdir(exist_ok=True)


# ── endpoints ─────────────────────────────────────────────────────────────

@app.get("/api/health")
async def health():
    return {"status": "ok", "sessions": len(sessions)}


@app.post("/api/chat")
async def chat(request: ChatRequest):
    """
    Accepts a user message and returns an SSE stream.

    Event types emitted:
      session        — {session_id}
      agent_status   — {agent, message}
      context_ready  — {intent, topic, tone, target_pages}
      outline        — {sections: [str]}
      section_start  — {title, index, total}
      token          — {content}
      section_end    — {index}
      complete       — {download_url, message}
      error          — {message}
      done           — stream finished
    """
    session_id = request.session_id or str(uuid.uuid4())
    if session_id not in sessions:
        sessions[session_id] = ChatSession(session_id=session_id)
    session = sessions[session_id]

    fan_out = FanOut()
    output_path = OUTPUT_DIR / f"{session_id}.docx"
    crew = DocumentCrew(session, OUTPUT_DIR)

    # Launch pipeline + docx builder in parallel (asyncio.gather fan-out)
    async def run_parallel():
        await asyncio.gather(
            crew.run(request.prompt, fan_out, output_path),
            docx_consumer(fan_out.docx_queue, output_path),
        )

    asyncio.create_task(run_parallel())

    async def event_stream():
        # First event carries the session id
        yield f"data: {json.dumps({'type': 'session', 'session_id': session_id})}\n\n"

        idle_total = 0
        max_idle = 1200  # 20 minutes — covers editor+formatter on slow local LLMs

        while True:
            try:
                raw = await asyncio.wait_for(fan_out.sse_queue.get(), timeout=30.0)
                idle_total = 0
            except asyncio.TimeoutError:
                idle_total += 30
                if idle_total >= max_idle:
                    yield f"data: {json.dumps({'type': 'error', 'message': 'Generation timed out'})}\n\n"
                    break
                # SSE comment keeps the HTTP connection alive without triggering client events
                yield ": ping\n\n"
                continue

            if raw is None:  # Sentinel
                yield f"data: {json.dumps({'type': 'done'})}\n\n"
                break
            yield f"data: {raw}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "Access-Control-Allow-Origin": "http://localhost:3000",
        },
    )


@app.get("/api/download/{session_id}")
async def download(session_id: str):
    """Download the generated .docx file for a session."""
    docx_path = OUTPUT_DIR / f"{session_id}.docx"
    if not docx_path.exists():
        raise HTTPException(status_code=404, detail="Document not found. Generate a document first.")
    filename = "document.docx"
    try:
        raw_title = _Docx(str(docx_path)).core_properties.title or ""
        safe = re.sub(r'[\\/:*?"<>|,]', ' ', raw_title)
        safe = re.sub(r'\s+', '_', safe).strip('_')
        safe = '_'.join(w[0].upper() + w[1:] if w else w for w in safe.split('_'))
        if safe:
            filename = f"{safe}.docx"
    except Exception:
        pass
    return FileResponse(
        path=docx_path,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=filename,
    )


class BuildPartialRequest(BaseModel):
    content: str = ""


@app.post("/api/build-partial/{session_id}")
async def build_partial(session_id: str, body: BuildPartialRequest):
    """Immediately build a DOCX from whatever content has streamed so far."""
    if not body.content.strip():
        return {"status": "skip"}
    output_path = OUTPUT_DIR / f"{session_id}.docx"
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, build_docx, body.content, output_path)
    return {"status": "ok"}


@app.delete("/api/session/{session_id}")
async def clear_session(session_id: str):
    """Clear a session and its associated document."""
    sessions.pop(session_id, None)
    docx_path = OUTPUT_DIR / f"{session_id}.docx"
    if docx_path.exists():
        docx_path.unlink()
    return {"status": "cleared"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
