# Deep Research Agent — FastAPI Multi-Agent Backend

An evidence-based, multi-source AI research backend built with **FastAPI**, **LangChain**, **Google Gemini**, **Tavily**, **aiohttp**, and **SQLAlchemy** (PostgreSQL / SQLite).

> **Scope note:** This upgrade focuses on the backend and AI research pipeline. Existing frontend files (`index.html`, `app.js`, `styles.css`) were preserved untouched.

---

## System Architecture

```text
POST /api/research
  │
  ▼
ResearchOrchestrator (async background task + SSE event stream)
  ├── 1. PlannerAgent           ──► Topic decomposition, dimensions, 3-5 targeted queries
  ├── 2. SearchService          ──► Multi-query Tavily discovery + URL/title deduplication
  ├── 3. SourceVerification     ──► Category classification, credibility & relevance ranking
  ├── 4. ScrapingService        ──► Concurrent aiohttp + BeautifulSoup extraction + sanitization
  ├── 5. EvidenceExtraction     ──► Structured EvidenceItems + bounded adaptive follow-up search
  ├── 6. WriterAgent            ──► Cited Markdown report ([1], [2]) + CitationService validation
  ├── 7. CriticAgent + Loop     ──► Structured 6-axis scoring + up to 2 revision rounds
  └── 8. EvaluationMetrics      ──► Retrieval, Research Quality, Report Quality, Engineering metrics
```

---

## Project Structure

```text
backend/
  app/
    main.py                     # FastAPI app, lifespan, CORS, exception handlers
    core/
      config.py                 # Pydantic Settings (.env)
      logging.py                # Structured JSON logging + secret redaction
      exceptions.py             # Centralized HTTP error handling
    schemas/                    # Pydantic request/response & domain models
    database/
      connection.py             # SQLAlchemy engine & session management
      models.py                 # ORM tables (jobs, queries, sources, evidence, reports, critic, eval)
      repositories/
        research_repo.py        # Persistence repository
    services/
      llm_service.py            # Gemini client, retry, structured output, token tracking
      search_service.py         # Multi-query Tavily + URL normalization & deduplication
      source_verification.py    # Source categorization, credibility & diversity ranking
      scraping_service.py       # Concurrent async scraper + prompt-injection sanitization
      evidence_extraction.py    # Structured Pydantic evidence extraction
      citation_service.py       # [n] citation mapping, References builder & validator
      research_orchestrator.py  # Background execution, SSE streaming, cancellation
    agents/
      planner.py                # Topic decomposition & gap-filling follow-up queries
      writer_agent.py           # Evidence-grounded report writer & revision mode
      critic_agent.py           # Structured critic & revision gate
    evaluation/
      metrics.py                # Precision@K, Recall@K, citation precision, engineering metrics
      dataset.py                # 20-case benchmark dataset
      runner.py                 # Benchmark evaluation runner
    api/routes/
      health.py                 # GET /api/health
      research.py               # POST /api/research, GET /api/research, /{id}, /{id}/stream, /{id}/cancel
      reports.py                # GET /api/research/{id}/report
      sources.py                # GET /api/research/{id}/sources
      evaluation.py             # GET /api/research/{id}/evaluation
  tests/
    test_unit_services.py
    test_api_integration.py
    test_e2e_pipeline.py
pipeline.py                     # CLI runner using the upgraded orchestrator
Dockerfile
docker-compose.yml              # FastAPI + PostgreSQL 16
requirements.txt
.env.example
```

---

## Setup & Running Locally

### 1. Configure Environment
Copy `.env.example` to `.env` and set your keys:
```env
GEMINI_API_KEY=...
TAVILY_API_KEY=...
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Run FastAPI Server
```bash
uvicorn backend.app.main:app --reload --port 8000
```
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
- Health check: `GET http://localhost:8000/api/health`

### 4. Run CLI Mode
```bash
python pipeline.py
```

### 5. Run with Docker (FastAPI + PostgreSQL)
```bash
docker compose up --build
```

---

## API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Database & API key readiness check |
| `POST` | `/api/research` | Queue a background research job (`202 Accepted`) |
| `GET` | `/api/research` | List recent research jobs |
| `GET` | `/api/research/{research_id}` | Job status, stage states, plan, counts |
| `GET` | `/api/research/{research_id}/stream` | Server-Sent Events (SSE) progress stream |
| `POST` | `/api/research/{research_id}/cancel` | Cancel a running job |
| `GET` | `/api/research/{research_id}/report` | Final Markdown report, references, critic & revisions |
| `GET` | `/api/research/{research_id}/sources` | Queries, verified sources, and extracted evidence |
| `GET` | `/api/research/{research_id}/evaluation` | Retrieval, quality, and engineering metrics |

---

## Running Tests

```bash
pytest backend/tests -v
```
