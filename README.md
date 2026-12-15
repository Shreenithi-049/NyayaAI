# NyayaAI — Legal Search Engine

A full-stack AI-powered Indian legal research platform for Citizens, Lawyers, and Judges.

For Module 2, see the [Windows startup and Colab guide](docs/module2/TESTING_GUIDE.md), [evaluation results](docs/module2/EVALUATION_REPORT.md) and [remaining limitations](docs/module2/IMPLEMENTATION_STATUS.md).

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React 18, Tailwind CSS, React Router v7, Axios |
| Backend | FastAPI, SQLAlchemy, Alembic, Pydantic v2 |
| Database | SQLite (dev) via `nyayaai.db` |
| AI/ML | `sentence-transformers` (all-MiniLM-L6-v2) for semantic embeddings |
| External APIs | Indian Kanoon API, eCourtsIndia Partner API |
| Auth | JWT (python-jose), bcrypt password hashing |
| Email | SMTP (Gmail) for OTP verification |
| PDF | PyMuPDF, pdfplumber, ReportLab |

---

## Project Structure

```
Nyayaai-legal-search-engine/
├── backend_fastapi/
│   ├── app/
│   │   ├── api/              # FastAPI route handlers
│   │   ├── core/             # Config, DB, JWT, security
│   │   ├── dataset/          # Local fallback JSON documents (acts, judgments)
│   │   ├── middleware/       # JWT auth middleware
│   │   ├── models/           # SQLAlchemy ORM models
│   │   ├── repositories/     # DB query layer
│   │   ├── schemas/          # Pydantic request/response schemas
│   │   ├── services/         # Business logic layer
│   │   └── main.py           # FastAPI app entry point
│   ├── alembic/              # DB migration scripts
│   ├── scripts/              # Utility scripts
│   ├── requirements.txt
│   └── .env
└── frontend/
    ├── src/
    │   ├── api/              # Axios instance
    │   ├── components/       # Shared UI components & route guards
    │   ├── config/           # Role and mode config
    │   ├── context/          # AuthContext, ModeContext
    │   ├── hooks/            # useAuth hook
    │   ├── layouts/          # AuthLayout, MainLayout, ModeLayout
    │   ├── pages/            # All page components by role
    │   ├── services/         # API service functions
    │   └── App.js            # Routes
    └── package.json
```

---

## Setup & Running

### Prerequisites
- Python 3.10+
- Node.js 18+ & npm

### Backend

```bash
cd backend_fastapi
python -m venv venv
venv\Scripts\activate          # Windows
pip install -r requirements.txt
alembic upgrade head
python run_local.py
```

- API docs: http://localhost:8000/docs
- Health check: http://localhost:8000/api/health

### Frontend

```bash
cd frontend
npm install
npm start
```

- App: http://localhost:3000
- Proxies API calls to http://localhost:8000 automatically

---

## Environment Variables (`backend_fastapi/.env`)

| Variable | Description |
|---|---|
| `DATABASE_URL` | SQLite path (`sqlite:///./nyayaai.db`) |
| `JWT_SECRET` | Secret key for JWT signing |
| `JWT_ALGORITHM` | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Token expiry (default: 1440 = 24h) |
| `INDIAN_KANOON_API_TOKEN` | Token from https://api.indiankanoon.org/api/ |
| `ECOURTS_API_TOKEN` | eCourtsIndia partner API token |
| `ECOURTS_API_BASE_URL` | `https://webapi.ecourtsindia.com` |
| `CITIZEN_CHAT_PROVIDER` | Chat provider (`openai` or `gemini`) |
| `OPENAI_API_KEY` | Server-side key for the OpenAI provider |
| `GEMINI_API_KEY` | Server-side key for the Gemini provider |
| `CITIZEN_CHAT_MODEL` | Optional model override (defaults to `gpt-6.1-terra` or `gemini-3.8-flash`) |
| `SMTP_*` | Gmail SMTP credentials for OTP emails |
| `ALLOWED_ORIGINS` | CORS origins (e.g. `http://localhost:3000`) |
| `MAX_UPLOAD_SIZE_MB` | Max PDF upload size (default: 50) |
| `UPLOAD_DIR` | Directory for uploaded files |

---

## Phase 5 — Citizen Chat Status

