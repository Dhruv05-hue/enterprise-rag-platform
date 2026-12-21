# Enterprise RAG Platform

An enterprise-oriented Retrieval-Augmented Generation (RAG) platform built with FastAPI, PostgreSQL, pgvector and Large Language Models.

The platform enables secure document ingestion, hybrid information retrieval, reranking and context-grounded answer generation with document-level access control.

## Key Features

### Document Processing
- PDF text extraction using PyMuPDF.
- OCR fallback using Tesseract.
- Text cleaning and preprocessing.
- Repeated header and footer removal.
- Recursive and heading-aware document chunking.
- Embedding generation using SentenceTransformers.

### Retrieval Pipeline
- Dense semantic retrieval using pgvector.
- Sparse retrieval using BM25.
- Hybrid retrieval using Reciprocal Rank Fusion (RRF).
- Cross-encoder reranking.
- Context construction for LLM generation.

### RAG Answer Generation
- Groq-powered LLM integration.
- Structured answer generation.
- Citation validation.
- Context-grounded responses.

### Security and Access Control
- JWT-based authentication.
- Argon2 password hashing.
- Multi-tenant organization management.
- Role-based organization membership.
- Document-level permissions (read, write and manage).
- Authorization-aware retrieval.
- Immutable audit logging.
- API rate limiting using SlowAPI.

### Storage Reliability
- Transaction-aware document deletion.
- Database-backed physical-file cleanup jobs.
- Retry handling for failed cleanup operations.

### Retrieval Evaluation
The platform includes an evaluation pipeline with:
- Precision@K
- Recall@K
- Mean Reciprocal Rank (MRR)
- DCG@K
- NDCG@K

Initial development benchmark: 28 evaluation questions across two documents.

| Retrieval Method | Precision@K | Recall@K | MRR | NDCG@K |
|---|---:|---:|---:|---:|
| Dense Retrieval | 0.6786 | 0.8988 | 0.9643 | 0.9342 |
| BM25 | 0.6429 | 0.8631 | 0.9643 | 0.9148 |
| Hybrid Retrieval | 0.6429 | 0.8631 | 0.9643 | 0.9088 |
| Hybrid + Reranking | 0.7143 | 0.9345 | 0.9643 | 0.9553 |

These are initial development benchmark results, not universal performance guarantees.

## Technology Stack

| Category | Technologies |
|---|---|
| Backend | Python, FastAPI |
| Database | PostgreSQL |
| Vector Search | pgvector |
| ORM | SQLAlchemy |
| Migrations | Alembic |
| Embeddings | SentenceTransformers |
| Sparse Retrieval | BM25 |
| Reranking | CrossEncoder |
| LLM | Groq API |
| Authentication | JWT, Argon2 |
| Rate Limiting | SlowAPI |
| PDF Processing | PyMuPDF, Tesseract OCR |
| Validation | Pydantic |

## Architecture Overview

```text
                  User
                   |
                   v
              FastAPI API
                   |
          Authentication & ACL
                   |
                   v
             Document Access
                   |
                   v
          Hybrid Retrieval
           /             \
          v               v
    Dense Search       BM25 Search
          \               /
           \             /
             RRF Fusion
                 |
                 v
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
          Final Response
```

Document ingestion follows a separate pipeline:

```text
PDF Upload
    |
    v
PDF Extraction / OCR
    |
    v
Text Preprocessing
    |
    v
Document Chunking
    |
    v
Embedding Generation
    |
    v
PostgreSQL + pgvector
```

## Project Structure

```text
enterprise-rag-platform/
|
|-- backend/
|   |-- alembic/
|   |-- app/
|   |   |-- api/
|   |   |-- core/
|   |   |-- database/
|   |   |-- evaluation/
|   |   |-- ingestion/
|   |   |-- llm/
|   |   |-- retrieval/
|   |   |-- schemas/
|   |   |-- security/
|   |   |-- main.py
|   |
|   |-- evaluation_dataset.json
|   |-- alembic.ini
|
|-- .env.example
|-- .gitignore
|-- requirements.txt
|-- README.md
```

## Local Setup

### 1. Clone the repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd enterprise-rag-platform
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

Activate it on Windows:

```powershell
venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Copy `.env.example` to `.env` and provide your own:

- PostgreSQL connection strings.
- Groq API key.
- Secure JWT secret.

Never commit your actual `.env` file.

### 5. Prepare PostgreSQL

Create a PostgreSQL database and enable the pgvector extension:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

### 6. Install Tesseract OCR

Install Tesseract separately and ensure its executable is accessible to the application.

### 7. Apply database migrations

```bash
alembic -c backend/alembic.ini upgrade head
```

### 8. Start the application

From the project root:

```bash
uvicorn app.main:app --reload --app-dir backend
```

Open the interactive API documentation:

http://127.0.0.1:8000/docs

## Current Development Status

The platform currently includes document ingestion, hybrid retrieval, reranking, RAG answer generation, authentication, multi-tenancy, document access control, audit logging, storage cleanup and API rate limiting.

Development is ongoing, with additional API security hardening and production-readiness improvements planned.

## Disclaimer

This project is developed for educational, engineering and portfolio purposes. The evaluation dataset and benchmark are limited in size and should not be interpreted as production-wide performance guarantees.
