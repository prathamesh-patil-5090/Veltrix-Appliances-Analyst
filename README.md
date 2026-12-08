# Veltrix Appliances Analyst

FastAPI backend + React (Vite) frontend. JWT auth, PostgreSQL, LLM/embeddings hooks.

## Prerequisites

| Tool | Version |
|------|---------|
| **Python** | **3.14.x** |
| **Node.js** | **22 LTS** (or 20.19+ / 24) |
| **PostgreSQL** | Neon cloud URL is fine (or local 16+) |

## Setup (few steps)

### 1. Env file

```powershell
Copy-Item .env.example .env.local
```

Fill in `.env.local`:

```env
DATABASE_URL=postgresql://USER:PASSWORD@HOST/DB?sslmode=require
JWT_SECRET_KEY=any-long-random-string-at-least-32-chars
BOOTSTRAP_ADMIN_EMAIL=admin@example.com
BOOTSTRAP_ADMIN_PASSWORD=changeme123
```

Paste a normal Neon `postgresql://…` URL as-is — the app rewrites it for asyncpg.  
Groq / OpenRouter keys are optional until you use chat/RAG.

### 2. Backend

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
python -m app.seed
fastapi dev app/main.py --host 127.0.0.1 --port 8000
```

- Docs: http://127.0.0.1:8000/docs  
- Health: http://127.0.0.1:8000/health  

### 3. Frontend

```powershell
cd frontend
npm install
npm run dev
```

App: http://127.0.0.1:5173  

## Auth (local)

Log in with `BOOTSTRAP_ADMIN_*`. Registering other users requires that admin.

Useful routes: `/api/v1/auth/login`, `/login/json`, `/refresh`, `/logout`, `/me`

## Tests

```powershell
cd backend
pytest
```
