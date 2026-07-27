from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.core.db import get_db
from app.models.case import Case as DBModelCase
from app.graph.sync import sync_case_to_graph
from app.graph.query_service import (
    get_case_subgraph,
    correlate_entity,
    get_entity_neighbors
)

router = APIRouter()

@router.post("/cases/{case_id}/sync-graph", status_code=status.HTTP_200_OK)
def sync_case_graph(case_id: int, db: Session = Depends(get_db)):
    """
    Manually triggers syncing ExtractedEntity rows from PostgreSQL to Neo4j graph database.
    Uses Cypher MERGE for idempotency.
    """
    case = db.query(DBModelCase).filter(DBModelCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
        
    try:
        result = sync_case_to_graph(db, case_id)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to sync case to Neo4j graph: {str(e)}")

@router.get("/graph/case/{case_id}")
def get_graph_by_case(case_id: int, db: Session = Depends(get_db)):
    """
    Returns the subgraph (nodes and edges JSON) associated with a given case ID.
    """
    case = db.query(DBModelCase).filter(DBModelCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    try:
        subgraph = get_case_subgraph(case_id)
        return subgraph
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to query graph for case {case_id}: {str(e)}")

@router.get("/graph/entity/{value}/correlate")
def correlate_entity_across_cases(value: str):
    """
    Core 'hidden connection' feature: Finds co-occurring entities and all connected cases
    across ALL cases in Neo4j.
    """
    try:
        correlation_data = correlate_entity(value)
        return correlation_data
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to perform entity correlation for '{value}': {str(e)}")

@router.get("/graph/entity/{value}/neighbors")
def get_immediate_neighbors(value: str):
    """
    Returns the immediate 1-hop neighborhood nodes and edges for an entity value.
    """
    try:
        neighbors_data = get_entity_neighbors(value)
        return neighbors_data
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to query neighbors for entity '{value}': {str(e)}")
