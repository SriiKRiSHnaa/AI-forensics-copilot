# AI-forensics-copilot

AI-forensics-copilot is a full-stack investigation platform designed to support security analysts and incident responders with evidence ingestion, entity extraction, graph correlation, and grounded case reporting.

## Project Overview

This repository contains a multi-service application:

- **Backend**: FastAPI service that ingests evidence files, extracts entities, enriches IOCs, maintains case records, and exposes investigation APIs.
- **Frontend**: React + Vite dashboard that displays cases, ingested evidence, graph correlations, and agent-driven analysis.
- **Infrastructure**: Docker Compose definitions for PostgreSQL, Neo4j, and Chroma vector storage.

## Key Capabilities

- Create and manage investigation cases.
- Upload evidence files and ingest them into the system.
- Extract entities and indicators from documents.
- Correlate evidence across cases using Neo4j graph relationships.
- Visualize relationships with an interactive graph view and node legend.
- Run automated agent analysis for threat intelligence and reporting.

## AI Investigation Agent

The platform includes an autonomous AI investigation agent designed to accelerate forensic workflows by combining evidence search, threat intelligence enrichment, document analysis, and graph correlation.

- The agent is triggered from the frontend and executed by the backend as a background investigation run.
- It orchestrates a sequence of tools including extracted entity search, IOC enrichment, Neo4j graph correlation, and semantic document retrieval.
- If a compatible Gemini/OpenAI key is configured, the agent uses function-call tooling to safely reason over evidence and choose the next investigative action.
- When no external model key is provided, the platform falls back to a local structured investigator loop that still performs entity lookups, threat intel checks, graph analysis, and report synthesis.
- Each agent run stores an ordered step history in the database, including reasoning, tool inputs, tool outputs, and a final grounded report.
- The generated report emphasizes evidence citations, reducing hallucinations by linking conclusions to data from documents, threat feeds, and cross-case graph connections.

## Architecture

- **FastAPI** backend with REST endpoints for cases, documents, entities, graph sync, and risk scoring.
- **PostgreSQL** for structured case, document, and extracted entity storage.
- **Neo4j** for graph-based relationship analysis and cross-case correlation.
- **Chroma** for vector embeddings and semantic search on document chunks.
- **React + Vite** frontend for an interactive investigation workspace.

## Repository Structure

- `backend/`
  - `app/` — FastAPI application source code
  - `requirements.txt` — backend Python dependencies
  - `main.py` — FastAPI application entrypoint
- `frontend/`
  - `src/` — React components and application logic
  - `package.json` — frontend dependencies and scripts
- `docker-compose.yml` — local infrastructure services
- `storage/` — sample evidence files for ingestion

## Local Development

### Backend

1. Navigate to `backend/`
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Start the backend service:
   ```bash
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```

### Frontend

1. Navigate to `frontend/`
2. Install dependencies:
   ```bash
   npm install
   ```
3. Start the frontend:
   ```bash
   npm run dev
   ```

### Infrastructure

Start the required infrastructure services with Docker Compose:

```bash
docker compose up -d
```

This will launch:

- PostgreSQL on `localhost:5432`
- Neo4j on `localhost:7474` and `localhost:7687`
- Chroma on `localhost:8001`

## API Endpoints

The backend exposes API routes under `/api/v1/` for:

- `cases` management
- document upload and listing
- entity retrieval
- graph correlation and sync
- risk scoring

## Contact

For implementation details, review the `backend/app` and `frontend/src` folders for service flow, API integration, and user interface behavior.
