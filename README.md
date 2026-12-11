# Veltrix Appliances Analyst

Grounded business-document analyst built with **FastAPI** + **React (Vite)** + **PostgreSQL (`pgvector`)**.

- **Grounded Q&A with citations:** Hybrid retrieval (BM25 + dense cosine similarity via RRF), deterministic table grounding for key financial/operational checks, and verified chunk citations.
- **Role-based access control:** `staff` and `leadership` roles enforced pre-retrieval (`leadership_memo_east.docx` is invisible to Staff).
- **Zero-code document updates:** Uploading a new/updated `.pdf`, `.docx`, `.txt`, or `.md` stores it in S3-compatible object storage, checks SHA-256, re-indexes chunks/embeddings, and rebuilds the dashboard KPIs automatically.
- **Export & audit:** Download any chat session as a 3-sheet `.xlsx` report (`Chat`, `Executive Brief`, `Citations Audit`), and review Q&A history in the Leadership Activity view.

---

## Prerequisites

| Tool | Version |
| --- | --- |
| **Python** | **3.14.x** |
| **Node.js** | **22 LTS** (or 20.19+ / 24) |
| **PostgreSQL** | Neon cloud URL (with `pgvector`) or local PostgreSQL 16+ |

---

## Setup

### 1. Create `.env.local`

```powershell
Copy-Item .env.example .env.local
```

### 2. Where to get each environment variable (`.env.example`)

