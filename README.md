# AI-forensics-copilot

AI-forensics-copilot is a full-stack investigation platform for security analysts and incident responders. It combines evidence ingestion, entity extraction, graph-based correlation, risk scoring, and AI-assisted investigation workflows in a single workspace.

## Overview

This repository contains a multi-service application that supports the end-to-end investigation lifecycle:

- Backend: a FastAPI service for managing cases, ingesting evidence, extracting entities, correlating relationships, and generating investigation insights.
- Frontend: a React and Vite dashboard for case review, graph visualization, evidence browsing, and AI agent interaction.
- Infrastructure: Docker Compose services for PostgreSQL, Neo4j, Chroma, the backend API, and the frontend UI.

## Key capabilities

- Create and manage investigation cases.
- Upload evidence files and ingest them into the platform.
- Extract entities and indicators from documents.
- Correlate evidence across cases using Neo4j graph relationships.
- Visualize connections through an interactive graph view.
- Assess case severity with risk scoring and inline indicators.
- Trigger AI-driven investigation runs that synthesize findings from evidence, graph data, and threat intelligence context.

## Architecture

The application is organized around a modular service stack:

- FastAPI backend with REST endpoints for cases, documents, entities, graph operations, and risk analysis.
- PostgreSQL for structured storage of cases, documents, and extracted entities.
- Neo4j for graph-based relationship analysis and cross-case correlation.
- Chroma for semantic retrieval and document search.
- React + Vite frontend for an interactive investigation workspace.

## Repository structure

- backend/ - FastAPI application code and dependencies
  - app/ - backend source modules
  - requirements.txt - Python dependencies
  - Dockerfile - backend container definition
- frontend/ - React application and UI components
  - src/ - frontend source files
  - package.json - frontend scripts and dependencies
  - Dockerfile - frontend container definition
- docker-compose.yml - local orchestration for all services
- storage/ - sample evidence files for ingestion and testing

## Quick start

### Option 1: Run with Docker Compose

From the repository root, start the full stack:

```bash
docker compose up -d
```

This launches:

- PostgreSQL on localhost:5432
- Neo4j on localhost:7474 and localhost:7687
- Chroma on localhost:8001
- Backend API on localhost:8000
- Frontend UI on localhost:80

### Option 2: Run services locally

#### Backend

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

#### Frontend

```bash
cd frontend
npm install
npm run dev
```

## API surface

The backend exposes REST endpoints under /api/v1/ for:

- case management
- document upload and listing
- entity retrieval
- graph correlation and sync
- risk scoring
- AI investigation workflow execution

## Notes

For implementation details, review the backend application modules in [backend/app](backend/app) and the frontend components in [frontend/src](frontend/src).