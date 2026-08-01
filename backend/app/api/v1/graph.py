from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.core.db import get_db
from app.graph.sync import sync_case_to_graph
from app.graph.query_service import (
    get_case_subgraph,
    correlate_entity,
    get_entity_neighbors
)
from app.api.v1.dependencies import get_current_user, get_owned_case
from app.models.case import Case as DBModelCase

router = APIRouter()

@router.post("/cases/{case_id}/sync-graph", status_code=status.HTTP_200_OK)
def sync_case_graph(case=Depends(get_owned_case)):
    """
    Manually triggers syncing ExtractedEntity rows from PostgreSQL to Neo4j graph database.
    Uses Cypher MERGE for idempotency.
    """
    try:
        result = sync_case_to_graph(case_id=case.id)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to sync case to Neo4j graph: {str(e)}")

@router.get("/graph/case/{case_id}")
def get_graph_by_case(case=Depends(get_owned_case), current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    """
    Returns the subgraph (nodes and edges JSON) associated with a given case ID.
    """
    try:
        owned_case_ids = {
            case_id for (case_id,) in db.query(DBModelCase.id).filter(DBModelCase.owner_id == current_user.id).all()
        }
        subgraph = get_case_subgraph(case.id, owned_case_ids=owned_case_ids)
        return subgraph
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to query graph for case {case.id}: {str(e)}")

@router.get("/graph/entity/{value}/correlate")
def correlate_entity_across_cases(value: str, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    """
    Core 'hidden connection' feature: Finds co-occurring entities and all connected cases
    across ALL cases in Neo4j.
    """
    try:
        owned_case_ids = {
            case_id for (case_id,) in db.query(DBModelCase.id).filter(DBModelCase.owner_id == current_user.id).all()
        }
        correlation_data = correlate_entity(value, owned_case_ids=owned_case_ids)
        return correlation_data
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to perform entity correlation for '{value}': {str(e)}")

@router.get("/graph/entity/{value}/neighbors")
def get_immediate_neighbors(value: str, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    """
    Returns the immediate 1-hop neighborhood nodes and edges for an entity value.
    """
    try:
        owned_case_ids = {
            case_id for (case_id,) in db.query(DBModelCase.id).filter(DBModelCase.owner_id == current_user.id).all()
        }
        neighbors_data = get_entity_neighbors(value, owned_case_ids=owned_case_ids)
        return neighbors_data
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to query neighbors for entity '{value}': {str(e)}")