| Variable(s) | Required? | Where to get it |
| --- | --- | --- |
| `DATABASE_URL` | Yes | Create a free Postgres database on [Neon](https://console.neon.tech/) (or run local Postgres 16+ with `pgvector`). Copy the `postgresql://user:pass@host/db?sslmode=require` connection string as-is — the app automatically converts it for `asyncpg`. |
| `JWT_SECRET_KEY` | Yes | Generate any random 32+ character string locally, e.g. `python -c "import secrets; print(secrets.token_urlsafe(48))"`. |
| `BOOTSTRAP_ADMIN_EMAIL`, `BOOTSTRAP_ADMIN_PASSWORD`, `BOOTSTRAP_ADMIN_FULL_NAME` | Yes | Choose any email/password you want for the initial leadership/admin account created by `python -m app.seed`. |
| `GROQ_API_KEY`, `GROQ_MODEL` | For live LLM chat | Sign up at [Groq Console](https://console.groq.com/keys) and create an API key. Default model is `openai/gpt-oss-20b` (or `openai/gpt-oss-120b`). |
| `OPENROUTER_API_KEY`, `EMBEDDING_MODEL` | For embeddings & fallback LLM | Sign up at [OpenRouter](https://openrouter.ai/keys) and create an API key. Used for `nvidia/nemotron-3.5-embed-1b:free` embeddings and `nvidia/nemotron-3.5-super-vl:free` fallback chat if Groq fails. |
| `AWS_ENDPOINT_URL_S3`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION`, `S3_BUCKET_NAME` | For document uploads | Create a bucket (default `veltrix-dev`) in [Cloudflare R2](https://dash.cloudflare.com/) (R2 → Manage R2 API Tokens → Object Read & Write; endpoint is `https://<ACCOUNT_ID>.r2.cloudflarestorage.com`, region `auto`), [Neon](https://console.neon.tech/) (S3-compatible storage integration), AWS S3, or local MinIO. |
| `VITE_API_BASE_URL` | Leave empty locally | Vite proxies `/api` to `127.0.0.1:8000` same-origin so the `HttpOnly` refresh cookie works. Set a full URL only if deploying the SPA without that proxy. |

### 3. Run the Backend

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
python -m app.seed
fastapi dev app/main.py --host 127.0.0.1 --port 8000
```

- API docs: http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/health

### 4. Run the Frontend

```powershell
cd frontend
npm install
npm run dev
```

- App: http://127.0.0.1:5173

---

## Model Choices

- **Primary LLM — `openai/gpt-oss-20b` (Groq):** Chosen for low latency on Groq's free tier so direct questions finish well under the 10-second target (1.1s–3.4s across the 10-question suite), while still supporting structured tool calling (`search_company_docs`, `calculate`, `submit_answer`) and staying within free-tier TPM limits.
- **Fallback LLM — `nvidia/nemotron-3.5-super-vl:free` (OpenRouter):** Chosen as a zero-cost, OpenAI-compatible fallback when Groq hits `429` rate limits or returns an unparsable tool call. It is slower (~5–8s in testing) and less consistent on multi-step tool calls than Groq, so it is only invoked on Groq failure—preventing hard `500` errors without sacrificing normal-path speed.

## Rate Limiting (Free Models & API)

### Groq Free Tier (`GROQ_MODEL`)

Groq enforces per-model **RPM** (requests/minute), **TPM** (tokens/minute), and **RPD/TPD** (daily) limits on free keys (see [Groq Rate Limits](https://console.groq.com/docs/rate-limits)):

- Typically **~30 RPM** and **~6K–8K TPM** on free-tier models such as `openai/gpt-oss-20b` and `openai/gpt-oss-120b` (limits vary by model and can change).
- **How this app stays within budget:** Retrieval is capped at `TOP_K = 5` chunks, prompt excerpts are truncated to 800 chars, and the tool loop is capped at `MAX_TOOL_ITERATIONS = 3`.
- **On `429` or provider error:** `run_analyst()` automatically falls back to OpenRouter (`nvidia/nemotron-3.5-super-vl:free`), and if both providers fail, degrades to an extractive citation fallback (`_extractive()`) instead of returning a `500`.

### OpenRouter Free Tier (`:free` models)

OpenRouter applies shared free-tier rate limits to `:free` endpoints (`nvidia/nemotron-3.5-embed-1b:free` for embeddings and `nvidia/nemotron-3.5-super-vl:free` for fallback chat; see [OpenRouter Limits](https://openrouter.ai/docs/api-reference/limits)):

- Typically **~20 RPM** and **50 requests/day** on accounts without purchased credits (higher daily cap with ≥ $10 account credit).
- **How this app handles `429` / `5xx`:**
  - Embeddings batch up to 32 chunks per request, retry `429` and transient `5xx` with exponential backoff, and fall back to a deterministic 2048-dim feature-hash vector (`fallback:feature-hash`) if OpenRouter is unavailable so ingestion still succeeds.
  - Fallback chat is only called when Groq fails.

### Application-Level Rate Limits (`slowapi`)

Configured in `.env.local` (backed by `memory://` in dev or Redis/Memcached in production):

| Scope | Env Var | Default |
| --- | --- | --- |
| Default | `RATE_LIMIT_DEFAULT` | `100/minute` |
| Auth | `RATE_LIMIT_AUTH` | `20/minute` |
| Health | `RATE_LIMIT_HEALTH` | `30/minute` |
| Chat ask/edit/regen | `RATE_LIMIT_CHAT` | `10/minute` |
| Document upload | `RATE_LIMIT_UPLOAD` | `5/minute` |
| Excel export | `RATE_LIMIT_REPORT` | `5/minute` |

---

## Seeding Credentials & Auth

The app starts with no users in Postgres. You create the initial superuser (`leadership` role + `is_superuser=true`) by running `backend/app/seed.py`:

1. Set these variables in `.env.local` (or in Render → **Environment** for production):

   ```env
   BOOTSTRAP_ADMIN_EMAIL=admin@veltrix.com
   BOOTSTRAP_ADMIN_PASSWORD=your-strong-password-min-8-chars
   BOOTSTRAP_ADMIN_FULL_NAME=Bootstrap Admin
   ```

   `BOOTSTRAP_ADMIN_PASSWORD` must be at least **8 characters**.

2. Run migrations and seed from `backend/` (with the virtual environment active):

   ```powershell
   cd backend
   alembic upgrade head
   python -m app.seed
   ```

   On Render, run `python -m app.seed` once in the service **Shell** tab after the first deploy (or run it locally against your production `DATABASE_URL`).

- **Idempotent:** Re-running `python -m app.seed` with the same email will not create duplicates or overwrite an existing password; if the user exists without superuser privileges, it promotes them to superuser.
- **Creating other users:** Sign in with the seeded admin account and register `staff` or `leadership` accounts via the **Users** page (or `POST /api/v1/auth/register`).

Useful auth routes: `/api/v1/auth/login`, `/api/v1/auth/login/json`, `/api/v1/auth/refresh`, `/api/v1/auth/logout`, `/api/v1/auth/me`.

---

## Tests

```powershell
cd backend
pytest
```

---

## Documentation

- `docs/Chat_architecture_and_strategy.md` — Retrieval, grounding, guardrails, and chat API
- `docs/Document_ingestion_strategy.md` — Upload validation, chunking, embeddings, and dashboard rebuild
- `docs/Part2_test_report.md` — 10-question test suite, quality/speed measures, and failures
- `docs/Part3_test_report.md` — Unedited answers and evaluations for the 6 Part 3 prompts
- `docs/Edge_cases_report.md` — 16-case edge-case matrix (`EC-01`–`EC-16`)
- `docs/Finance_head_note.md` — What the system should and should not yet be trusted with
