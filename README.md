# Enterprise RAG Platform

<div align="center">

**A secure, multi-tenant document intelligence platform with hybrid retrieval, grounded AI answers, and reliable background ingestion.**

[![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)](https://www.python.org/) [![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/) [![React](https://img.shields.io/badge/Frontend-React-61DAFB?logo=react&logoColor=black)](https://react.dev/) [![TypeScript](https://img.shields.io/badge/Language-TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/) [![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/) [![Redis](https://img.shields.io/badge/Queue%20%26%20Cache-Redis-DC382D?logo=redis&logoColor=white)](https://redis.io/)

[Repository](https://github.com/Dhruv05-hue/enterprise-rag-platform) · [Local API documentation](http://127.0.0.1:8000/docs)

</div>

---

## Overview

Enterprise RAG Platform is a full-stack Retrieval-Augmented Generation (RAG) application for uploading PDF documents, processing them in the background, searching their contents, and generating answers grounded in retrieved document evidence.

The project focuses on the engineering required around a RAG workflow: document extraction and OCR, embedding generation, hybrid retrieval, reranking, citation validation, tenant-aware access control, background-job recovery, caching, observability, and a user-facing web application.

The backend uses **FastAPI, PostgreSQL, pgvector, Redis/RQ, Sentence Transformers, and Groq**. The frontend uses **React, TypeScript, Vite, and Tailwind CSS**.

## Highlights

- PDF ingestion with native text extraction and Tesseract OCR fallback.
- Multilingual dense embeddings stored in PostgreSQL with pgvector.
- Hybrid retrieval combining vector search and BM25 keyword search.
- Reciprocal Rank Fusion (RRF) and Cross-Encoder reranking.
- Groq-powered answer generation with structured responses and citation validation.
- Personal and organization-owned documents with document-level permissions.
- Authentication, email OTP verification, password recovery, cookie sessions, and CSRF protection.
- Redis/RQ background ingestion with persistent job state, atomic claiming, recovery, and attempt fencing.
- Redis-backed RAG response caching and API rate-limit storage.
- Persistent personal and organization conversations.
- Request timing, RAG-stage timing, liveness, readiness, and dependency health checks.
- Automated backend test suite and retrieval evaluation framework.

## System architecture

### Document ingestion

```mermaid
flowchart TD
    A[PDF upload] --> B[File validation]
    B --> C[Store PDF and create database records]
    C --> D[Create persistent ingestion job]
    D --> E[Redis / RQ queue]
    E --> F[Background worker]
    F --> G[Native PDF text extraction]
    G --> H{Text usable?}
    H -- Yes --> J[Text cleaning and preprocessing]
    H -- No --> I[Tesseract OCR fallback]
    I --> J
    J --> K[Page persistence]
    K --> L[Recursive chunking]
    L --> M[Embedding generation]
    M --> N[(PostgreSQL + pgvector)]
    N --> O[Mark ingestion status]
```

### RAG query

```mermaid
flowchart TD
    A[React client] --> B[FastAPI API]
    B --> C[Authenticate user]
    C --> D[Authorize document access]
    D --> E{Valid cache entry?}
    E -- Yes --> F[Validate and return cached response]
    E -- No --> G[Hybrid retrieval]
    G --> H[Dense vector retrieval]
    G --> I[BM25 sparse retrieval]
    H --> J[Reciprocal Rank Fusion]
    I --> J
    J --> K[Cross-Encoder reranking]
    K --> L[Context construction]
    L --> M[Groq LLM]
    M --> N[Citation validation]
    N --> O[Structured answer]
    O --> P[Cache successful response]
    P --> Q[Return answer and citations]
```

**Security boundary:** document authorization is checked before cache access and is also applied inside retrieval. A cached response is not treated as a grant of document access.

## Implemented capabilities

### 1. Document ingestion and processing

- PDF upload validation, including file type/signature and size checks; maximum PDF file size is **10 MB**.
- Generated storage filenames, SHA-256 document hashing, and duplicate-document detection within the applicable ownership scope.
- Page-level extraction and persistence.
- Native PDF text extraction with PyMuPDF and Tesseract fallback when native extraction is insufficient.
- Text preprocessing, including repeated header/footer handling.
- Recursive chunking with word-boundary and sentence-aware overlap handling.
- Embedding generation after chunk creation.
- Ingestion status tracking: `queued`, `processing`, `completed`, and `failed`.

**Current OCR configuration:** 300 DPI rendering, grayscale preprocessing, Tesseract `--oem 3 --psm 3`, and `eng+deu` language data. OCR quality depends on scan and page layout; complex tables and low-quality scans may still require inspection.

### 2. Retrieval and answer generation

| Component | Implementation |
|---|---|
| Dense retrieval | Sentence Transformers embeddings with PostgreSQL/pgvector similarity search |
| Embedding model | `intfloat/multilingual-e5-small` |
| Embedding dimension | 384 |
| E5 formatting | `passage:` for document chunks; `query:` for questions |
| Sparse retrieval | BM25 using `rank-bm25` |
| Hybrid fusion | Reciprocal Rank Fusion (RRF) |
| Reranking | `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` |
| LLM | Groq API; configured default `openai/gpt-oss-20b` |
| Answer validation | Structured response validation and citation checks against retrieved results |

The RAG service retrieves dense and sparse candidates, combines them through RRF, reranks candidates, builds context, constructs the prompt, calls the LLM, and validates returned citations. When usable evidence is unavailable, the API returns an insufficient-context response rather than treating an unsupported answer as grounded.

### 3. Multi-tenancy and document authorization

The data model supports personal and organization-owned documents.

- Organization roles: `owner`, `admin`, and `member`.
- Document access scopes: organization-wide and restricted.
- Explicit document permissions: `read`, `write`, and `manage`.
- Centralized authorization conditions with a default-deny approach.
- Authorization checks at API and retrieval layers, including dense and BM25 retrieval.
- Organization membership is checked when granting access to organization-owned content.
- Removing a member revokes their explicit permissions on documents owned by that organization while preserving permission history.
- Rejoining an organization does not silently reactivate previously revoked permissions.
- Unauthorized document access is returned as not found/access denied to reduce resource-existence disclosure.

### 4. Authentication and application security

- User registration and login with Argon2 password hashing.
- JWT access-token validation and token-version checks.
- Email verification using one-time passwords (OTPs), OTP resend, and password-reset workflows.
- Brevo transactional email integration; live OTP delivery was verified during development.
- OTP expiry, attempt limits, resend cooldowns, and send-rate controls.
- Failed email delivery is handled without exposing provider credentials or internal errors; affected OTPs are invalidated or the registration transaction is rolled back as appropriate.
- HTTP-only authentication cookie support and CSRF validation for cookie-authenticated state-changing requests.
- Axios request handling for credentials and CSRF headers.
- Rate limiting backed by Redis storage.
- Request-size checks, security response headers, and production configuration validation.

The native Vite development origins are `http://localhost:5173` and `http://127.0.0.1:5173`. The local Docker/Nginx frontend uses `http://localhost:8080` and `http://127.0.0.1:8080`. Production deployments must configure their own trusted origins and secure cookie settings.

### 5. Background processing and reliability

Document ingestion is performed outside the upload request using Redis Queue (RQ).

- FastAPI accepts uploads and returns **HTTP 202 Accepted** for queued processing.
- PostgreSQL is the source of truth for ingestion-job state; Redis/RQ handles queue delivery and execution.
- Job records retain an RQ job ID, status, attempt information, timestamps, and failure details.
- Workers atomically claim queued jobs so competing workers cannot both claim the same job.
- Attempt-number and RQ-job-identity fencing prevent stale workers from writing over a newer attempt.
- Queued-job recovery can redispatch a database job whose Redis queue metadata is missing.
- Stale-processing recovery invalidates the prior attempt, assigns a new RQ identity, and requeues the job.
- An ingestion-status endpoint exposes job state and processing information.

Recovery routines are implemented, but their execution is currently manual; a periodic scheduler is not configured. The local Windows worker uses RQ `SimpleWorker` compatibility code. A production deployment should use a suitable Linux worker process and be validated in its target environment.

### 6. Redis caching

Redis is used for RQ queue delivery, RAG response caching, and rate-limit storage.

The RAG cache key includes the pipeline version, personal or organization scope, document ID and SHA-256, user ID, and SHA-256 hash of the normalized question.

- Default cache time-to-live: **300 seconds**.
- Only successful responses with sufficient context are cached.
- Authorization is checked before cache lookup.
- Cached payloads are validated against the RAG response schema.
- Invalid JSON or invalid cached responses are handled and removed where possible.
- Redis cache failures do not fail an otherwise executable RAG request.

### 7. Conversations and web application

The Northstar-branded frontend provides:

- **Authentication:** login, registration, email verification, forgot password, and password reset.
- **Dashboard and documents:** document overview, upload interface, document listing, status filters, filename search, and document-access controls.
- **Personal chat:** persistent conversations, history, create/open/rename/delete operations, document selection, RAG messages, citations, and authorized PDF downloads.
- **Organization workspace:** organization overview, organization chat, organization documents, member management, document permissions, activity/audit views, and organization settings.

The backend stores conversations and messages. Personal and organization conversations are scoped separately, and backend services validate conversation membership and document access rather than relying on frontend filtering alone.

### 8. Audit logging, storage cleanup, and observability

- Audit events cover relevant authentication, document, permission, and organization operations.
- Organization audit-log retrieval supports authorization, filtering, and pagination.
- A PostgreSQL trigger prevents ordinary application-level `UPDATE` and `DELETE` operations on audit records.
- Document deletion uses deferred physical-file cleanup records, with retry handling and stale-job recovery.
- Application startup checks PostgreSQL and Redis connectivity; shutdown closes Redis and SQLAlchemy resources.
- Request logs include HTTP method, path, status code, and elapsed time.
- RAG logs include timings for context building, prompt construction, LLM generation, citation validation, and total RAG execution.
- Health endpoints expose liveness, readiness, and Redis health.

## Technology stack

| Layer | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite, Tailwind CSS, React Router, Axios, React Context |
| Backend API | Python, FastAPI, Uvicorn, Pydantic |
| Database | PostgreSQL, SQLAlchemy, Alembic |
| Vector search | pgvector |
| Embeddings | Sentence Transformers, `intfloat/multilingual-e5-small` |
| Sparse retrieval | `rank-bm25` |
| Reranking | Sentence Transformers CrossEncoder |
| LLM | Groq API |
| Queue and cache | Redis, Redis Queue (RQ) |
| Authentication/security | JWT, Argon2, CSRF protection, SlowAPI |
| PDF/OCR | PyMuPDF, Tesseract, pytesseract, OpenCV, Pillow |
| Testing | pytest |
| Containerization | Docker, Docker Compose, Nginx |
| Local infrastructure | Docker Compose services: frontend, FastAPI API, Linux RQ worker, Redis; PostgreSQL remains external |

## Evaluation and testing

### Retrieval evaluation framework

The evaluation module implements:

- Precision@K
- Recall@K
- Mean Reciprocal Rank (MRR)
- Discounted Cumulative Gain (DCG@K)
- Normalized Discounted Cumulative Gain (NDCG@K)

The evaluation runner compares four retrieval configurations:

1. Dense semantic retrieval.
2. BM25 sparse retrieval.
3. Hybrid retrieval with RRF.
4. Hybrid retrieval followed by Cross-Encoder reranking.

The sanitized repository evaluation dataset contains **25 questions**. Previous 28-question results were produced using an earlier dataset that included personal academic information. Those scores are intentionally not reproduced here because they do not represent a rerun against the sanitized dataset. Use the evaluation runner to generate new report values from the current dataset before publishing comparative retrieval scores.

Timestamped evaluation reports are written to `backend/evaluation_reports/` when the evaluation runner is executed.

### Automated tests

The backend test suite covers application services, API validation, authentication, document permissions, organization access, retrieval components, cache behavior, worker processing, recovery and security-sensitive edge cases.

**Latest recorded full backend test run: 267 passed.** This is a local Pytest result, not a claim that a hosted CI pipeline or production deployment has been independently validated.

Tests use an isolated PostgreSQL test database (`enterprise_rag_test`) and a separate Redis logical database for test work. Keep test and development connection settings separate.

### Cache latency benchmark

An initial local benchmark measured repeated RAG requests with and without a cached response:

| Measurement | Result |
|---|---:|
| Average cache-hit latency | **0.030 s** |
| Average cache-miss latency | **1.289 s** |
| Reported latency reduction | **97.71%** |
| Reported speed ratio | **43.64×** |

The benchmark used one warm-up request, three cache-hit samples, and three cache-miss samples. These figures are a small local benchmark, not a concurrent-load test, production SLA, or guaranteed performance level. Actual latency depends on hardware, database state, network conditions, query, document, and workload.

## API surface

The main API route groups include:

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/v1/auth/register` | Register a user |
| `POST` | `/api/v1/auth/verify-email` | Verify email with OTP |
| `POST` | `/api/v1/auth/resend-verification` | Request another verification OTP |
| `POST` | `/api/v1/auth/login` | Authenticate and establish a session |
| `POST` | `/api/v1/auth/forgot-password` | Request a password-reset OTP |
| `POST` | `/api/v1/auth/reset-password` | Reset a password using OTP |
| `POST` | `/api/v1/documents/upload` | Upload a personal document |
| `GET` | `/api/v1/documents/{document_id}/ingestion-status` | Check ingestion status |
| `POST` | `/api/v1/rag/query` | Query a document using RAG |
| `POST` | `/api/v1/organizations/` | Create an organization |
| `GET` | `/api/v1/organizations/` | List the user's organizations |
| `POST` | `/api/v1/organizations/{organization_id}/documents/upload` | Upload an organization document |
| `POST` | `/api/v1/conversations/` | Create a conversation |
| `GET` | `/api/v1/conversations/` | List personal or organization conversations |
| `GET` | `/api/v1/conversations/{conversation_id}` | Load a conversation and its messages |
| `POST` | `/api/v1/conversations/{conversation_id}/messages` | Send a message and generate a RAG response |
| `GET` | `/api/v1/organizations/{organization_id}/audit-logs` | Retrieve organization audit logs |
| `GET` | `/health/live` | Application liveness check |
| `GET` | `/health/ready` | PostgreSQL and Redis readiness check |
| `GET` | `/health/redis` | Redis health check |

Interactive API documentation is available at `http://127.0.0.1:8000/docs` when the backend is running.

## Repository structure

```text
enterprise-rag-platform/
├── backend/
│   ├── alembic/                 # Database migrations
│   ├── app/
│   │   ├── api/                 # FastAPI routes and dependencies
│   │   ├── core/                # Settings, logging, Redis and queue setup
│   │   ├── database/            # SQLAlchemy models and database sessions
│   │   ├── evaluation/          # Retrieval evaluation metrics and runner
│   │   ├── ingestion/           # PDF/OCR, chunking, embeddings, cache and services
│   │   ├── llm/                 # RAG orchestration, prompts and citations
│   │   ├── retrieval/           # Dense, BM25, hybrid search and reranking
│   │   ├── schemas/             # Request and response schemas
│   │   ├── security/            # Authentication, authorization, CSRF and audit logic
│   │   └── workers/             # Document worker and recovery utilities
│   ├── tests/                   # Automated backend tests
│   ├── Dockerfile               # Linux API/worker image with Tesseract OCR
│   ├── alembic.ini
│   ├── run_worker.py            # Windows development worker entry point
│   └── run_worker_linux.py      # Linux/Docker RQ worker entry point
├── frontend/
│   ├── src/
│   │   ├── components/          # Reusable UI components
│   │   ├── context/             # Authentication and UI contexts
│   │   ├── pages/               # Auth, dashboard, documents, chat and organizations
│   │   ├── services/            # API client and backend service functions
│   │   └── App.tsx
│   ├── Dockerfile               # Multi-stage Vite build and Nginx runtime
│   ├── nginx.conf               # SPA routing and API reverse proxy
│   └── package.json
├── storage/                     # Local runtime PDF storage; not committed
├── .dockerignore                # Excludes secrets and local artifacts from backend build context
├── .env.example
├── compose.yaml                 # Frontend, API, worker, Redis and migration profile
├── requirements.txt
├── requirements-dev.txt
└── README.md
```

## Dockerized local deployment

The repository includes a multi-container Docker setup that was built and tested locally on Windows Docker Desktop.

### Docker service layout

| Service | Responsibility |
|---|---|
| `frontend` | Nginx serves the production React build and proxies `/api/` and `/health/` requests to FastAPI |
| `api` | FastAPI application, authentication, document APIs, and RAG query endpoints |
| `worker` | Linux RQ worker for asynchronous document ingestion |
| `redis` | RQ queue, RAG response cache, and rate-limit storage |
| PostgreSQL | External database with pgvector; it is not created by this Compose file |

The API and worker use the same backend image. They share the uploaded-document directory and the Hugging Face model cache. The API and worker communicate with Redis over the internal Compose network. Nginx forwards API requests to the `api` service.

### 1. Configure the environment

Create `.env` from the template and fill in the required secrets and database credentials:

```powershell
Copy-Item .env.example .env
```

Keep `DATABASE_URL` and `MIGRATION_DATABASE_URL` for native processes running on the host. Add Docker-specific connection strings to `.env` when PostgreSQL runs on the Windows host:

```dotenv
DOCKER_DATABASE_URL=postgresql+psycopg://RAG_APP_USER:PASSWORD@host.docker.internal:5432/enterprise_rag
DOCKER_MIGRATION_DATABASE_URL=postgresql+psycopg://MIGRATION_USER:PASSWORD@host.docker.internal:5432/enterprise_rag
```

Replace the example usernames and passwords with your own. `host.docker.internal` is the Docker Desktop host gateway used by containers to reach PostgreSQL running on the Windows host. Ensure PostgreSQL's listening configuration, client authentication rules, and Windows Firewall allow the intended Docker connection. For a remote or managed PostgreSQL service, use that service's hostname and network configuration instead.

Use a restricted application account and a separate migration account. The local Compose configuration uses development settings and must not be exposed publicly as-is.

### 2. Build the images

Run these commands from the repository root:

```powershell
docker build --progress=plain -f backend/Dockerfile -t enterprise-rag-backend:local .
docker build --progress=plain -f frontend/Dockerfile -t enterprise-rag-frontend:local ./frontend
```

The backend image uses Python 3.13, CPU-only PyTorch, OpenCV headless, Tesseract OCR with English/German language data, and the pinned Python dependencies. The frontend uses a multi-stage build: Node.js compiles the Vite application, then Nginx serves the production static files.

### 3. Prepare the persistent Redis volume and validate Compose

The Compose file declares the Redis volume as external so the project does not implicitly create or remove the existing Redis data volume:

```powershell
docker volume create redis-data
docker compose config --quiet
```

### 4. Inspect database migration state

The migration service is behind the optional `tools` profile. Inspect the current Alembic revision first:

```powershell
docker compose --profile tools run --rm --no-deps migrate alembic current
```

Only if the database is behind the repository's migration head, apply migrations explicitly:

```powershell
docker compose --profile tools run --rm --no-deps migrate
```

Migrations are not run automatically whenever the API container starts. Do not run migrations against an unintended database; confirm the target database before applying changes.

### 5. Start the application

From the repository root:

```powershell
docker compose up -d
docker compose ps
```

The first API startup can take longer because the multilingual embedding and reranking models may need to be downloaded and loaded. The model cache is persisted in the `enterprise-rag-hf-cache` named volume.

Open the application and supporting endpoints:

- Frontend: [http://localhost:8080](http://localhost:8080)
- API documentation: [http://localhost:8000/docs](http://localhost:8000/docs)
- API readiness through Nginx: [http://localhost:8080/health/ready](http://localhost:8080/health/ready)

Check service status and logs:

```powershell
docker compose ps
docker compose logs --tail=100 api
docker compose logs --tail=100 worker
```

### Persistent data and shutdown

- Uploaded PDFs are bind-mounted from `./storage/documents` and shared between the API and worker.
- Redis uses the external `redis-data` volume.
- Hugging Face model files use the named `enterprise-rag-hf-cache` volume.
- PostgreSQL data remains in the external PostgreSQL service.

Stop the services with:

```powershell
docker compose down
```

Avoid `docker compose down -v` unless you intentionally want to remove Compose-managed named volumes, including the Hugging Face model cache. The external Redis volume and host-mounted document directory are managed separately.

### Local Docker verification

The local Docker deployment was verified with the following workflows:

- Backend and frontend image builds completed.
- FastAPI started and reported PostgreSQL/Redis readiness.
- Nginx served the React frontend and proxied API/health requests.
- The Linux RQ worker started and listened on the `document-ingestion` queue.
- A PDF uploaded through the frontend reached the processed state.
- RAG chat returned an answer with citations.

These are local end-to-end results, not a claim of public production deployment, sustained-load testing, or independent security certification.

### Production deployment boundary

The current Compose file is a **local development deployment**. It uses HTTP, development environment settings, localhost-bound ports, and `AUTH_COOKIE_SECURE=false`. Do not expose it directly to the public internet. Before public deployment, configure HTTPS/TLS, secure cookies, production CORS/CSRF origins, strong production secrets, restricted database credentials, backups, firewall/network rules, and production-grade monitoring. Validate the Linux worker, migrations, persistence, and resource limits in the target hosting environment.

---

## Getting started

### Prerequisites

- Docker Desktop with Docker Compose (for the tested local container deployment).
- PostgreSQL with the `pgvector` extension, running as an external service.
- A Groq API key.
- Brevo credentials for live transactional email delivery.

For native development without Docker, also install Python 3.13, Node.js/npm compatible with the frontend toolchain, and Tesseract OCR with English (`eng`) and German (`deu`) language data.

The Compose stack runs the React/Nginx frontend, FastAPI API, Linux RQ worker, and Redis. PostgreSQL remains an external database service and is not created by Compose.

### 1. Clone the repository

```bash
git clone https://github.com/Dhruv05-hue/enterprise-rag-platform.git
cd enterprise-rag-platform
```

### 2. Create and configure the environment

**PowerShell**

```powershell
Copy-Item .env.example .env
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**macOS / Linux**

```bash
cp .env.example .env
python3 -m venv venv
source venv/bin/activate
```

Edit `.env` and set the required local values. Important settings include:

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | Restricted application database connection |
| `MIGRATION_DATABASE_URL` | Database connection used by Alembic migrations |
| `DOCKER_DATABASE_URL` | Database connection used by containers (for Docker Desktop + host PostgreSQL, use `host.docker.internal`) |
| `DOCKER_MIGRATION_DATABASE_URL` | Migration database connection used by the Docker migration service |
| `GROQ_API_KEY` | Groq API credential |
| `GROQ_MODEL` | LLM model identifier; defaults to `openai/gpt-oss-20b` |
| `JWT_SECRET_KEY` | JWT signing secret (at least 32 characters) |
| `OTP_HASH_SECRET` | Secret used for OTP hashing |
| `REDIS_URL` | Development Redis connection |
| `BREVO_API_KEY` | Brevo transactional email credential |
| `BREVO_SENDER_EMAIL` | Verified sender email address |
| `BREVO_SENDER_NAME` | Sender display name |
| `TEST_DATABASE_URL` | Isolated test database connection |
| `TEST_MIGRATION_DATABASE_URL` | Migration connection for the test database |
| `TEST_REDIS_URL` | Separate Redis connection for tests (logical DB 1 by default) |

Generate strong, unique secrets. Never commit `.env`, API keys, database passwords, OTP secrets, or JWT signing keys.

### 3. Prepare PostgreSQL

Create the development database and enable pgvector:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

Configure separate application and migration database credentials. The application should use the restricted account; Alembic should use the migration account.

### 4. Start Redis

For native development, you can start only Redis through Compose. Create the external named volume once, then start the Redis service:

```bash
docker volume create redis-data
docker compose up -d redis
```

The Redis service publishes its port only on `127.0.0.1:6379` and enables append-only persistence.

### 5. Install backend dependencies

```bash
python -m pip install -r requirements-dev.txt
```

The root `requirements.txt` pins the backend runtime dependencies, including Redis/RQ, OpenCV headless, and Pydantic email validation. `requirements-dev.txt` includes the runtime manifest plus test tooling.

For native development, Tesseract is a system executable and must be installed separately; `pytesseract` alone does not install the OCR engine. Ensure the Tesseract executable and `eng`/`deu` trained data are available to the process. The backend Docker image installs Tesseract and these language packs during image construction.

### 6. Apply database migrations

From the repository root:

```bash
alembic -c backend/alembic.ini upgrade head
```

Verify the migration database URL before running migrations. For automated tests, configure the dedicated test database and apply migrations using the test migration target supported by the backend Alembic environment; never point test fixtures at the development database.

### 7. Start the FastAPI backend

From the repository root:

```bash
uvicorn app.main:app --reload --app-dir backend
```

API documentation:

- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`

### 8. Start the RQ worker

Open a second terminal, activate the same Python environment, and run:

```bash
python backend/run_worker.py
```

The Windows development worker consumes document-ingestion jobs from Redis/RQ. The Docker Compose deployment uses the separate Linux entry point `backend/run_worker_linux.py`.

### 9. Start the frontend

Open a third terminal:

```bash
cd frontend
npm install
npm run dev
```

Set `VITE_API_BASE_URL` in the frontend environment to the FastAPI base URL expected by the Axios client, for example `http://127.0.0.1:8000/api/v1` if that is the base-path convention used in your local setup. The backend CORS configuration currently allows the local Vite origins `http://localhost:5173` and `http://127.0.0.1:5173`.

## Running tests

The backend tests are located in `backend/tests`. From PowerShell:

```powershell
cd backend
$env:PYTHONPATH = (Get-Location).Path
pytest -q
```

On macOS/Linux:

```bash
cd backend
PYTHONPATH="$PWD" pytest -q
```

The test configuration uses a dedicated PostgreSQL test database (`enterprise_rag_test`) and a separate Redis logical database. Confirm the test environment variables before running tests.

## Current validation boundaries

This is a **production-oriented engineering portfolio project**, not a claim of independently audited or production-scale operation.

- OCR fallback is implemented, but extraction accuracy varies with scan quality, page layout, and tables.
- BM25 currently builds its search index from the selected document's chunks during retrieval; this is a practical implementation for the current project scope, not a persistent large-corpus index.
- The sanitized evaluation dataset contains 25 questions. New numerical retrieval comparisons should be generated by rerunning evaluation against this dataset.
- The cache benchmark is a small local measurement, not a concurrent-load test or service-level guarantee.
- Background-job recovery and storage-cleanup recovery utilities are implemented, but periodic scheduling is not configured.
- The local Windows worker is a development configuration; Docker uses a separate Linux worker entry point. Production worker deployment still requires environment-specific validation.
- Request-size middleware currently checks the declared `Content-Length`; it does not independently count streamed request bytes.
- The Docker Compose stack has been verified locally on Windows Docker Desktop, including PDF ingestion and citation-backed chat. No independent penetration test, security certification, sustained production-load test, or public production deployment is claimed.

## Author

**Dhruv Pawar**

- GitHub: [@Dhruv05-hue](https://github.com/Dhruv05-hue)
- Project: [Enterprise RAG Platform](https://github.com/Dhruv05-hue/enterprise-rag-platform)

---

<p align="center">
  <i>Built to explore the engineering challenges behind secure, reliable, and measurable Retrieval-Augmented Generation systems.</i>
</p>
