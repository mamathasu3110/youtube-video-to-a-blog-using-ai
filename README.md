# YouTube → Blog (AI Agent Pipeline)

Full-stack app that converts YouTube videos into complete blog posts using a multi-agent pipeline with an **LLM-agnostic** provider layer.

## Stack

| Layer | Tech |
|-------|------|
| Backend | FastAPI, SQLite, youtube-transcript-api |
| Frontend | React + Vite + TypeScript |
| LLM | Configurable: **ollama**, **openai**, **anthropic**, **gemini**, **groq**, **together** |

## Generated artifacts

- **Title** — SEO-friendly headline  
- **Transcript** — Full caption text from YouTube  
- **Description** — Meta description + intro blurb  
- **Content** — Blog body (section-by-section, not raw transcript)  
- **Conclusion** — Closing summary  
- **Markdown** — Full export with YAML frontmatter  

## Prerequisites

1. **Python 3.11+**
2. **Node.js 18+**
3. An LLM provider configured in `backend/.env` (see below)
4. YouTube videos with **captions enabled** (auto or manual)

### LLM provider (`LLM_PROVIDER`)

Set in `backend/.env` — only the active provider's API key is required:

| `LLM_PROVIDER` | Required env vars |
|----------------|-------------------|
| `ollama` (default) | `OLLAMA_BASE_URL`, `OLLAMA_MODEL_FAST`, `OLLAMA_MODEL_WRITE` |
| `openai` | `OPENAI_API_KEY`, `OPENAI_MODEL_FAST`, `OPENAI_MODEL_WRITE` |
| `anthropic` | `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL_*` |
| `gemini` | `GEMINI_API_KEY`, `GEMINI_MODEL_*` |
| `groq` | `GROQ_API_KEY`, `GROQ_MODEL_*` |
| `together` | `TOGETHER_API_KEY`, `TOGETHER_MODEL_*` |

Example — OpenAI:

```env
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...
OPENAI_MODEL_FAST=gpt-4o-mini
OPENAI_MODEL_WRITE=gpt-4o
```

Example — Ollama (local):

```env
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://10.100.20.76:11434
OLLAMA_MODEL_FAST=qwen2.5:7b
OLLAMA_MODEL_WRITE=llama3.1:8b
```

## Quick start

### Backend

```powershell
cd d:\mamatha\agentic-ai\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

API docs: http://127.0.0.1:8000/docs

### Frontend

```powershell
cd d:\mamatha\agentic-ai\frontend
npm install
npm run dev
```

UI: http://localhost:5173

## API

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/health` | Health + Ollama URL |
| POST | `/api/jobs` | `{ "youtube_url": "..." }` |
| GET | `/api/jobs` | List jobs |
| GET | `/api/jobs/{id}` | Job detail + artifacts |
| DELETE | `/api/jobs/{id}` | Delete job |

## Pipeline flow

```
URL → video_id → oEmbed title → YouTube captions
  → OutlineAgent → TitleAgent + DescriptionAgent (parallel with Writer)
  → EditorAgent → ConclusionAgent → Markdown
```

## Troubleshooting

| Issue | Fix |
|-------|-----|
| `WinError 10013` on port 8000 | Port already in use. Stop the other server: `netstat -ano \| findstr :8000` then `Stop-Process -Id <PID> -Force`, or use `--port 8001` and update `frontend/vite.config.ts` proxy target |
| Cannot connect to Ollama | Check `OLLAMA_BASE_URL`, firewall, `ollama serve` |
| No captions | Pick a video with subtitles enabled |
| Empty/slow output | Use a smaller/faster model or shorter video |
| Model not found | `ollama pull <model>` and update `.env` |

## Future enhancements

- yt-dlp + faster-whisper when captions are missing  
- LangGraph orchestration + retries  
- WordPress / Ghost publish  
- Multi-language generation  
