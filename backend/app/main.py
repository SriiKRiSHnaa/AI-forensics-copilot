from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.core.db import engine, Base
from app.api.v1 import cases, documents, entities, graph, agent, risk

from app.core.neo4j import check_neo4j_health, close_neo4j_driver

# Create database tables on startup
# In production, we'd use Alembic migrations, but for simple prototyping
# auto-creating tables here ensures a seamless onboarding experience.
try:
    print("Creating database tables...")
    Base.metadata.create_all(bind=engine)
    print("Database tables created successfully!")
except Exception as e:
    print(f"Warning: Could not auto-create database tables (PostgreSQL might not be running yet): {e}")

app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json"
)

@app.on_event("shutdown")
def shutdown_event():
    close_neo4j_driver()

# Set up CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://localhost:5174",
        "http://localhost:5175",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include Routers
app.include_router(cases.router, prefix=f"{settings.API_V1_STR}/cases", tags=["Cases"])
app.include_router(documents.router, prefix=f"{settings.API_V1_STR}/cases", tags=["Documents"])
app.include_router(entities.router, prefix=f"{settings.API_V1_STR}/cases", tags=["Entities"])
app.include_router(graph.router, prefix=settings.API_V1_STR, tags=["Graph Correlation Engine"])
app.include_router(agent.router, prefix=settings.API_V1_STR, tags=["Investigation Agent"])
app.include_router(risk.router, prefix=settings.API_V1_STR, tags=["Risk Scoring"])

@app.get("/")
def read_root():
    return {
        "status": "online",
        "message": "AI-Powered Cyber Crime Investigation & Threat Intelligence Platform API",
        "docs_url": "/docs"
    }

@app.get("/health")
def health_check():
    neo4j_status = "healthy" if check_neo4j_health() else "unhealthy"
    return {
        "status": "healthy",
        "postgres": "ready",
        "neo4j": neo4j_status
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
