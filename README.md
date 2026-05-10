# AI-Powered Virtual Assistant

A medium–high scope internship-style project: a **FastAPI** backend with **hybrid NLP** (intent detection and slot filling for reminders and calendar), **SQLite** persistence, **conversation history**, **learned preferences** injected into optional **LLM** calls, and a **React + Vite** web UI.

## Features

- **Natural language chat** for reminders, calendar events, agenda, preferences, and help.
- **REST API** for reminders, events, chat, and preferences (suitable for a mobile or voice client later).
- **Personalization**: user statements like “Remember that I prefer …” are stored and appended to the system prompt when an LLM is configured.
- **Optional LLM**: set `LLM_API_KEY` for open-ended questions via any OpenAI-compatible API.

## Quick start

Open a terminal in the **project root** (the folder that contains `backend` and `frontend`). On your machine that may be e.g. `D:\Downloads\INTERNSHIP\AI Virtual Assistant`.

### Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Ensure you are in **`…\AI Virtual Assistant\backend`**, not a mistyped path like `AI \backend`.

Open `http://127.0.0.1:8000/docs` for interactive API docs.

#### If `pip install` was interrupted

Run `pip install -r requirements.txt` again and let it finish before starting uvicorn.

#### If uvicorn fails with `WinError 10013` on port 8000

Windows often reserves or blocks **8000** (Hyper-V, excluded port ranges, or another app). Start the API on another port, for example **8001**:

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
```

Then point the frontend dev proxy at the same port. In `frontend`, copy `.env.example` to `.env.development` and set `VITE_API_URL=http://127.0.0.1:8001`, or create `.env.development` with that one line. Restart `npm run dev` after changing it.

To see whether a port is in use: `netstat -ano | findstr :8000`

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. The dev server proxies `/api` to the backend (default **http://127.0.0.1:8000**; override with `VITE_API_URL` in `frontend/.env.development` — see `.env.example`).

## Project layout

- `backend/app` — FastAPI app, SQLAlchemy models, NLP intent service, assistant orchestration, LLM client.
- `frontend/src` — React UI: chat, reminders, calendar, memory (preferences).

## Environment

See `backend/.env.example`. Without an API key, structured commands still work; general chat returns guidance to configure an LLM.
