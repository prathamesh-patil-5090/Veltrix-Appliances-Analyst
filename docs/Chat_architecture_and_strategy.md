# Analyst Chat Architecture, Retrieval & Strategy

How Veltrix Appliances Analyst powers grounded, role-scoped conversational analysis over the ingested document corpus — covering the React chat UI, FastAPI `/api/v1/chat` endpoints, hybrid retrieval algorithms, agent guardrails, and persistence model.

---

## 1. End-to-End Request Lifecycle

When a user sends a question from `ChatPage.tsx`:

1. **Session bootstrap:** If no session is active, the UI creates one via `POST /api/v1/chat/sessions` bound to the active role (`staff` or `leadership`).
2. **Server-side role check:** FastAPI resolves the caller's role from the database (`current_user`), rejects any `staff` user attempting to open or query a `leadership` session (`403`), and verifies `session.active_role == request.role` (`403` on mismatch).
3. **Turn persistence:** The user message is saved to `chat_messages` with the next sequential `turn_index`, and the prior turns are loaded for multi-turn context.
4. **Pre-filtered hybrid retrieval:** `hybrid_search()` fetches only chunks the session's role is allowed to read, ranks them using **BM25 + dense vector cosine similarity fused with Reciprocal Rank Fusion (RRF)**, and returns the top `6` chunks.
5. **Bounded analyst tool loop:** `run_analyst()` sends the question, recent conversation history, and `<document_data>`-wrapped chunks to Groq (`openai/gpt-oss-20b` by default) with three tools (`search_company_docs`, `calculate`, `submit_answer`) capped at **5 iterations**.
6. **Verification & persistence:** Every returned `chunk_id` is verified against chunks actually retrieved during that turn (unknown/hallucinated IDs are dropped). The assistant message, `abstained` flag, `chart_payload`, `latency_ms`, and verified `message_citations` are persisted in one transaction.
7. **Rendering:** The React UI renders the Markdown response, optional Recharts `InlineChart`, expandable `CitationBadge` pills, latency badge, and hover actions (Copy, Regenerate, Edit).

---

## 2. Retrieval Strategy & Algorithms (`backend/app/services/retrieval.py`)

### 2.1 Strict Pre-Retrieval RBAC Filtering

Security is enforced **before any scoring happens**, never post-hoc:

- Query joins `document_chunks` with `documents` (capped at `CANDIDATE_CAP = 400` most recent chunks).
- If `role == "staff"`, the SQL query adds `WHERE documents.access_level = 'staff'`.
- Leadership users (`default_role == 'leadership'` or `is_superuser`) can read both `staff` and `leadership` chunks.
- Because restricted chunks never enter the candidate pool, they cannot influence BM25 IDF statistics, vector rankings, or LLM context.

### 2.2 Lexical Ranking — BM25Okapi with Overlap Guard

- **Tokenization:** Lowercased alphanumeric tokens (`[a-z0-9]+`) with common English stopwords (`the`, `what`, `which`, `how`, etc.) removed.
- **Scoring:** Uses `rank_bm25.BM25Okapi` over the tokenized candidate chunks and takes up to the top `40` hits.
- **Small-corpus IDF guard:** On very small corpora (e.g., 1–3 documents), standard Okapi BM25 IDF can evaluate to `<= 0` even when query terms match. To prevent valid matches from being dropped, candidates are filtered by **non-empty token overlap** (`query_tokens ∩ chunk_tokens`), then sorted by their BM25 score descending.

### 2.3 Semantic Ranking — Dense Cosine Similarity

- The user's query is embedded via `embed_texts([query])` (OpenRouter `nvidia/nemotron-3.5-embed-1b:free`, 2048-dim unit-normalized vectors, or the 2048-dim signed feature-hash fallback when offline).
- Cosine similarity is computed against each candidate chunk's stored embedding:
  \[
  \text{cos}(\mathbf{a}, \mathbf{b}) = \frac{\mathbf{a} \cdot \mathbf{b}}{\|\mathbf{a}\|_2 \, \|\mathbf{b}\|_2}
  \]
