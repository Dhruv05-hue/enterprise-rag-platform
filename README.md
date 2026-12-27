# Enterprise RAG Platform

<div align="center">

  <h3>Secure, multi-tenant document intelligence with hybrid retrieval and grounded AI answers.</h3>

  <p>
    A full-stack Retrieval-Augmented Generation platform built with FastAPI, PostgreSQL + pgvector,
    Redis/RQ, Sentence Transformers, Groq, React and TypeScript.
  </p>

  <p>
    <a href="https://github.com/Dhruv05-hue/enterprise-rag-platform"><img src="https://img.shields.io/badge/Project-Enterprise%20RAG-2563eb" alt="Project"></a>
    <img src="https://img.shields.io/badge/Python-Backend-3776AB?logo=python&logoColor=white" alt="Python">
    <img src="https://img.shields.io/badge/FastAPI-API-009688?logo=fastapi&logoColor=white" alt="FastAPI">
    <img src="https://img.shields.io/badge/React-TypeScript-3178C6?logo=react&logoColor=white" alt="React and TypeScript">
    <img src="https://img.shields.io/badge/PostgreSQL-pgvector-4169E1?logo=postgresql&logoColor=white" alt="PostgreSQL">
    <img src="https://img.shields.io/badge/Redis-RQ-DC382D?logo=redis&logoColor=white" alt="Redis">
  </p>

  <p><b>Built end to end as an engineering portfolio project.</b></p>

</div>

---

## Overview

Enterprise RAG Platform is a full-stack application for uploading documents, processing them asynchronously, retrieving relevant evidence, and generating answers grounded in document content.

The project focuses on the engineering surrounding a RAG workflow—not only the LLM call. It brings together document processing, hybrid information retrieval, reranking, authorization-aware access, background-job reliability, caching, observability, and a React interface.

### What makes this project different

- **Hybrid retrieval:** combines dense vector search and BM25 retrieval, with Reciprocal Rank Fusion (RRF) and CrossEncoder reranking.
- **Authorization-aware retrieval:** document and organization permissions are applied as part of the retrieval workflow.
- **Reliable ingestion:** documents are processed through Redis/RQ workers, with persistent job state, attempt tracking, recovery handling, and worker-attempt fencing.
- **Grounded responses:** answer generation uses retrieved context and includes citation validation.
- **Application security:** includes authentication, email OTP workflows, password hashing, cookie-based sessions, CSRF protection, rate limiting, and audit events.
- **Operational visibility:** structured application logs, request timing, component-level RAG timing, and database/Redis health checks.
- **Evaluation and measurement:** includes retrieval metrics and local cache/retrieval benchmarks, with limitations documented.

## Architecture

### RAG query flow

```text
React + TypeScript Client
          |
          v
      FastAPI API
          |
          v
 Authentication / Session
          |
          v
 Document & Organization Authorization
          |
          v
       RAG Service
          |
          +-----------------------------+
          |                             |
          v                             v
   Dense Retrieval                 BM25 Retrieval
   PostgreSQL/pgvector             Sparse Search
          |                             |
          +--------------+--------------+
                         |
                         v
                 Reciprocal Rank
                  Fusion (RRF)
                         |
                         v
                CrossEncoder
                  Reranking
                         |
                         v
                  Context Builder
                         |
                         v
                    Groq LLM
                         |
                         v
                Citation Validation
                         |
                         v
                 Structured Answer
```

### Document ingestion flow

```text
PDF Upload
    |
    v
File Validation & Storage
    |
    v
Persistent Ingestion Job
    |
    v
Redis / RQ Queue
    |
    v
Background Worker
    |
    v
Native PDF Text Extraction
    |
    +---- If native text is insufficient ----> Tesseract OCR
    |
    v
Text Cleaning & Page Preprocessing
    |
    v
Chunking
    |
    v
Embedding Generation
    |
    v
PostgreSQL + pgvector
```

### Reliability and access boundaries

- The API stores ingestion-job state in PostgreSQL and dispatches work to Redis/RQ.
- Workers claim queued jobs atomically and track processing attempts.
- Attempt fencing prevents an outdated worker attempt from continuing to modify a newer attempt.
- Retrieval checks the requesting user's document access before using document content.
- Organization membership and document permissions are represented in the backend security and data-access layers.

## Feature set