### Implemented

- Citizen Dashboard **Ask a Question** now uses authenticated `POST /api/citizen/chat`. It answers general questions directly and uses recent turns in the open chat to interpret follow-ups.
- Users can select English, Tamil, or Hindi, or let the assistant choose the reply language. The existing transliteration input is available in the chat.
- Legal questions use the existing BGE-M3 multilingual index. The chat links answers to retrieved passages and displays stored judgment titles, courts, and citations. It reports when the available evidence is too limited to support an answer.
- The chat supports retry after a failed turn and uses read-only evidence retrieval. OpenAI and Gemini are supported, with provider selection through `CITIZEN_CHAT_PROVIDER`.

### Verified

- Six backend chat tests and two frontend chat tests passed with mocked generation.
- All 23 multilingual retrieval checks and all six Phase 4 test groups passed.
- The production frontend build succeeded with existing lint warnings.

### Pending

- Enable live generation with the selected provider's server-side API key in `backend_fastapi/.env` or the backend process environment, then restart FastAPI. Use only synthetic or anonymized questions on the Gemini free tier. See [the example environment settings](backend_fastapi/.env.example).
- Run the live English, Tamil, and Hindi benchmark for general questions, legal questions, follow-ups, and unrelated questions. Review whether cited passages support the legal claims, especially when retrieval returns weak evidence.
- Measure live latency and token usage, then calibrate `CITIZEN_CHAT_MIN_SIMILARITY` against the benchmark.
- The first release returns complete replies as JSON. Streaming is deferred until after live validation.

---

## User Roles & Dashboards

### Citizen
- **Legal Research** — Semantic search across Indian Kanoon + local DB
- **Legal Repository** — Browse stored judgments and acts
- **Case Analysis** — Upload a case PDF and get AI analysis
- **Ask a Question** — Plain-language legal Q&A
- **Legal Draft Generator** — Generate legal document drafts
- **Find a Lawyer** — Search lawyers via eCourtsIndia API

### Lawyer
- **Advanced Research** — Deep legal research with precedent ranking
- **Argument Research** — Find supporting/opposing authorities for an argument
- **Citation Finder** — Find citations for a legal proposition
- **Case Brief Generator** — Auto-generate structured case briefs

### Judge
- **Judgment Comparison** — Compare two judgments side-by-side
- **Precedent Analysis** — Analyze binding/persuasive precedents on an issue
- **Legal Reasoning** — Extract ratio decidendi and obiter dicta
- **Case Law Synthesis** — Synthesize the legal position across multiple cases

---

## Core Architecture

### Authentication Flow
1. User registers → OTP sent via SMTP → OTP verified → account activated
2. Login → JWT issued → stored in `localStorage` → sent as `Authorization: Bearer <token>` on every request
3. Role (`citizen` / `lawyer` / `judge`) stored in JWT payload → frontend route guards enforce access

### Search Pipeline (`GET /api/research/search`)
1. The default search ranks indexed local records and requests live Indian Kanoon matches when the interactive budget and token allow it. Local-only searches stay offline.
2. Results are merged by identity, preferring the indexed copy. Local results remain available when the provider is unavailable.
3. When authorized for retention, the background importer fetches up to three new full documents per search by default (IK_IMPORT_LIMIT, 0–10). It commits the text and both indexes together, without saving a duplicate PDF. Already stored provider IDs are skipped.

