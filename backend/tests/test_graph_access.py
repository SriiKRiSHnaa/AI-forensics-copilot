from app.graph.query_service import filter_graph_payload_by_case_ids


def test_filter_graph_payload_by_case_ids_keeps_only_owned_cases():
    payload = {
        "nodes": [
            {"id": "Case_1", "label": "Case", "properties": {"id": 1}, "case_ids": [1]},
            {"id": "Case_2", "label": "Case", "properties": {"id": 2}, "case_ids": [2]},
            {"id": "Entity_x", "label": "Person", "value": "x", "case_ids": [1]},
            {"id": "Entity_y", "label": "Person", "value": "y", "case_ids": [2]},
        ],
        "edges": [
            {"id": "e1", "source": "Case_1", "target": "Entity_x", "type": "APPEARED_IN", "case_ids": [1]},
            {"id": "e2", "source": "Case_2", "target": "Entity_y", "type": "APPEARED_IN", "case_ids": [2]},
        ],
    }

    filtered = filter_graph_payload_by_case_ids(payload, {1})

    assert [node["id"] for node in filtered["nodes"]] == ["Case_1", "Entity_x"]
    assert [edge["id"] for edge in filtered["edges"]] == ["e1"]
