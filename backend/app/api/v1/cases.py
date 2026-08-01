from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.core.db import get_db
from app.models.case import Case as DBModelCase
from app.schemas.case import Case as SchemaCase, CaseCreate
from app.api.v1.dependencies import get_current_user, get_owned_case
from typing import List

router = APIRouter()

@router.post("/", response_model=SchemaCase, status_code=status.HTTP_201_CREATED)
def create_case(
    case_in: CaseCreate,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    db_case = DBModelCase(
        owner_id=current_user.id,
        name=case_in.name,
        description=case_in.description,
    )
    db.add(db_case)
    db.commit()
    db.refresh(db_case)
    return db_case

@router.get("/", response_model=List[SchemaCase])
def list_cases(
    skip: int = 0,
    limit: int = 100,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    cases = (
        db.query(DBModelCase)
        .filter(DBModelCase.owner_id == current_user.id)
        .offset(skip)
        .limit(limit)
        .all()
    )
    return cases

@router.get("/{case_id}", response_model=SchemaCase)
def get_case(case: DBModelCase = Depends(get_owned_case)):
    return case

@router.delete("/{case_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_case(
    case: DBModelCase = Depends(get_owned_case),
    db: Session = Depends(get_db)
):
    db.delete(case)
    db.commit()
    return None
