import os
import sys
from datetime import datetime

# Add the parent directory to Python path to import app modules correctly
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Force SQLite for self-contained local testing
os.environ["DATABASE_URL"] = "sqlite:///./test.db"

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.core.db import Base
from app.models.case import Case
from app.models.document import Document
from app.models.entity import ExtractedEntity
from app.services.ingestion import ingest_evidence_file

class FakeUploadFile:
    def __init__(self, filename, content):
        self.filename = filename
        self.content = content

    async def read(self):
        return self.content

def run_test():
    print("=== Pipeline Verification Test ===")
    
    # 1. Clean previous SQLite db if exists
    if os.path.exists("./test.db"):
        try:
            os.remove("./test.db")
        except Exception:
            pass
            
    # 2. Setup SQLite engine and tables
    engine = create_engine("sqlite:///./test.db")
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    
    print("Creating temporary test database tables...")
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    
    # 3. Create a test case
    print("Creating test case...")
    test_case = Case(name="Operation Shadow Test", description="Initial verification case for Module 1")
    db.add(test_case)
    db.commit()
    db.refresh(test_case)
    print(f"Created Case: ID={test_case.id}, Name='{test_case.name}'")
    
    # 4. Ingest sample_evidence.log
    sample_file_path = os.path.join(os.path.dirname(__file__), "sample_evidence.log")
    if not os.path.exists(sample_file_path):
        print(f"Error: Sample file not found at {sample_file_path}")
        sys.exit(1)
        
    print(f"Reading sample log from {sample_file_path}...")
    with open(sample_file_path, "rb") as f:
        log_content = f.read()
        
    # Mock FastAPI's UploadFile
    mock_upload = FakeUploadFile(filename="sample_evidence.log", content=log_content)
    
    print("Running ingestion & entity extraction...")
    try:
        db_doc, db_entities = ingest_evidence_file(
            db=db,
            case_id=test_case.id,
            upload_file=mock_upload,
            content=log_content
        )
        print(f"Ingested Document ID={db_doc.id}, Name={db_doc.filename}")
        print(f"Successfully extracted {len(db_entities)} indicators!")
    except Exception as e:
        print(f"Failed to ingest file: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
        
    # 5. Query and print findings
    print("\n=== Extracted Indicators Summary ===")
    print(f"{'TYPE':<15} | {'VALUE':<45} | {'TIMESTAMP':<20} | {'CONTEXT SNIPPET'}")
    print("-" * 110)
    
    entities = db.query(ExtractedEntity).filter(ExtractedEntity.document_id == db_doc.id).all()
    for ent in entities:
        ts_str = ent.timestamp.strftime('%Y-%m-%d %H:%M:%S') if ent.timestamp else "N/A"
        snippet = ent.context_snippet[:40] + ("..." if len(ent.context_snippet) > 40 else "")
        snippet_clean = snippet.replace('\n', ' ').strip()
        print(f"{ent.entity_type:<15} | {ent.entity_value:<45} | {ts_str:<20} | {snippet_clean}")
        
    db.close()
    engine.dispose() # Dispose connection pool to release file lock on Windows
    
    # Clean up storage folder created for the SQLite test if necessary
    print("\nCleanup: Removing test SQLite database file...")
    if os.path.exists("./test.db"):
        try:
            os.remove("./test.db")
            print("SQLite database file deleted.")
        except Exception as e:
            print(f"Could not delete database file: {e}")
            
    print("=== Test Completed Successfully! ===")

if __name__ == "__main__":
    run_test()
