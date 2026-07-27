from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.core.db import get_db
from app.models.case import Case as DBModelCase
from app.models.document import Document as DBModelDocument
from app.models.entity import ExtractedEntity as DBModelEntity
from app.schemas.entity import ExtractedEntity as SchemaEntity
from typing import List, Optional

router = APIRouter()

@router.get("/{case_id}/entities", response_model=List[SchemaEntity])
def query_extracted_entities(
    case_id: int,
    entity_type: Optional[str] = Query(None, description="Filter by entity type (e.g. IP, Domain, Hash, Email, Person, URL)"),
    db: Session = Depends(get_db)
):
    # Check if case exists
    case = db.query(DBModelCase).filter(DBModelCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
        
    # Get all document IDs associated with this case
    doc_ids = [doc.id for doc in db.query(DBModelDocument.id).filter(DBModelDocument.case_id == case_id).all()]
    if not doc_ids:
        return []
        
    # Query entities belonging to those documents
    query = db.query(DBModelEntity).filter(DBModelEntity.document_id.in_(doc_ids))
    
    if entity_type:
        query = query.filter(DBModelEntity.entity_type == entity_type)
        
    return query.all()