| Area | Implemented capabilities |
|---|---|
| Document ingestion | PDF upload, file validation, storage, page extraction, preprocessing, chunking and embeddings |
| OCR | Tesseract fallback when native PDF extraction is insufficient; English and German language configuration |
| Retrieval | Dense vector retrieval, BM25, hybrid retrieval, RRF fusion and CrossEncoder reranking |
| Answer generation | Groq LLM integration, structured answer schema, context construction and citation validation |
| Identity | Registration, email verification OTP, login, password reset and JWT-based session handling |
| Application security | Argon2 password hashing, HTTP-only cookie support, CSRF validation, rate limiting and security headers |
| Multi-tenancy | Organizations, membership roles, organization documents and permission management |
| Authorization | Document-level permissions and authorization-aware retrieval |
| Background processing | Redis/RQ ingestion queue, persistent job records, retries/recovery utilities and attempt fencing |
| Data reliability | Database migrations, transaction-aware operations and document-storage cleanup handling |
| Observability | Structured logs, request-duration logging, RAG component timing, startup checks and health/readiness routes |
| Evaluation | Precision@K, Recall@K, MRR, DCG@K and NDCG@K |
| Frontend | React/TypeScript app with authentication, dashboard, documents, personal chat and organization workspace |

## Technology stack

| Layer | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite, Tailwind CSS, Axios, React Router |
| API | Python, FastAPI, Uvicorn, Pydantic |
| Persistence | PostgreSQL, SQLAlchemy, Alembic |
| Vector search | pgvector |
| Embeddings | Sentence Transformers |
| Sparse retrieval | rank-bm25 |
| Reranking | Sentence Transformers CrossEncoder |
| LLM | Groq API |
| Background jobs | Redis, RQ |
| Authentication and security | JWT, Argon2, CSRF protection, SlowAPI |
| PDF and OCR | PyMuPDF, Tesseract, pytesseract, OpenCV, Pillow |
| Testing | pytest |
| Local infrastructure | Docker Compose (Redis service) |

## Retrieval evaluation

The repository includes a development retrieval evaluation dataset and runner. The recorded initial evaluation used **28 evaluation questions across two documents**.

| Retrieval strategy | Precision@K | Recall@K | MRR | NDCG@K |
|---|---:|---:|---:|---:|
| Dense retrieval | 0.6786 | 0.8988 | 0.9643 | 0.9342 |
| BM25 | 0.6429 | 0.8631 | 0.9643 | 0.9148 |
| Hybrid retrieval | 0.6429 | 0.8631 | 0.9643 | 0.9088 |
| Hybrid + reranking | **0.7143** | **0.9345** | 0.9643 | **0.9553** |

**How to read this:** on this small development dataset, hybrid retrieval with reranking produced the strongest Precision@K, Recall@K and NDCG@K values among the listed configurations. These results are dataset-specific; they are not a guarantee of performance on other document collections or production workloads.

## Performance engineering

A local cache benchmark recorded the following measurements:

| Measurement | Observed result |
|---|---:|
| Average cache-hit latency | 0.030 s |
| Average cache-miss latency | 1.289 s |
| Measured latency reduction | 97.71% |
| Measured speed ratio | 43.64× |

These are **initial local measurements** from a small number of samples, not a production load test or an SLA. Results depend on the environment, cache state, document, query and workload.

The project also records timings across request handling and RAG pipeline stages to make performance bottlenecks easier to investigate.

## Security design

Security is treated as part of the application workflow.

- Passwords are hashed with Argon2.
- JWT-based authentication is used for authenticated API operations.
- Cookie-based sessions include CSRF-token validation for state-changing browser requests.
- Email verification and password-reset workflows use one-time codes with expiry and attempt controls.
- API routes apply rate limits.
- Document and organization authorization is enforced in backend services and retrieval paths.
- Audit events record relevant security and organization actions.
- Request-size checks and response security headers are configured in the API.

This documents implemented controls; it should not be interpreted as a completed independent penetration test or security certification.

## Repository layout

```text
enterprise-rag-platform/
├── backend/
│   ├── alembic/                 # Database migrations
│   ├── app/
│   │   ├── api/                 # FastAPI routes and dependencies
│   │   ├── core/                # Settings, logging, Redis and queue setup
│   │   ├── database/            # SQLAlchemy models and sessions
│   │   ├── evaluation/          # Retrieval and generation evaluation
│   │   ├── ingestion/           # PDF, OCR, chunking, embeddings and storage
│   │   ├── llm/                 # RAG orchestration, prompts and citations
│   │   ├── retrieval/           # Dense, BM25, hybrid search and reranking
│   │   ├── schemas/             # Request and response schemas
│   │   ├── security/            # Tokens, permissions, CSRF and audit logic
│   │   ├── workers/             # Background ingestion and recovery
│   │   └── main.py              # FastAPI application
│   ├── tests/                   # Backend test suite
│   ├── alembic.ini
│   └── run_worker.py            # RQ worker entry point
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── context/
│   │   ├── pages/
│   │   ├── services/
│   │   └── App.tsx
│   └── package.json
├── storage/                     # Local document storage (runtime data)
├── .env.example
├── compose.yaml                 # Redis service
├── requirements.txt
└── README.md
```

## Getting started

### Prerequisites

Install the following before starting:

- Python (use a version compatible with the pinned dependencies)
- Node.js and npm (for the frontend)
- PostgreSQL with the pgvector extension
- Redis
- Tesseract OCR with the required language data
- A Groq API key