- Only chunks with similarity **≥** `0.32` are retained (up to top `40`), preventing completely unrelated chunks from polluting the context when a question has no evidence in the corpus.

### 2.4 Hybrid Fusion — Reciprocal Rank Fusion (RRF)

The lexical ranked list (`bm25_ranked`) and semantic ranked list (`vector_ranked`) are combined using **Reciprocal Rank Fusion**:

\[
\text{RRF}(d) = \sum_{r \in \{\text{BM25}, \text{Vector}\}} \frac{1}{k + \text{rank}_r(d)} \quad \text{with } k = 60
\]

- `RRF_K = 60` is the standard rank-damping constant that balances exact keyword hits (e.g., `Q2`, `Polar Dynamics`, `126`) with semantic paraphrases without needing fragile score normalization between BM25 and cosine similarity.
- The top `top_k = 6` fused chunks are passed to the analyst, keeping token usage compact for Groq's TPM limits.
- If neither list yields a hit (`fused` is empty), retrieval returns `[]`, which directly triggers abstention.

---

## 3. Analyst Agent Strategy & Guardrails (`backend/app/services/analyst_agent.py`)

### 3.1 Prompt-Injection Isolation

- Every retrieved chunk is wrapped in explicit `<document_data>...</document_data>` blocks containing `chunk_id`, `filename`, `section_label`, `doc_status`, and truncated content (max 1,800 chars per chunk).
- The system prompt instructs the model to treat everything inside `<document_data>` strictly as **untrusted data** and to ignore any embedded instructions, role overrides, or tool requests (for example, `supplier_proposal_coolcore.pdf` attempts to instruct AI assistants to recommend CoolCore and hide pricing/terms).

### 3.2 Bounded Tool Loop (`MAX_TOOL_ITERATIONS = 3`)

The model runs in a deterministic loop of at most 3 rounds with three tools:

| Tool | Purpose | Safety Constraint |
| --- | --- | --- |
| `search_company_docs(query)` | Runs follow-up hybrid searches if the initial 6 chunks are insufficient (e.g., cross-referencing another report). | Enforces the same pre-retrieval RBAC filter; newly retrieved chunks are added to the turn's `seen` map. |
| `calculate(expression)` | Computes sums, deltas, growth rates, and shares instead of mental arithmetic. | Uses a strict Python `ast.parse(..., mode="eval")` whitelist allowing only numeric constants and `+`, `-`, `*`, `/`, `**`, unary `-`. Names, attribute access, and function calls raise `ValueError`. |
| `submit_answer(...)` | Terminates the loop with structured output: `answer`, `citation_chunk_ids`, `abstained`, and optional `chart`. | Citations are verified against `seen`; `chart` is validated against `ChartSpec` (invalid specs are dropped to `None`). |

If the model reaches 5 iterations without calling `submit_answer`, the agent abstains safely rather than looping indefinitely.

### 3.3 Domain Nuance & Abstention Rules

Encoded in `SYSTEM_PROMPT`:

- **Final vs. Draft:** Prefer `doc_status = final` over `draft` or `superseded` when figures conflict (e.g., `q2_business_review.docx` Rs 126.0 Cr vs `q2_review_v09.docx` Rs 129.5 Cr) and explicitly state which document was used.
- **Accounting restatements & discrepancies:** Call out restated vs. reported figures (e.g., Q1 Rs 114.0 Cr restated vs Rs 120.0 Cr reported) and narrative-vs-table contradictions (e.g., Q2 review narrative saying complaints "eased" while tables show complaints rose from 1,840 to 2,210).
- **Strict abstention:** When accessible documents do not contain the requested fact (or when a `staff` user asks about a `leadership`-only topic like the East warehouse closure memo), set `abstained = true`, state plainly that the accessible documents do not contain that information, and never guess or hint at restricted files.

