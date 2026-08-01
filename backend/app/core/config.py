import os
from dotenv import load_dotenv

# Load environment variables from .env file before any other configuration is read
load_dotenv()

from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    PROJECT_NAME: str = "AI-Powered Cyber Crime Investigation Platform"
    API_V1_STR: str = "/api/v1"
    
    # Database Configurations
    DATABASE_URL: str = "postgresql://forensics_user:forensics_password@localhost:5432/forensics_db"
    
    # Neo4j Configurations
    NEO4J_URI: str = "bolt://localhost:7687"
    NEO4J_USER: str = "neo4j"
    NEO4J_PASSWORD: str = "forensics_password"
    
    # Chroma DB Configurations
    CHROMA_HOST: str = "localhost"
    CHROMA_PORT: int = 8001
    
    # Storage
    STORAGE_DIR: str = "storage"
    
    # NLP
    SPACY_MODEL: str = "en_core_web_sm"

    # Agent & LLM Configurations (Gemini - free tier, via OpenAI-compatible endpoint)
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"

    # Threat Intel Configurations
    VIRUSTOTAL_API_KEY: str = ""
    ABUSEIPDB_API_KEY: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()

# Ensure storage directory exists
os.makedirs(settings.STORAGE_DIR, exist_ok=True)
