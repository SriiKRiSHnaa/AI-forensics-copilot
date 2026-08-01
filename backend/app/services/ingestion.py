import os
import logging
from typing import List, Tuple
from sqlalchemy.orm import Session
from fastapi import UploadFile
from app.core.config import settings
from app.models.document import Document
from app.models.entity import ExtractedEntity
from app.services.extractor import extract_entities_from_text
from app.graph.sync import sync_case_to_graph
from app.core.chroma import embed_document_chunks

logger = logging.getLogger(__name__)

def ingest_evidence_file(
    db: Session,
    case_id: int,
    upload_file: UploadFile,
    content: bytes,
    case_owner_id: int | None = None,
) -> Tuple[Document, List[ExtractedEntity]]:
    """
    Ingests an uploaded evidence file:
    1. Saves the file to the local storage directory (under storage/<owner_id>/<case_id>/<filename>).
    2. Parses and extracts IOCs/entities from its text.
    3. Saves document metadata and all extracted entities to PostgreSQL.
    4. Auto-syncs case entities and co-occurrences to Neo4j graph database.
    """
    # 1. Save the file to disk
    storage_parts = [settings.STORAGE_DIR]
    if case_owner_id is not None:
        storage_parts.append(str(case_owner_id))
    storage_parts.append(str(case_id))
    case_storage_dir = os.path.join(*storage_parts)
    os.makedirs(case_storage_dir, exist_ok=True)
    
    file_path = os.path.join(case_storage_dir, upload_file.filename)
    with open(file_path, "wb") as f:
        f.write(content)
        
    # Determine basic file type from extension
    _, ext = os.path.splitext(upload_file.filename)
    file_type = ext.lstrip('.').lower() if ext else "unknown"
    
    # 2. Create Document record in DB
    db_doc = Document(
        case_id=case_id,
        filename=upload_file.filename,
        file_path=file_path,
        file_type=file_type,
        file_size=len(content)
    )
    db.add(db_doc)
    db.commit()
    db.refresh(db_doc)
    
    # 3. Read content as text and run extraction
    # Support basic UTF-8 decoding with fallback to ignore/replace decoding errors
    try:
        text_content = content.decode("utf-8", errors="replace")
    except Exception:
        text_content = content.decode("latin-1", errors="replace")
        
    extracted_data = extract_entities_from_text(text_content)
    
    # 4. Save extracted entities in PostgreSQL
    db_entities = []
    for item in extracted_data:
        db_entity = ExtractedEntity(
            document_id=db_doc.id,
            entity_type=item["entity_type"],
            entity_value=item["entity_value"],
            context_snippet=item["context_snippet"],
            timestamp=item["timestamp"]
        )
        db.add(db_entity)
        db_entities.append(db_entity)
        
    db.commit()
    
    # Refresh entities to load their IDs
    for ent in db_entities:
        db.refresh(ent)

    # 5. Auto-embed document chunks into Chroma Vector DB
    try:
        embed_document_chunks(case_id, db_doc.id, db_doc.filename, text_content)
    except Exception as e:
        logger.warning(f"Could not embed document {db_doc.id} into Chroma: {e}")

    # 6. Auto-sync case to Neo4j Graph Correlation Engine
    try:
        sync_case_to_graph(db, case_id)
    except Exception as e:
        logger.warning(f"Could not auto-sync case {case_id} to Neo4j: {e}")
        
    return db_doc, db_entities
