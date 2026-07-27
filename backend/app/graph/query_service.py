import logging
from typing import Dict, Any, List, Set
from app.core.neo4j import get_neo4j_driver
from app.graph.cypher_queries import (
    QUERY_CASE_SUBGRAPH,
    QUERY_ENTITY_CORRELATION,
    QUERY_ENTITY_NEIGHBORS
)

logger = logging.getLogger(__name__)

def node_to_dict(node) -> Dict[str, Any]:
    if node is None:
        return {}
    props = dict(node.items())
    labels = list(node.labels)
    primary_label = labels[0] if labels else "Entity"
    
    # Ensure ID string for react-force-graph
    val = props.get("value") or props.get("name") or str(props.get("id"))
    node_id = f"{primary_label}_{val}" if val else f"node_{node.element_id}"
    
    return {
        "id": node_id,
        "label": primary_label,
        "type": primary_label,
        "value": val,
        "properties": props,
        "case_ids": props.get("case_ids", []),
        "first_seen": props.get("first_seen")
    }

def rel_to_dict(rel, source_node, target_node) -> Dict[str, Any]:
    if rel is None:
        return {}
    props = dict(rel.items())
    source_val = source_node.get("value") or source_node.get("name") or str(source_node.get("id"))
    target_val = target_node.get("value") or target_node.get("name") or str(target_node.get("id"))
    
    source_label = list(source_node.labels)[0] if source_node.labels else "Entity"
    target_label = list(target_node.labels)[0] if target_node.labels else "Entity"
    
    source_id = f"{source_label}_{source_val}"
    target_id = f"{target_label}_{target_val}"
    
    return {
        "id": f"rel_{rel.element_id}",
        "source": source_id,
        "target": target_id,
        "type": rel.type,
        "properties": props,
        "weight": props.get("weight", 1),
        "case_ids": props.get("case_ids", [])
    }


def get_case_subgraph(case_id: int) -> Dict[str, Any]:
    """
    Returns the subgraph for a specific case (Case node, Entity nodes, and connecting edges).
    """
    driver = get_neo4j_driver()
    nodes_dict: Dict[str, Dict[str, Any]] = {}
    edges_list: List[Dict[str, Any]] = []
    seen_edge_ids: Set[str] = set()

    with driver.session() as session:
        result = session.run(QUERY_CASE_SUBGRAPH, case_id=case_id)
        record = result.single()

        if record and record["c"]:
            case_node = record["c"]
            c_dict = node_to_dict(case_node)
            nodes_dict[c_dict["id"]] = c_dict

            entities = record["entities"] or []
            for ent in entities:
                if ent:
                    e_dict = node_to_dict(ent)
                    nodes_dict[e_dict["id"]] = e_dict

            appeared_in_edges = record["appeared_in_edges"] or []
            for rel in appeared_in_edges:
                if rel:
                    # Find start node (entity) and end node (case)
                    # Node references in session
                    rel_dict = rel_to_dict(rel, rel.start_node, rel.end_node)
                    if rel_dict and rel_dict["id"] not in seen_edge_ids:
                        seen_edge_ids.add(rel_dict["id"])
                        edges_list.append(rel_dict)

            appeared_with_edges = record["appeared_with_edges"] or []
            for rel in appeared_with_edges:
                if rel:
                    rel_dict = rel_to_dict(rel, rel.start_node, rel.end_node)
                    if rel_dict and rel_dict["id"] not in seen_edge_ids:
                        seen_edge_ids.add(rel_dict["id"])
                        edges_list.append(rel_dict)

    return {
        "case_id": case_id,
        "nodes": list(nodes_dict.values()),
        "edges": edges_list
    }


