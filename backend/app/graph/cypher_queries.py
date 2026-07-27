"""
Cypher query templates for Neo4j Graph Correlation Engine.
Constraint: All Cypher queries must remain inside backend/app/graph/.
"""

VALID_ENTITY_LABELS = {"IP", "Domain", "Hash", "Email", "Person", "Organization", "URL"}

def sanitize_label(entity_type: str) -> str:
    cleaned = entity_type.strip().capitalize() if entity_type else "Entity"
    if cleaned in VALID_ENTITY_LABELS:
        return cleaned
    # Map common variations
    mapping = {
        "Ip": "IP",
        "Domain": "Domain",
        "Hash": "Hash",
        "Email": "Email",
        "Person": "Person",
        "Organization": "Organization",
        "Org": "Organization",
        "Url": "URL"
    }
    return mapping.get(cleaned, "Entity")


# 1. Merge Case Node
MERGE_CASE_NODE = """
MERGE (c:Case {id: $case_id})
ON CREATE SET c.name = $name, c.value = $name, c.first_seen = $first_seen, c.case_ids = [$case_id]
ON MATCH SET c.name = $name, c.value = $name
RETURN c
"""


# 2. Merge Entity Node & Link to Case (APPEARED_IN)
def get_merge_entity_and_appeared_in_query(label: str) -> str:
    safe_label = sanitize_label(label)
    return f"""
    MERGE (e:{safe_label} {{value: $value}})
    ON CREATE SET 
        e.first_seen = $first_seen, 
        e.case_ids = [$case_id],
        e.type = $type
    ON MATCH SET 
        e.case_ids = CASE WHEN NOT $case_id IN coalesce(e.case_ids, []) THEN coalesce(e.case_ids, []) + [$case_id] ELSE e.case_ids END
    
    WITH e
    MATCH (c:Case {{id: $case_id}})
    MERGE (e)-[r:APPEARED_IN]->(c)
    ON CREATE SET r.first_seen = $first_seen
    """


# 3. Merge APPEARED_WITH Edge for Co-occurring Entities
MERGE_APPEARED_WITH_EDGE = """
MATCH (e1 {value: $val1}), (e2 {value: $val2})
WHERE e1 <> e2
MERGE (e1)-[r:APPEARED_WITH]-(e2)
ON CREATE SET 
    r.weight = 1, 
    r.case_ids = [$case_id],
    r.first_seen = $first_seen,
    r.snippet = $snippet
ON MATCH SET 
    r.weight = coalesce(r.weight, 1) + 1,
    r.case_ids = CASE WHEN NOT $case_id IN coalesce(r.case_ids, []) THEN coalesce(r.case_ids, []) + [$case_id] ELSE r.case_ids END
"""


# 4. GET /graph/case/{case_id}
QUERY_CASE_SUBGRAPH = """
MATCH (c:Case {id: $case_id})
OPTIONAL MATCH (e)-[r1:APPEARED_IN]->(c)
OPTIONAL MATCH (e1)-[r2:APPEARED_WITH]-(e2)
WHERE (e1)-[:APPEARED_IN]->(c) AND (e2)-[:APPEARED_IN]->(c)
RETURN c, collect(DISTINCT e) AS entities, collect(DISTINCT r1) AS appeared_in_edges, collect(DISTINCT r2) AS appeared_with_edges
"""


# 5. GET /graph/entity/{value}/correlate (Cross-case hidden connections)
QUERY_ENTITY_CORRELATION = """
MATCH (target {value: $value})
OPTIONAL MATCH (target)-[:APPEARED_IN]->(c:Case)
OPTIONAL MATCH (target)-[r_with:APPEARED_WITH]-(co:Entity)
OPTIONAL MATCH (co)-[:APPEARED_IN]->(co_case:Case)
RETURN target,
       collect(DISTINCT c) AS target_cases,
       collect(DISTINCT co) AS co_entities,
       collect(DISTINCT co_case) AS co_cases,
       collect(DISTINCT r_with) AS co_edges
"""


# 6. GET /graph/entity/{value}/neighbors (Immediate neighborhood)
QUERY_ENTITY_NEIGHBORS = """
MATCH (target {value: $value})
OPTIONAL MATCH (target)-[r]-(neighbor)
RETURN target, collect(DISTINCT neighbor) AS neighbors, collect(DISTINCT r) AS edges
"""
