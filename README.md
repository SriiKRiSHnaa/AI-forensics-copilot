# AI-forensics-copilot

AI-forensics-copilot is a full-stack investigation platform for security analysts and incident responders. It combines evidence ingestion, entity extraction, graph-based correlation, risk scoring, and AI-assisted investigation workflows in a single workspace.

## Overview

This repository contains a multi-service application that supports the end-to-end investigation lifecycle:

- Backend: a FastAPI service for managing cases, ingesting evidence, extracting entities, correlating relationships, and generating investigation insights.
- Frontend: a React and Vite dashboard for case review, graph visualization, evidence browsing, and AI agent interaction.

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
- frontend/ - React application and UI components
  - src/ - frontend source files
  - package.json - frontend scripts and dependencies
- storage/ - sample evidence files for ingestion and testing

## Quick start

### Backend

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

## Deployment

The application is fully deployed and running in production:

### Live URLs
- **Frontend**: https://ai-forensics-copilot.vercel.app
- **Backend API**: https://ai-forensics-copilot.onrender.com
- **API Documentation**: https://ai-forensics-copilot.onrender.com/docs
- **Health Check**: https://ai-forensics-copilot.onrender.com/health

### Infrastructure

#### Frontend (Vercel)
- Deployed via Vercel (free tier)
- Auto-deploys from GitHub on push to main branch
- Environment variable: `VITE_BACKEND_URL=https://ai-forensics-copilot.onrender.com`

#### Backend (Render)
- Deployed via Render (free tier)
- Auto-deploys from GitHub on push to main branch
- Start command: `uvicorn app.main:app --host 0.0.0.0 --port 10000`
- Build command: `pip install -r requirements.txt`

#### Databases

**PostgreSQL** - Neon (free tier)
- Hosts cases, documents, entities, and user data
- Connection via `DATABASE_URL` environment variable

**Neo4j** - Neo4j Aura Free (free tier)
- Stores graph relationships for cross-case correlation
- Connection via `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD` environment variables

### Environment Variables (Production)

Set these in Render for the backend:
- `DATABASE_URL` - PostgreSQL connection string
- `NEO4J_URI` - Neo4j connection URI
- `NEO4J_USER` - Neo4j username
- `NEO4J_PASSWORD` - Neo4j password
- `SECRET_KEY` - JWT secret key
- `CORS_ORIGINS` - Comma-separated list of allowed origins
- `FRONTEND_URL` - Frontend URL for OAuth redirects
- `GOOGLE_CLIENT_ID` - Google OAuth client ID
- `GOOGLE_CLIENT_SECRET` - Google OAuth client secret
- `GITHUB_CLIENT_ID` - GitHub OAuth client ID
- `GITHUB_CLIENT_SECRET` - GitHub OAuth client secret
- `GEMINI_API_KEY` - (Optional) Gemini API key for AI features

### Deployment Steps

To deploy your own instance:

1. **Fork the repository** to your GitHub account
2. **Deploy Backend to Render**:
   - Create a new Web Service on Render
   - Connect your GitHub repository
   - Set root directory to `backend`
   - Configure environment variables
3. **Deploy Frontend to Vercel**:
   - Create a new project on Vercel
   - Connect your GitHub repository
   - Set root directory to `frontend`
   - Set `VITE_BACKEND_URL` environment variable
4. **Create Databases**:
   - PostgreSQL: https://neon.tech (free tier)
   - Neo4j: https://neo4j.com/cloud/aura-free (free tier)
5. **Configure OAuth** (optional):
   - Add redirect URIs to Google Cloud Console and GitHub OAuth settings
   - Use format: `https://your-backend-url.onrender.com/auth/{provider}/callback`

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