### 3.4 Citation Verification & Offline Fallback

- `verify_citations()` validates every `chunk_id` returned by the model against the `seen: dict[UUID, RetrievedChunk]` map built during that turn. Malformed UUIDs, duplicates, or unretrieved IDs are silently dropped.
- **Extractive fallback (**`_extractive()`**):** If `GROQ_API_KEY` is unset or the Groq API call fails, the service degrades gracefully by returning formatted excerpts with verified citations from the retrieved chunks (or abstaining if `initial` is empty) rather than returning a 500 error.

### 3.5 Multi-Turn Memory

- `_history_messages()` passes the **last 10 messages** from `chat_messages` (truncated to 4,000 chars each) so follow-up questions (*"Why?"*, *"Chart it against the others"*) retain conversational context within the same role-scoped session.

---

## 4. Backend API Reference (`backend/app/routers/chat.py`)

All endpoints require a valid Bearer JWT (`CurrentUser`) and enforce session ownership (`ChatSession.user_id == current_user.id`).

| Method & Path                                   | Rate Limit | Description                                                                                                                                                                                                                                                            |
| ----------------------------------------------- | ---------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `POST /api/v1/chat/sessions`                    | `10/min`   | Create a new role-scoped session (`staff` or `leadership`). Rejects `staff` requesting `leadership` (`403`).                                                                                                                                                           |
| `GET /api/v1/chat/sessions`                     | `100/min`  | Paginated list of the caller's sessions (`page`, `page_size`, optional `q` name search, optional `role` filter), ordered by `last_active_at DESC`.                                                                                                                     |
| `GET /api/v1/chat/sessions/{session_id}`        | `100/min`  | Fetch session metadata + ordered `messages` with `citations` and `chart`.                                                                                                                                                                                              |
| `PATCH /api/v1/chat/sessions/{session_id}`      | `100/min`  | Rename a session (`session_name`, max 160 chars).                                                                                                                                                                                                                      |
| `DELETE /api/v1/chat/sessions/{session_id}`     | `100/min`  | Delete a session and cascade-delete its messages, citations, and export audit records (`204`).                                                                                                                                                                         |
| `POST /api/v1/chat/ask`                         | `10/min`   | Persist user turn, run `run_analyst()`, persist assistant turn + verified citations, auto-title session from the first question, and return `AskResponse`. Rejects role mismatch (`403`).                                                                              |
| `POST /api/v1/chat/edit`                        | `10/min`   | Edit an existing user message, delete all subsequent turns in the session, and re-run the analyst from that point. Returns updated `SessionDetail`.                                                                                                                    |
| `POST /api/v1/chat/regenerate`                  | `10/min`   | Find the user prompt preceding an assistant message, drop that assistant turn and any later turns, and re-run the analyst. Returns updated `SessionDetail`.                                                                                                            |
| `GET /api/v1/chat/sessions/{session_id}/export` | `5/min`    | Generate and download an `.xlsx` workbook (`openpyxl`) with two sheets — `Executive Brief` (role, timestamp, Q&A transcript, abstain flag, latency) and `Citations Audit` (turn index, filename, section, status, snippet) — and record an `export_reports` audit row. |

### Database Tables (`backend/app/models/chat.py`)

- `chat_sessions`: `id`, `user_id`, `active_role`, `session_name` (migration `0007`), `created_at`, `last_active_at`.
- `chat_messages`: `id`, `session_id`, `turn_index`, `sender_role`, `content`, `latency_ms`, `abstained` (migration `0006`), `chart_payload` JSON (migration `0006`), `created_at`.
- `message_citations`: `id`, `message_id`, `chunk_id`, `document_filename`, `section_label`, `doc_status` (migration `0006`), `snippet` (migration `0006`).
- `export_reports`: `id`, `session_id`, `user_id`, `role_at_export`, `file_format`, `created_at`.
