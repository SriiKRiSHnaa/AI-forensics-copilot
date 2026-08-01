import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware
from app.core.config import settings
from app.core.db import engine, Base
from app.api.v1 import cases, documents, entities, graph, agent, risk
from app.api.v1 import auth

from app.core.neo4j import check_neo4j_health, close_neo4j_driver

from sqlalchemy import inspect, text

# Create database tables on startup
# In production, we'd use Alembic migrations, but for simple prototyping
# auto-creating tables here ensures a seamless onboarding experience.
try:
    print("Creating database tables...")
    Base.metadata.create_all(bind=engine)
    with engine.begin() as conn:
        insp = inspect(conn)
        if 'cases' in insp.get_table_names():
            cols = [c['name'] for c in insp.get_columns('cases')]
            if 'owner_id' not in cols:
                print("Migrating cases table to add owner_id column...")
                res = conn.execute(text('SELECT id FROM users LIMIT 1')).fetchone()
                if not res:
                    conn.execute(text("INSERT INTO users (sub, email, name) VALUES ('admin@example.com', 'admin@example.com', 'Admin User')"))
                    res = conn.execute(text('SELECT id FROM users LIMIT 1')).fetchone()
                user_id = res[0]
                conn.execute(text(f'ALTER TABLE cases ADD COLUMN owner_id INTEGER REFERENCES users(id) ON DELETE CASCADE DEFAULT {user_id}'))
                conn.execute(text('ALTER TABLE cases ALTER COLUMN owner_id DROP DEFAULT'))
    print("Database tables created & migrated successfully!")
except Exception as e:
    print(f"Warning: Could not auto-create database tables (PostgreSQL might not be running yet): {e}")

app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json"
)

# Add SessionMiddleware for OAuth flows
app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SECRET_KEY", "dev-secret")
)

@app.on_event("shutdown")
def shutdown_event():
    close_neo4j_driver()

# Set up CORS middleware — configurable via CORS_ORIGINS env var (comma-separated)
_default_origins = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://localhost:5174,http://localhost:5175"
_cors_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", _default_origins).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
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
app.include_router(auth.router)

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