### 1. Clone the repository

```bash
git clone https://github.com/Dhruv05-hue/enterprise-rag-platform.git
cd enterprise-rag-platform
```

### 2. Configure environment variables

Create a local environment file from the example:

**PowerShell**
```powershell
Copy-Item .env.example .env
```

**macOS / Linux**
```bash
cp .env.example .env
```

Update the values in `.env`. The example file documents the expected settings, including:

- `DATABASE_URL`
- `MIGRATION_DATABASE_URL`
- `GROQ_API_KEY`
- `JWT_SECRET_KEY`
- `OTP_HASH_SECRET`
- `REDIS_URL`
- Brevo email settings for live email delivery

Use unique, strong secrets. Never commit your real `.env` file or API credentials.

### 3. Prepare PostgreSQL

Create the development database and enable pgvector:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

Configure the application and migration database URLs in `.env`. The application is designed to use a restricted application database account separately from the migration account.

### 4. Start Redis

The repository's Compose file starts Redis:

```bash
docker compose up -d redis
```

The Compose configuration uses a named external volume. Create that volume before the first run if it does not already exist:

```bash
docker volume create redis-data
```

### 5. Install backend dependencies

From the repository root:

```bash
python -m venv venv
```

Activate the environment.

**PowerShell**
```powershell
.\venv\Scripts\Activate.ps1
```

**macOS / Linux**
```bash
source venv/bin/activate
```

Install the pinned dependencies:

```bash
pip install -r requirements.txt
```

### 6. Install Tesseract OCR

Install Tesseract separately and make sure the executable is available on the system path. Configure the English and German language data used by the current OCR configuration.

### 7. Apply database migrations

From the repository root:

```bash
alembic -c backend/alembic.ini upgrade head
```

Make sure the migration database URL is configured correctly before running migrations.

### 8. Start the backend API

From the repository root:

```bash
uvicorn app.main:app --reload --app-dir backend
```

API documentation is available at:

- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc

### 9. Start the background worker

Open a second terminal, activate the same Python virtual environment, and run the worker from the repository root:

```bash
python backend/run_worker.py
```

The worker consumes document-ingestion jobs from Redis/RQ.

### 10. Start the frontend

Open a third terminal:

```bash
cd frontend
npm install
npm run dev
```

Vite prints the local frontend URL after startup. The current API CORS configuration allows the local Vite origins `http://localhost:5173` and `http://127.0.0.1:5173`.

## Running tests

Backend tests are located in `backend/tests`. From the backend directory, activate the project virtual environment and run:

```powershell
cd backend
$env:PYTHONPATH = (Get-Location).Path
pytest -q
```

The development test run recorded during README preparation completed with **267 passing backend tests**. This is a local test result, not a claim that a hosted CI pipeline is currently passing.

## Current status and known limitations

This is an actively developed engineering project. Core backend workflows, retrieval, authentication/security features, background processing, observability and the frontend application have been implemented.

Known validation boundaries:

- OCR fallback works, but OCR accuracy varies by document quality and layout. Complex tables and low-quality scans can produce incomplete text.
- Retrieval evaluation currently uses a small development dataset; broader document and query coverage is needed.
- Cache measurements are local micro-benchmark results, not production load-test results.
- Deployment under production infrastructure, sustained load testing, and an independent end-to-end security assessment are separate validation activities.
- Live transactional email delivery depends on valid Brevo configuration.

The project should therefore be viewed as a **production-oriented engineering portfolio project**, not as a claim of independently audited or production-scale operation.

## Roadmap

- [ ] Expand retrieval evaluation across larger and more diverse datasets.
- [ ] Improve OCR quality assessment and structured-table extraction.
- [ ] Add broader end-to-end integration coverage.
- [ ] Validate deployment, scaling and sustained-load behaviour.
- [ ] Complete an end-to-end security review.
- [ ] Add architecture diagrams and product demonstration screenshots.

## Engineering principles

The project is developed around a few practical principles:

1. **Authorization before retrieval:** users should only retrieve content they are allowed to access.
2. **Reliable background work:** ingestion jobs need persistent state, safe claiming and recovery behaviour.
3. **Evidence-grounded generation:** answers should be based on retrieved document context, with citations validated before returning the response.
4. **Measure before optimizing:** retrieval and cache improvements are evaluated with explicit metrics and documented limitations.
5. **Keep operational behaviour visible:** logs, timings and health checks make failures and bottlenecks easier to diagnose.

## Author

**Dhruv Pawar**

- GitHub: [@Dhruv05-hue](https://github.com/Dhruv05-hue)
- Project: [Enterprise RAG Platform](https://github.com/Dhruv05-hue/enterprise-rag-platform)

---

<p align="center">
  <i>Built to explore the engineering challenges behind secure, reliable and measurable Retrieval-Augmented Generation systems.</i>
</p>
