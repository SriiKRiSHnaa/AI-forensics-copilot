import logging
from typing import Dict, Any, List
from sqlalchemy.orm import Session

from app.agent.tools import search_case_entities, enrich_ioc, correlate_across_cases

logger = logging.getLogger(__name__)

# Severity tier thresholds (0-100 scale)
SEVERITY_TIERS = [
    (75, "Critical"),
    (50, "High"),
    (25, "Medium"),
    (0, "Low"),
]

# Entity types worth checking for cross-case spread (skip Person/Organization —
# correlation there is expected and not inherently a risk signal)
CROSS_CASE_ELIGIBLE_TYPES = {"IP", "Domain", "Hash", "URL", "Email"}

MAX_AUTO_ENRICH = 20          # cap external API calls triggered by one score request
MAX_CROSS_CASE_CHECKS = 10    # cap graph lookups for cross-case bonus


def _severity_for(score: float) -> str:
    for threshold, label in SEVERITY_TIERS:
        if score >= threshold:
            return label
    return "Low"


def compute_case_risk_score(db: Session, case_id: int, auto_enrich: bool = True) -> Dict[str, Any]:
    """
    Aggregates threat intel reputation across all IOCs in a case into a single
    0-100 risk score, weighted toward confirmed-malicious indicators and
    boosted when high-risk indicators are shared with other cases.
    """
    entities = search_case_entities(db, case_id=case_id)

    scoreable_types = {"IP", "Domain", "Hash", "URL", "Email"}
    candidates = [e for e in entities if e.get("entity_type") in scoreable_types]

    # Deduplicate by (value, type) — the same IOC can appear in multiple
    # extraction rows/snippets within one case
    seen = set()
    unique_candidates = []
    for c in candidates:
        key = (c["entity_value"], c["entity_type"])
        if key not in seen:
            seen.add(key)
            unique_candidates.append(c)

    enriched_results: List[Dict[str, Any]] = []
    enrich_calls_made = 0

    # Look up cache first; only call enrich_ioc live for entities not yet cached,
    # capped so one risk-score request can't fire off unbounded external calls.
    from app.models.threat_intel import ThreatIntelCache

    for cand in unique_candidates:
        cached = db.query(ThreatIntelCache).filter(
            ThreatIntelCache.indicator == cand["entity_value"],
            ThreatIntelCache.entity_type == cand["entity_type"]
        ).first()

        if cached:
            enriched_results.append({
                "indicator": cached.indicator,
                "entity_type": cached.entity_type,
                "reputation_score": cached.reputation_score,
                "is_malicious": cached.is_malicious,
                "threat_category": cached.threat_category,
            })
        elif auto_enrich and enrich_calls_made < MAX_AUTO_ENRICH:
            try:
                res = enrich_ioc(db, indicator=cand["entity_value"], entity_type=cand["entity_type"])
                enriched_results.append(res)
                enrich_calls_made += 1
            except Exception as e:
                logger.warning(f"Auto-enrich failed for {cand['entity_value']}: {e}")

    total_candidates = len(unique_candidates)
    total_enriched = len(enriched_results)
    malicious_hits = [r for r in enriched_results if r.get("is_malicious")]

    if total_enriched == 0:
        return {
            "case_id": case_id,
            "risk_score": 0.0,
            "severity": "Low",
            "total_indicators": total_candidates,
            "total_enriched": 0,
            "malicious_count": 0,
            "cross_case_matches": [],
            "contributing_factors": [],
            "message": "No indicators available to score yet. Upload evidence or enrich IOCs first."
        }

    # Weighted base score: malicious indicators count double toward the average,
    # so a handful of confirmed threats outweigh a long tail of benign IOCs.
    weighted_sum = 0.0
    weight_total = 0.0
    for r in enriched_results:
        weight = 2.0 if r.get("is_malicious") else 1.0
        weighted_sum += r.get("reputation_score", 0.0) * weight
        weight_total += weight

    base_score = (weighted_sum / weight_total) if weight_total > 0 else 0.0

    # Cross-case bonus: malicious/high-reputation indicators shared with other
    # cases raise the score, since shared infrastructure across investigations
    # is itself a risk signal (this is the platform's core correlation value-add)
    cross_case_matches = []
    checks_made = 0
    high_risk_candidates = sorted(
        [r for r in enriched_results if r.get("is_malicious") or r.get("reputation_score", 0) >= 40],
        key=lambda r: r.get("reputation_score", 0),
        reverse=True
    )

    for r in high_risk_candidates:
        if checks_made >= MAX_CROSS_CASE_CHECKS:
            break
        if r.get("entity_type") not in CROSS_CASE_ELIGIBLE_TYPES:
            continue
        try:
            corr = correlate_across_cases(entity_value=r["indicator"])
            checks_made += 1
            other_cases = [cid for cid in corr.get("cases_involved", []) if cid != case_id]
            if other_cases:
                cross_case_matches.append({
                    "indicator": r["indicator"],
                    "entity_type": r["entity_type"],
                    "other_cases": other_cases
                })
        except Exception as e:
            logger.warning(f"Cross-case correlation check failed for {r['indicator']}: {e}")

    cross_case_bonus = min(30.0, len(cross_case_matches) * 10.0)

    final_score = min(100.0, round(base_score + cross_case_bonus, 1))

    # Contributing factors: top indicators driving the score, for transparency
    contributing = sorted(
        enriched_results,
        key=lambda r: r.get("reputation_score", 0),
        reverse=True
    )[:10]

    return {
        "case_id": case_id,
        "risk_score": final_score,
        "severity": _severity_for(final_score),
        "total_indicators": total_candidates,
        "total_enriched": total_enriched,
        "malicious_count": len(malicious_hits),
        "cross_case_bonus": cross_case_bonus,
        "cross_case_matches": cross_case_matches,
        "contributing_factors": contributing,
    }
