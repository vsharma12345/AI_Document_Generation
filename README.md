# Long Content Bot

A chat-first AI document generator (40+ pages) built with FastAPI + CrewAI + Next.js.
Streams tokens live using SSE and an `asyncio.Queue` fan-out architecture.

---

## Architecture

```
User Prompt
    │
    ▼
┌──────────────────────────────────────────────────┐
│  FastAPI  POST /api/chat                         │
│                                                  │
│  asyncio.gather(                                 │
│    DocumentCrew.run()  ←─ SSE fan-out ─→  DocxConsumer │
│  )                                               │
└──────────────────────────────────────────────────┘
         │
         ▼ Sequential CrewAI Pipeline
    ContextAgent  →  ResearchAgent  →  WriterAgent (streaming)
         →  EditorAgent  →  FormatterAgent
         (or RefinementAgent for follow-ups)
```

### Fan-out Queue

```
                     ┌──────────────┐
LLM stream tokens ──▶│   FanOut     │──▶ sse_queue  ──▶ Browser (SSE)
                     │ (broadcast)  │
                     └──────────────┘──▶ docx_queue ──▶ python-docx builder
```

Both consumers run **in parallel** via `asyncio.gather()`.

---

## Quick Start

### Prerequisites

| Tool | Version |
|------|---------|
| Python | 3.10+ |
| Node.js | 18+ |
| Local LLM server | vLLM / compatible at `192.168.8.243:8011` |

### 1 — Start the Backend

```bash
# Windows
double-click start_backend.bat

# Or manually:
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Linux/Mac
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Backend runs at **http://localhost:8000**

### 2 — Start the Frontend

```bash
# Windows
double-click start_frontend.bat

# Or manually:
cd frontend
npm install
npm run dev
```

Frontend runs at **http://localhost:3000**

### 3 — Open the App

Navigate to **http://localhost:3000** in your browser.

---

## Environment Variables

Edit `backend/.env`:

```env
DS_LLM_PROVIDER=local
DS_LOCAL_LLM_HOST=192.168.8.243:8011
DS_LOCAL_LLM_MODEL=Qwen/Qwen2.5-3B-Instruct-AWQ
```

The LLM server must expose an **OpenAI-compatible `/v1` API** (vLLM, LM Studio, Ollama with OpenAI mode, etc.).

---

## Agent Pipeline

| Agent | Role | Streaming |
|-------|------|-----------|
| **ContextAgent** | Detects intent (new doc vs. refinement), extracts topic/tone | No |
| **ResearchAgent** | Generates detailed section outline with subtopics | No |
| **WriterAgent** | Writes each section via streaming LLM calls | **Yes** |
| **EditorAgent** | Improves flow, clarity, and tone consistency | No |
| **FormatterAgent** | Adds TOC, executive summary, callout blocks | No |
| **RefinementAgent** | On follow-up: identifies and re-streams affected sections | **Yes** |

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/chat` | Send prompt; returns SSE stream |
| `GET` | `/api/download/{session_id}` | Download generated `.docx` |
| `DELETE` | `/api/session/{session_id}` | Clear session + file |
| `GET` | `/api/health` | Health check |

### SSE Event Types (from `/api/chat`)

```json
{ "type": "session",       "session_id": "..." }
{ "type": "agent_status",  "agent": "WriterAgent", "message": "Writing..." }
{ "type": "outline",       "sections": ["Introduction", "..."] }
{ "type": "section_start", "title": "Introduction", "index": 0, "total": 12 }
{ "type": "token",         "content": "some streamed text" }
{ "type": "section_end",   "index": 0 }
{ "type": "complete",      "download_url": "/api/download/abc123" }
{ "type": "error",         "message": "..." }
{ "type": "done" }
```

---

## Project Structure

```
Long_Content_Bot/
├── backend/
│   ├── main.py                 # FastAPI app + SSE endpoint
│   ├── .env                    # LLM credentials
│   ├── requirements.txt
│   ├── agents/
│   │   ├── context_agent.py    # CrewAI: intent detection
│   │   ├── research_agent.py   # CrewAI: outline creation
│   │   ├── writer_agent.py     # AsyncOpenAI: streaming writer
│   │   ├── editor_agent.py     # CrewAI: editing
│   │   ├── formatter_agent.py  # CrewAI: formatting + TOC
│   │   └── refinement_agent.py # AsyncOpenAI: section refinement
│   ├── crew/
│   │   └── document_crew.py    # Pipeline orchestrator
│   ├── streaming/
│   │   └── fan_out.py          # asyncio.Queue fan-out (broadcast)
│   ├── docx_builder/
│   │   └── builder.py          # python-docx consumer
│   ├── utils/
│   │   ├── llm_config.py       # LLM client factory
│   │   └── markdown_parser.py  # mistune AST → python-docx
│   └── outputs/                # Generated .docx files
└── frontend/
    ├── app/                    # Next.js 14 App Router
    ├── components/
    │   ├── ChatInterface.tsx   # Main chat UI (Claude.ai-style)
    │   ├── MessageBubble.tsx   # User/assistant message rendering
    │   ├── AgentProgress.tsx   # Live agent status + outline tracker
    │   └── DownloadButton.tsx  # Docx download button
    └── lib/
        ├── useChat.ts          # SSE consumer + state management hook
        └── types.ts            # TypeScript type definitions
```

---

## Troubleshooting

**`Connection refused` on LLM calls**
- Verify the LLM server is running at `192.168.8.243:8011`
- Test with: `curl http://192.168.8.243:8011/v1/models`

**`ModuleNotFoundError`**
- Make sure the virtual environment is activated before running uvicorn
- Re-run `pip install -r requirements.txt`

**Streaming stops mid-document**
- Increase uvicorn timeout: `uvicorn main:app --timeout-keep-alive 300`
- The 3B model may truncate output — consider increasing `max_tokens` in `writer_agent.py`

**Frontend shows nothing**
- Confirm backend is running on port 8000
- Check browser console for CORS errors (should be proxied via Next.js rewrites)