def correlate_entity(value: str) -> Dict[str, Any]:
    """
    Core hidden connection query across ALL cases:
    Returns the target entity, all cases it appears in, all co-occurring entities,
    and all connected cases across the entire repository.
    """
    driver = get_neo4j_driver()
    nodes_dict: Dict[str, Dict[str, Any]] = {}
    edges_list: List[Dict[str, Any]] = []
    seen_edge_ids: Set[str] = set()
    connected_case_ids: Set[int] = set()

    with driver.session() as session:
        result = session.run(QUERY_ENTITY_CORRELATION, value=value)
        record = result.single()

        if record and record["target"]:
            target_node = record["target"]
            t_dict = node_to_dict(target_node)
            t_dict["is_target"] = True
            nodes_dict[t_dict["id"]] = t_dict

            # Target Cases
            target_cases = record["target_cases"] or []
            for c in target_cases:
                if c:
                    c_dict = node_to_dict(c)
                    nodes_dict[c_dict["id"]] = c_dict
                    if "id" in c_dict["properties"]:
                        connected_case_ids.add(c_dict["properties"]["id"])
                    
                    # Create edge target -> case
                    edge_id = f"appeared_in_{t_dict['id']}_{c_dict['id']}"
                    if edge_id not in seen_edge_ids:
                        seen_edge_ids.add(edge_id)
                        edges_list.append({
                            "id": edge_id,
                            "source": t_dict["id"],
                            "target": c_dict["id"],
                            "type": "APPEARED_IN",
                            "weight": 1
                        })

            # Co-occurring entities
            co_entities = record["co_entities"] or []
            for co in co_entities:
                if co:
                    co_dict = node_to_dict(co)
                    # Highlight if entity crosses multiple cases
                    if len(co_dict.get("case_ids", [])) > 1:
                        co_dict["is_cross_case"] = True
                    nodes_dict[co_dict["id"]] = co_dict

            # Co cases
            co_cases = record["co_cases"] or []
            for cc in co_cases:
                if cc:
                    cc_dict = node_to_dict(cc)
                    nodes_dict[cc_dict["id"]] = cc_dict
                    if "id" in cc_dict["properties"]:
                        connected_case_ids.add(cc_dict["properties"]["id"])

            # Co edges (APPEARED_WITH)
            co_edges = record["co_edges"] or []
            for rel in co_edges:
                if rel:
                    rel_dict = rel_to_dict(rel, rel.start_node, rel.end_node)
                    if rel_dict and rel_dict["id"] not in seen_edge_ids:
                        seen_edge_ids.add(rel_dict["id"])
                        edges_list.append(rel_dict)

            # Connect co_entities to their cases
            for co in co_entities:
                if co:
                    co_dict = node_to_dict(co)
                    for c_id in co_dict.get("case_ids", []):
                        case_node_id = f"Case_{c_id}"
                        if case_node_id in nodes_dict:
                            edge_id = f"appeared_in_{co_dict['id']}_{case_node_id}"
                            if edge_id not in seen_edge_ids:
                                seen_edge_ids.add(edge_id)
                                edges_list.append({
                                    "id": edge_id,
                                    "source": co_dict["id"],
                                    "target": case_node_id,
                                    "type": "APPEARED_IN",
                                    "weight": 1
                                })

    return {
        "target_value": value,
        "cases_involved": list(connected_case_ids),
        "nodes": list(nodes_dict.values()),
        "edges": edges_list
    }


def get_entity_neighbors(value: str) -> Dict[str, Any]:
    """
    Returns immediate 1-hop neighborhood of a given entity node value.
    """
    driver = get_neo4j_driver()
    nodes_dict: Dict[str, Dict[str, Any]] = {}
    edges_list: List[Dict[str, Any]] = []
    seen_edge_ids: Set[str] = set()

    with driver.session() as session:
        result = session.run(QUERY_ENTITY_NEIGHBORS, value=value)
        record = result.single()

        if record and record["target"]:
            target_node = record["target"]
            t_dict = node_to_dict(target_node)
            t_dict["is_target"] = True
            nodes_dict[t_dict["id"]] = t_dict

            neighbors = record["neighbors"] or []
            for n in neighbors:
                if n:
                    n_dict = node_to_dict(n)
                    nodes_dict[n_dict["id"]] = n_dict

            edges = record["edges"] or []
            for rel in edges:
                if rel:
                    rel_dict = rel_to_dict(rel, rel.start_node, rel.end_node)
                    if rel_dict and rel_dict["id"] not in seen_edge_ids:
                        seen_edge_ids.add(rel_dict["id"])
                        edges_list.append(rel_dict)

    return {
        "target_value": value,
        "nodes": list(nodes_dict.values()),
        "edges": edges_list
    }