Startup does not run acquisition. See [search enrichment settings and tests](docs/module2/TESTING_GUIDE.md#search-driven-repository-growth) for the spending ceiling, disk reserve and opt-out.

### Module 2 training

Use the [standalone Colab notebook](notebooks/NyayaAI_Module2_Colab.ipynb) on a free GPU and the [CPU deployment guide](docs/module2/TESTING_GUIDE.md). Model training is independent of repository growth.

### Embedding Service
- Model: `sentence-transformers/all-MiniLM-L6-v2` (384-dim vectors)
- Embeddings stored as JSON strings in `legal_documents.embedding` column
- Used for English-only semantic search and similar-case retrieval

### Multilingual Embedding Service
- Model: `BAAI/bge-m3` (1024-dim vectors)
- Supports English, Tamil, and Hindi
- Embeddings stored in `multilingual_index` table (separate from MiniLM)
- Enables cross-language semantic retrieval (e.g., Tamil query → English documents)

### Document Ingestion (`ik_ingestion_service`)
- Deduplicates by `external_id` (Indian Kanoon `tid`)
- Downloads PDF from IK if available, otherwise generates PDF from judgment text via ReportLab
- Extracts structured fields (facts, issues, arguments, reasoning, decision, acts/sections, judges) using regex-based `case_processing_service`

---

## API Endpoints Summary

| Method | Path | Description |
|---|---|---|
| GET | `/api/health` | Health check |
| POST | `/api/auth/register` | Register new user |
| POST | `/api/auth/verify-otp` | Verify OTP |
| POST | `/api/auth/login` | Login, returns JWT |
| GET | `/api/research/search?query=` | Unified legal search (English, MiniLM 384-dim) |
| POST | `/api/research/multilingual-search` | Multilingual semantic search (EN/TA/HI, BGE-M3 1024-dim) |
| GET | `/api/research/case/{id}` | Full case detail |
| GET | `/api/research/case/{id}/download` | Download case PDF |
| POST | `/api/research/case/{id}/add-to-repository` | Ingest case into local DB |
| GET | `/api/documents` | List uploaded documents |
| POST | `/api/documents/upload` | Upload PDF document |
| GET | `/api/dashboard` | Dashboard stats |
| POST | `/api/judge/judgment-comparison` | Compare two judgments |
| POST | `/api/judge/precedent-analysis` | Precedent analysis |
| POST | `/api/judge/legal-reasoning` | Legal reasoning extraction |
| POST | `/api/judge/case-law-synthesis` | Case law synthesis |
| POST | `/api/lawyer/advanced-research` | Advanced legal research |
| POST | `/api/lawyer/argument-research` | Argument research |
| POST | `/api/lawyer/citation-finder` | Citation finder |
| POST | `/api/lawyer/case-brief` | Case brief generation |
| GET | `/api/citizen/lawyers` | Find lawyers (eCourts) |
| POST | `/api/citizen/legal-drafts` | Generate legal draft |
| POST | `/api/citizen/chat` | Authenticated multilingual chat with conversation history and legal sources |

---

## Database Models

### `legal_documents`
Core table. Stores all legal documents (acts, judgments, landmark cases) with:
- Metadata: `title`, `court`, `year`, `citation`, `category`, `source`, `external_id`
- Content: `judgment_text`, `extracted_text`, `summary`
- Structured fields: `case_facts`, `legal_issues`, `arguments`, `court_reasoning`, `final_decision`, `acts_sections`, `judges`
- AI: `embedding` (JSON string of 384-dim float vector)
- Files: `file_path`, `pdf_path`

### `users`
User accounts with `email`, `hashed_password`, `role` (citizen/lawyer/judge), `is_active`

### `pending_registrations`
Temporary OTP storage during registration flow

### `analysis_results`
Cached judicial intelligence outputs (judgment comparison, precedent analysis, etc.)

### `lawyer_analysis_results`
Cached lawyer tool outputs (advanced research, citations, case briefs)

### `multilingual_index`
Dedicated table for BGE-M3 multilingual embeddings:
- One row per document chunk (most documents fit in single chunk)
- Columns: `document_id`, `embedding_vector` (1024-dim JSON), `model_name`, `embedding_dim`, `document_language`, `chunk_index`, `chunk_text`, `content_hash`, `indexed_at`
- Completely isolated from MiniLM 384-dim embeddings in `legal_documents.embedding`

---

## Known Issues & Notes

- Live search requires an Indian Kanoon API token and an explicit interactive allowance. The allowance defaults to zero. A token alone does not authorize storage.
- **eCourts API** — The Find a Lawyer feature requires a valid eCourtsIndia partner token.
- **First startup** — `sentence-transformers` downloads the `all-MiniLM-L6-v2` model (~90MB) on first run.
- **SQLite** — Fine for development. For production, switch `DATABASE_URL` to PostgreSQL and install `psycopg2-binary`.

---

## Multilingual Semantic Search

### Endpoint
```
POST /api/research/multilingual-search
```

### Authentication
Public endpoint (no JWT required).

### Supported Languages
| Code | Language |
|------|----------|
| `en` | English  |
| `ta` | Tamil    |
| `hi` | Hindi    |

### Request Body
```json
{
  "query": "string (1-4000 chars)",
  "query_language": "en | ta | hi | auto",
  "document_language": "en | ta | hi | null",
  "top_k": 10
}
```

### Response
```json
{
  "success": true,
  "message": "Found N multilingual result(s).",
  "query": "original query",
  "query_language": "detected or provided language",
  "model_name": "BAAI/bge-m3",
  "embedding_dim": 1024,
  "top_k": 10,
  "total_results": 5,
  "results": [
    {
      "document_id": 123,
      "title": "Document title",
      "court": "Supreme Court of India",
      "case_number": "Writ Petition No. 123 of 2020",
      "document_language": "en",
      "similarity_score": 0.85,
      "similarity_percent": 85.0,
      "source_url": "https://indiankanoon.org/doc/...",
      "matched_snippet": "Relevant text excerpt...",
      "matched_chunk_index": 0
    }
  ]
}
```

### Language Combinations Supported
| Query Language | Document Language |
|----------------|-------------------|
| Tamil | English |
| Hindi | English |
| English | Tamil |
| English | Hindi |
| Tamil | Tamil |
| Hindi | Hindi |

### Similarity Score Interpretation
- Range: `-1.0` to `1.0`
- `1.0` = perfect semantic match
- `0.0` = no semantic relationship
- Negative values indicate semantic opposition (rare)

### Error Responses
| Code | Description |
|------|-------------|
| 422 | Empty query, invalid language, or invalid top_k |
| 503 | Multilingual model unavailable |
| 500 | Internal server error |

### Difference from English MiniLM Search
| Feature | MiniLM Search | BGE-M3 Multilingual Search |
|---------|---------------|---------------------------|
| Endpoint | GET /api/research/search | POST /api/research/multilingual-search |
| Model | all-MiniLM-L6-v2 | BAAI/bge-m3 |
| Dimensions | 384 | 1024 |
| Languages | English only | English, Tamil, Hindi |
| Cross-language | No | Yes |
| Storage | legal_documents.embedding | multilingual_index table |

---

## Utility Scripts

| Script | Purpose |
|---|---|
| `scripts/generate_embeddings.py` | Regenerate embeddings for all documents that have `extracted_text` but no embedding |
| `scripts/clear_existing_cases.py` | Delete local/manual/dummy documents from DB, keeping only IK-ingested records |
| `test_indian_kanoon.py` | Integration test for IK API connectivity, DB insertion, PDF download, and deduplication |



Run:
backend-1--.\venv\Scripts\Activate.ps1
        2--python run_local.py
frontend-npm start

On Windows, run `python run_local.py` from `backend_fastapi` with the virtual environment active. This launcher selects the Windows selector event loop before Uvicorn starts. If a previous server reports `WinError 10014` while accepting connections, stop it with Ctrl+C before restarting. Check `http://127.0.0.1:8000/api/health` after startup.

## Indian Kanoon acquisition

See the [Phase 3 worker guide](ACQUISITION_PHASE3.md) for offline previews, resumable historical searches, spending controls and recovery. Startup does not run this worker. The [Phase 4 identity report](ACQUISITION_PHASE4.md) covers alias preservation, content checks and named refreshes.

See the [Phase 5 daily synchronization guide](ACQUISITION_PHASE5.md) for offline checks, scheduling, recovery and coverage limits. Paid synchronization is disabled by default.

See the [Phase 6 BGE-M3 indexing guide](ACQUISITION_PHASE6.md) for offline audits, backfill and recovery.

See the [Phase 7 search integration report](ACQUISITION_PHASE7.md) for ranking, provider references and offline retrieval checks.

See the [Phase 8 repository analytics guide](ACQUISITION_PHASE8.md) for dashboard metrics, counting rules and synchronization history.

See the [Phase 9 validation report](ACQUISITION_PHASE9.md) for offline coverage, performance measurements, remaining limitations and reproduction commands.

[Phase 10 hybrid search verification](PHASE10_HYBRID_VERIFICATION.md) records the current limits, costs and test evidence. The [earlier public imports](ACQUISITION_PHASE10.md) are retained. The additional public dataset worker is stopped.
