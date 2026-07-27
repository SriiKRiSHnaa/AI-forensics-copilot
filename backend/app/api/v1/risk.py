from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.db import get_db
from app.models.case import Case as DBModelCase
from app.services.risk_scoring import compute_case_risk_score

router = APIRouter()


@router.get("/cases/{case_id}/risk-score")
def get_case_risk_score(case_id: int, auto_enrich: bool = True, db: Session = Depends(get_db)):
    """
    Computes an aggregate risk score (0-100) for a case based on threat intel
    reputation of its extracted IOCs, weighted toward confirmed-malicious
    indicators and boosted when high-risk indicators are shared with other cases.

    auto_enrich (default True): enriches up to 20 not-yet-cached indicators
    live via VirusTotal/AbuseIPDB before scoring. Set to false to score only
    against already-cached threat intel (faster, no external API calls).
    """
    case = db.query(DBModelCase).filter(DBModelCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    return compute_case_risk_score(db, case_id=case_id, auto_enrich=auto_enrich)
