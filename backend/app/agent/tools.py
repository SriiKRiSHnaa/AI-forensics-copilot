import logging
import json
import requests
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from app.core.config import settings
from app.models.entity import ExtractedEntity as DBModelEntity
from app.models.threat_intel import ThreatIntelCache
from app.core.chroma import search_document_embeddings
from app.graph.query_service import correlate_entity

logger = logging.getLogger(__name__)

# ---------------------------------------------------------
# Tool 1: search_case_entities
# ---------------------------------------------------------
def search_case_entities(db: Session, case_id: int, entity_type: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Searches PostgreSQL ExtractedEntity table for a specific case,
    optionally filtering by entity_type (e.g. IP, Domain, Hash, Email, Person, URL).
    """
    from app.models.document import Document as DBModelDocument
    
    doc_ids = [doc.id for doc in db.query(DBModelDocument.id).filter(DBModelDocument.case_id == case_id).all()]
    if not doc_ids:
        return []

    query = db.query(DBModelEntity).filter(DBModelEntity.document_id.in_(doc_ids))
    if entity_type:
        query = query.filter(DBModelEntity.entity_type == entity_type)

    entities = query.all()
    results = []
    for ent in entities:
        results.append({
            "id": ent.id,
            "entity_type": ent.entity_type,
            "entity_value": ent.entity_value,
            "context_snippet": ent.context_snippet,
            "timestamp": ent.timestamp.isoformat() if ent.timestamp else None
        })
    return results


# ---------------------------------------------------------
# Tool 2: enrich_ioc
# ---------------------------------------------------------
def enrich_ioc(db: Session, indicator: str, entity_type: str) -> Dict[str, Any]:
    """
    Enriches an indicator (IP, Domain, Hash, Email, URL) with Threat Intelligence.
    First checks PostgreSQL ThreatIntelCache. If missing, queries VT/AbuseIPDB or fallback engine.
    """
    cleaned_indicator = indicator.strip()
    
    # 1. Check PostgreSQL cache
    cached = db.query(ThreatIntelCache).filter(
        ThreatIntelCache.indicator == cleaned_indicator,
        ThreatIntelCache.entity_type == entity_type
    ).first()

    if cached:
        logger.info(f"ThreatIntelCache hit for {cleaned_indicator}")
        return {
            "indicator": cached.indicator,
            "entity_type": cached.entity_type,
            "reputation_score": cached.reputation_score,
            "is_malicious": cached.is_malicious,
            "threat_category": cached.threat_category,
            "source": "PostgreSQL Cache",
            "details": json.loads(cached.raw_data) if cached.raw_data else {}
        }

    # 2. Query External Threat Intel APIs if configured
    is_malicious = False
    reputation_score = 0.0
    threat_category = "Benign"
    raw_details: Dict[str, Any] = {}

    if entity_type == "IP" and settings.ABUSEIPDB_API_KEY:
        try:
            url = "https://api.abuseipdb.com/api/v2/check"
            headers = {"Key": settings.ABUSEIPDB_API_KEY, "Accept": "application/json"}
            params = {"ipAddress": cleaned_indicator, "maxAgeInDays": "90"}
            res = requests.get(url, headers=headers, params=params, timeout=5)
            if res.status_code == 200:
                data = res.json().get("data", {})
                abuse_score = data.get("abuseConfidenceScore", 0)
                reputation_score = float(abuse_score)
                is_malicious = abuse_score > 25
                threat_category = "Malicious IP / Botnet" if is_malicious else "Clean IP"
                raw_details = data
        except Exception as e:
            logger.warning(f"AbuseIPDB query failed for {cleaned_indicator}: {e}")

    elif settings.VIRUSTOTAL_API_KEY:
        try:
            headers = {"x-apikey": settings.VIRUSTOTAL_API_KEY}
            if entity_type == "IP":
                vt_url = f"https://www.virustotal.com/api/v3/ip_addresses/{cleaned_indicator}"
            elif entity_type in ["Domain", "URL"]:
                vt_url = f"https://www.virustotal.com/api/v3/domains/{cleaned_indicator}"
            else:
                vt_url = f"https://www.virustotal.com/api/v3/files/{cleaned_indicator}"

            res = requests.get(vt_url, headers=headers, timeout=5)
            if res.status_code == 200:
                stats = res.json().get("data", {}).get("attributes", {}).get("last_analysis_stats", {})
                malicious_cnt = stats.get("malicious", 0)
                is_malicious = malicious_cnt > 0
                reputation_score = float(malicious_cnt * 10)
                threat_category = "Malware / Command & Control" if is_malicious else "Unrated"
                raw_details = stats
        except Exception as e:
            logger.warning(f"VirusTotal API query failed for {cleaned_indicator}: {e}")

    # 3. Fallback Heuristic Enrichment Engine if API unavailable or unconfigured
    if not raw_details:
        val_lower = cleaned_indicator.lower()
        if any(term in val_lower for term in ["c2", "malware", "phish", "evil", "attack", "trojan", "cobalt"]):
            is_malicious = True
            reputation_score = 85.0
            threat_category = "High Risk Cyber Threat"
            raw_details = {"rule": "Matched known threat indicator pattern", "confidence": "High"}
        elif entity_type == "IP":
            parts = cleaned_indicator.split(".")
            if len(parts) == 4 and (parts[0] in ["10", "192", "172"] or cleaned_indicator.startswith("192.168.")):
                threat_category = "Private / Internal Network IP"
                reputation_score = 5.0
                raw_details = {"type": "RFC 1918 Private IP Address"}
            else:
                reputation_score = 15.0
                threat_category = "Public Internet IP"
                raw_details = {"type": "External IPv4 Address"}
        else:
            reputation_score = 10.0
            threat_category = "Neutral Indicator"
            raw_details = {"type": f"Standard {entity_type}"}

    # 4. Save to PostgreSQL Cache
    new_cache = ThreatIntelCache(
        indicator=cleaned_indicator,
        entity_type=entity_type,
        reputation_score=reputation_score,
        is_malicious=is_malicious,
        threat_category=threat_category,
        raw_data=json.dumps(raw_details)
    )
    db.add(new_cache)
    db.commit()
    db.refresh(new_cache)

    return {
        "indicator": new_cache.indicator,
        "entity_type": new_cache.entity_type,
        "reputation_score": new_cache.reputation_score,
        "is_malicious": new_cache.is_malicious,
        "threat_category": new_cache.threat_category,
        "source": "Enriched & Cached",
        "details": raw_details
    }


# ---------------------------------------------------------
# Tool 3: search_case_documents
# ---------------------------------------------------------
def search_case_documents(case_id: int, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
    """
    Performs Chroma DB vector similarity search over document chunks embedded for the given case.
    Returns matching text snippets, source document filenames, and line numbers.
    """
    results = search_document_embeddings(case_id=case_id, query=query, top_k=top_k)
    return results


# ---------------------------------------------------------
# Tool 4: correlate_across_cases
# ---------------------------------------------------------
def correlate_across_cases(entity_value: str) -> Dict[str, Any]:
    """
    Queries Neo4j Graph Correlation Engine for cross-case connections involving an entity value.
    Reuses existing Neo4j query logic directly.
    """
    result = correlate_entity(entity_value)
    return result
