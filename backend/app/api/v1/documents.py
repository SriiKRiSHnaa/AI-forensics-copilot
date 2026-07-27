from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.orm import Session
from app.core.db import get_db
from app.models.case import Case as DBModelCase
from app.models.document import Document as DBModelDocument
from app.schemas.document import Document as SchemaDocument
from app.services.ingestion import ingest_evidence_file
from typing import List

router = APIRouter()

@router.post("/{case_id}/documents", response_model=SchemaDocument, status_code=status.HTTP_201_CREATED)
async def upload_document(
    case_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    # Check if case exists
    case = db.query(DBModelCase).filter(DBModelCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
        
    # Read file content
    try:
        content = await file.read()
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Could not read upload file: {str(e)}")
        
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    # Ingest evidence file and run IOC extraction
    try:
        db_doc, _ = ingest_evidence_file(
            db=db,
            case_id=case_id,
            upload_file=file,
            content=content
        )
        return db_doc
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Error processing file ingestion: {str(e)}")

@router.get("/{case_id}/documents", response_model=List[SchemaDocument])
def list_documents(case_id: int, db: Session = Depends(get_db)):
    case = db.query(DBModelCase).filter(DBModelCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
        
    documents = db.query(DBModelDocument).filter(DBModelDocument.case_id == case_id).all()
    return documents

@router.delete("/{case_id}/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(case_id: int, document_id: int, db: Session = Depends(get_db)):
    case = db.query(DBModelCase).filter(DBModelCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    document = db.query(DBModelDocument).filter(DBModelDocument.id == document_id, DBModelDocument.case_id == case_id).first()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    db.delete(document)
    db.commit()
    return None
