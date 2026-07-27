from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.core.db import get_db
from app.models.case import Case as DBModelCase
from app.schemas.case import Case as SchemaCase, CaseCreate, CaseUpdate
from typing import List

router = APIRouter()

@router.post("/", response_model=SchemaCase, status_code=status.HTTP_201_CREATED)
def create_case(case_in: CaseCreate, db: Session = Depends(get_db)):
    db_case = DBModelCase(name=case_in.name, description=case_in.description)
    db.add(db_case)
    db.commit()
    db.refresh(db_case)
    return db_case

@router.get("/", response_model=List[SchemaCase])
def list_cases(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    cases = db.query(DBModelCase).offset(skip).limit(limit).all()
    return cases

@router.get("/{case_id}", response_model=SchemaCase)
def get_case(case_id: int, db: Session = Depends(get_db)):
    case = db.query(DBModelCase).filter(DBModelCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    return case

@router.delete("/{case_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_case(case_id: int, db: Session = Depends(get_db)):
    case = db.query(DBModelCase).filter(DBModelCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    db.delete(case)
    db.commit()
    return None
