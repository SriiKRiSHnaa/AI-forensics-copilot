import logging
from typing import Dict, Any, List, Set, Tuple
from datetime import datetime
from sqlalchemy.orm import Session
from app.models.case import Case as DBModelCase
from app.models.document import Document as DBModelDocument
from app.models.entity import ExtractedEntity as DBModelEntity
from app.core.neo4j import get_neo4j_driver
from app.graph.cypher_queries import (
    MERGE_CASE_NODE,
    get_merge_entity_and_appeared_in_query,
    MERGE_APPEARED_WITH_EDGE,
    sanitize_label
)

logger = logging.getLogger(__name__)

def sync_case_to_graph(db: Session, case_id: int) -> Dict[str, Any]:
    """
    Reads ExtractedEntity rows for a case from PostgreSQL and merges them 
    into Neo4j as nodes and edges using Cypher MERGE for idempotency.
    """
    case = db.query(DBModelCase).filter(DBModelCase.id == case_id).first()
    if not case:
        raise ValueError(f"Case with ID {case_id} not found in database.")

    # Get documents for this case
    doc_ids = [doc.id for doc in db.query(DBModelDocument.id).filter(DBModelDocument.case_id == case_id).all()]
    entities: List[DBModelEntity] = []
    if doc_ids:
        entities = db.query(DBModelEntity).filter(DBModelEntity.document_id.in_(doc_ids)).all()

    driver = get_neo4j_driver()
    now_iso = datetime.utcnow().isoformat()
    case_first_seen = case.created_at.isoformat() if case.created_at else now_iso

    synced_entities_count = 0
    co_occurrence_count = 0

    with driver.session() as session:
        # 1. Merge Case Node
        session.run(
            MERGE_CASE_NODE,
            case_id=case.id,
            name=case.name,
            first_seen=case_first_seen
        )

        # 2. Merge Entity Nodes & APPEARED_IN relationships
        seen_values: Set[str] = set()
        
        # Structure to track entities grouped by (document_id, snippet) for co-occurrence
        snippet_entity_map: Dict[Tuple[int, str], Set[str]] = {}

        for ent in entities:
            val = ent.entity_value.strip()
            if not val:
                continue

            entity_label = sanitize_label(ent.entity_type)
            ent_timestamp = ent.timestamp.isoformat() if ent.timestamp else (ent.created_at.isoformat() if ent.created_at else now_iso)

            # Execute Merge for entity node & APPEARED_IN edge
            query = get_merge_entity_and_appeared_in_query(entity_label)
            session.run(
                query,
                value=val,
                type=entity_label,
                first_seen=ent_timestamp,
                case_id=case.id
            )

            if val not in seen_values:
                seen_values.add(val)
                synced_entities_count += 1

            # Map for co-occurrence calculations
            if ent.context_snippet:
                key = (ent.document_id, ent.context_snippet.strip())
                if key not in snippet_entity_map:
                    snippet_entity_map[key] = set()
                snippet_entity_map[key].add(val)

        # 3. Create APPEARED_WITH relationships between entities co-occurring in the same document / snippet
        appeared_with_pairs: Set[Tuple[str, str, str]] = set() # (val1, val2, snippet)

        for (doc_id, snippet), val_set in snippet_entity_map.items():
            vals = sorted(list(val_set))
            for i in range(len(vals)):
                for j in range(i + 1, len(vals)):
                    appeared_with_pairs.add((vals[i], vals[j], snippet))

        for val1, val2, snippet in appeared_with_pairs:
            session.run(
                MERGE_APPEARED_WITH_EDGE,
                val1=val1,
                val2=val2,
                case_id=case.id,
                first_seen=now_iso,
                snippet=snippet
            )
            co_occurrence_count += 1

    logger.info(f"Synced case {case_id} to Neo4j: {synced_entities_count} entity nodes, {co_occurrence_count} co-occurrence edges.")
    
    return {
        "status": "success",
        "case_id": case_id,
        "case_name": case.name,
        "nodes_synced": synced_entities_count + 1, # +1 for case node
        "edges_synced": len(seen_values) + co_occurrence_count
    }
