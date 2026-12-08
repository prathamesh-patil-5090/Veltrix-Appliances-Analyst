# Veltrix Appliances Analyst

Full-stack app: FastAPI backend + React (Vite) frontend, with PostgreSQL, JWT auth (short-lived access tokens + HttpOnly refresh cookies), and LLM/embeddings integrations.

## Prerequisites

| Tool | Recommended | Notes |
|------|-------------|--------|
| **Python** | **3.14.x** | Required by `backend/pyproject.toml` (`requires-python = ">=3.14"`). |
| **Node.js** | **22 LTS** (or **24**) | Vite 8 needs `^20.19.0` or `>=22.12.0`. Prefer **22 LTS** for stability; **20.19+** also works. |
| **npm** | 10+ (ships with Node) | Used for the frontend. |
| **PostgreSQL** | 16+ | Async SQLAlchemy via `asyncpg`. |
| **Git** | Any recent | Optional but useful. |

Also useful:

- API keys for **Groq** (LLM) and **OpenRouter** (embeddings) when you use chat/RAG features
- A password manager / strong random string for `JWT_SECRET_KEY`

### Check versions

```bash
python --version   # expect 3.14.x
node --version     # expect v22.x or v24.x (or v20.19+)
npm --version
psql --version     # if PostgreSQL client tools are installed
```

## Project layout

```
Veltrix-Appliances-Analyst/
├── .env.example          # copy → .env.local
├── backend/              # FastAPI + SQLAlchemy + Alembic
└── frontend/             # React + TypeScript + Vite
```

Backend and frontend both read the **repo-root** `.env.local`.

## 1. Environment file

From the repo root:

```bash
cp .env.example .env.local
```

On Windows (PowerShell):

```powershell
Copy-Item .env.example .env.local
```

Edit `.env.local` and set at least:

```env
DATABASE_URL=postgresql+asyncpg://USER:PASSWORD@127.0.0.1:5432/veltrix
JWT_SECRET_KEY=replace-with-a-long-random-secret-at-least-32-chars
BOOTSTRAP_ADMIN_EMAIL=admin@example.com
BOOTSTRAP_ADMIN_PASSWORD=choose-a-strong-password
GROQ_API_KEY=           # optional until you use the LLM
OPENROUTER_API_KEY=     # optional until you use embeddings
```

Create the Postgres database if needed:

```sql
CREATE DATABASE veltrix;
```

## 2. Backend setup

```bash
cd backend
python -m venv venv
```

Activate the venv:

```bash
# macOS / Linux
source venv/bin/activate

# Windows PowerShell
.\venv\Scripts\Activate.ps1
```

Install dependencies and migrate:

```bash
pip install -r requirements.txt
alembic upgrade head
python -m app.seed
```

Run the API (from `backend/` with the venv active):

```bash
fastapi dev app/main.py --host 127.0.0.1 --port 8000
```

- API: http://127.0.0.1:8000  
- Health: http://127.0.0.1:8000/health  
- Docs (local): http://127.0.0.1:8000/docs  

### Backend tests

```bash
cd backend
pytest
```

## 3. Frontend setup

In a **second** terminal:

```bash
cd frontend
npm install
npm run dev
```

App: http://127.0.0.1:5173 (or the URL Vite prints).

`VITE_API_BASE_URL` in `.env.local` should point at the backend (`http://127.0.0.1:8000`).

## Quick start checklist

1. Install **Python 3.14**, **Node 22+**, **PostgreSQL**
2. Copy `.env.example` → `.env.local` and fill secrets / DB URL / bootstrap admin
3. Create DB `veltrix`
4. Backend: `venv` → `pip install -r requirements.txt` → `alembic upgrade head` → `python -m app.seed` → `fastapi dev app/main.py ...`
5. Frontend: `npm install` → `npm run dev`
6. Log in with the bootstrap admin email/password (register of other users is admin-only)

## Auth notes (local)

- Access token: short-lived JWT (~15 minutes), sent as `Authorization: Bearer …`
- Refresh token: HttpOnly cookie under `/api/v1/auth`
- First admin: `python -m app.seed` using `BOOTSTRAP_ADMIN_*`
- Useful routes: `/api/v1/auth/login`, `/login/json`, `/refresh`, `/logout`, `/logout-all`, `/change-password`, `/me`

## Troubleshooting

| Issue | Fix |
|-------|-----|
| `uvloop does not support Windows` | Already gated in `requirements.txt`; reinstall deps if you still hit it. |
| `Invalid host header` | Ensure `TRUSTED_HOSTS` includes `localhost` and `127.0.0.1`. |
| Alembic / DB errors | Confirm Postgres is running and `DATABASE_URL` uses the `postgresql+asyncpg://` scheme. |
| Frontend cannot call API | Check CORS origins and `VITE_API_BASE_URL`; use credentialed requests if using refresh cookies. |
| Wrong Python | Recreate the venv with `python3.14 -m venv venv` (or your 3.14 binary). |
