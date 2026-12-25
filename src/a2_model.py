"""A2 explicit-semantic dataset construction from shared source facts."""
from . import rules, semantics


def build_semantic_dataset(state):
    ds = {
        "identity_kind": [dict(x) for x in semantics.IDENTITY_KINDS],
        "relation_type": [dict(x) for x in semantics.RELATION_TYPES],
        "role_type": [dict(x) for x in semantics.ROLE_TYPES],
        "term_mapping": [dict(x) for x in semantics.term_mappings_for_state(state)],
        "identity": [],
        "source_record": [],
        "role_binding": [],
        "route": [],
        "order_fact": [],
        "order_requirement": [],
        "relation_fact": [],
        "approval_assertion": [],
        "document": [],
        "capacity_commitment": [],
        "delivery_promise": [],
        "site_availability": [],
        "disruption": [],
        "policy_version": [],
        "policy_rule": [],
        "rule_definition": [],
        "register_statement": [],
        "register_candidate": [],
        "viewer": [],
        "viewer_access": [],
        "site_feed": [],
    }

    for row in state.get("legal_entities", []):
        ds["identity"].append({
            "identity_id": row["entity_id"], "kind_id": "legal_entity",
            "label": row["name"], "country": row.get("country"),
        })
    for row in state.get("sites", []):
        ds["identity"].append({
            "identity_id": row["site_id"], "kind_id": "site",
            "label": row["name"], "country": row.get("country"),
        })
    for row in state.get("parts", []):
        ds["identity"].append({
            "identity_id": row["part_id"], "kind_id": "part",
            "label": row["name"], "country": None,
        })
    for row in state.get("orders", []):
        ds["identity"].append({
            "identity_id": row["order_id"], "kind_id": "order",
            "label": "Order " + row["order_id"], "country": None,
        })

    for row in state.get("source_records", []):
        ds["source_record"].append({
            "record_id": row["record_id"], "source_system": row["source_system"],
            "record_type": row["record_type"], "asserted_value": row.get("asserted_value"),
            "observed_date": row.get("observed_date"), "locator": row.get("locator"), "note": row.get("note"),
        })
    for b in semantics.resolve_role_bindings(state):
        ds["role_binding"].append({
            "binding_id": b["binding_id"], "source_record_id": b["source_record_id"],
            "role_id": b["role_id"], "stated_value": b["stated_value"],
            "identity_id": b["resolved_id"], "mapping_id": b["mapping_id"],
        })

    part_units = {p["part_id"]: p["unit"] for p in state.get("parts", [])}
    for row in state.get("routes", []):
        ds["route"].append({
            "route_id": row["route_id"], "alias": row["alias"],
            "component_part_id": row["component_part_id"],
            "candidate_site_id": row["candidate_site_id"],
            "destination_plant_id": row["destination_plant_id"],
            "order_id": row["order_id"], "source_record_id": row.get("source_record_id"),
        })
    for row in state.get("orders", []):
        ds["order_fact"].append({
            "order_id": row["order_id"], "customer_entity_id": row["customer_entity_id"],
            "plant_id": row["plant_id"], "product_part_id": row["product_part_id"],
            "quantity": row["quantity"], "unit": part_units.get(row["product_part_id"]),
            "due_date": row["due_date"],
        })
    for row in state.get("order_requirements", []):
        ds["order_requirement"].append({
            "order_id": row["order_id"], "component_part_id": row["component_part_id"],
            "quantity": row["quantity"], "unit": row["unit"],
        })
    for row in state.get("edges", []):
        ds["relation_fact"].append({
            "fact_id": row["edge_id"], "subject_id": row["subject_id"],
            "predicate": row["predicate"], "object_id": row["object_id"],
            "route_id": row.get("route_id"), "valid_from": row["valid_from"],
            "valid_to": row["valid_to"], "source_record_id": row.get("source_record_id"),
        })
    for row in state.get("sites", []):
        ds["relation_fact"].append({
            "fact_id": f"OPS-{row['operator_entity_id']}-{row['site_id']}",
            "subject_id": row["operator_entity_id"], "predicate": "operates",
            "object_id": row["site_id"], "route_id": None,
            "valid_from": "2026-01-01", "valid_to": "2028-01-01",
            "source_record_id": row.get("source_record_id"),
        })
    for row in state.get("ownership", []):
        ds["relation_fact"].append({
            "fact_id": f"OWN-{row['parent_entity_id']}-{row['child_entity_id']}",
            "subject_id": row["parent_entity_id"], "predicate": "owns",
            "object_id": row["child_entity_id"], "route_id": None,
            "valid_from": row["valid_from"], "valid_to": row["valid_to"],
            "source_record_id": row.get("source_record_id"),
        })

    for row in state.get("approvals", []):
        ds["approval_assertion"].append({
            "approval_id": row["approval_id"], "route_id": row["route_id"],
            "site_id": row["site_id"], "part_id": row["part_id"],
            "plant_id": row["plant_id"], "authority": row["authority"],
            "kind": row["kind"], "valid_from": row.get("valid_from"),
            "valid_to": row.get("valid_to"), "source_record_id": row.get("source_record_id"),
        })
    for row in state.get("approval_documents", []):
        ds["document"].append({
            "document_id": row["document_id"], "approval_id": row["approval_id"],
            "document_type": row["document_type"], "issued_date": row["issued_date"],
            "locator": row["locator"], "source_record_id": row.get("source_record_id"),
        })
    for row in state.get("capacity_commitments", []):
        ds["capacity_commitment"].append({
            "commitment_id": row["commitment_id"], "route_id": row["route_id"],
            "site_id": row["site_id"], "confirmed_units": row["confirmed_units"],
            "unit": row["unit"], "source_record_id": row.get("source_record_id"),
        })
    for row in state.get("delivery_promises", []):
        ds["delivery_promise"].append({
            "promise_id": row["promise_id"], "route_id": row["route_id"],
            "site_id": row["site_id"], "promised_date": row["promised_date"],
            "source_record_id": row.get("source_record_id"),
        })
    for row in state.get("site_availability", []):
        ds["site_availability"].append({
            "site_id": row["site_id"], "available": int(bool(row["available"])),
            "observed_date": row["observed_date"], "source_record_id": row.get("source_record_id"),
        })
    for row in state.get("disruptions", []):
        ds["disruption"].append({
            "disruption_id": row["disruption_id"], "site_id": row["site_id"],
            "kind": row["kind"], "valid_from": row["valid_from"], "valid_to": row["valid_to"],
            "description": row["description"], "source_record_id": row.get("source_record_id"),
        })
    for row in state.get("policies", []):
        ds["policy_version"].append({
            "policy_id": row["policy_id"], "label": row["label"],
            "description": row.get("description", ""),
        })
        for key, desc in (
            ("window_start_inclusive", "Start of approval validity is inclusive when 1"),
            ("window_end_exclusive", "End of approval validity is exclusive when 1"),
            ("require_through_delivery", "Approval must also cover promised delivery when 1"),
        ):
            ds["policy_rule"].append({
                "policy_id": row["policy_id"], "rule_key": key,
                "value": int(row[key]), "description": desc,
            })
    for rid in rules.RULE_ORDER + ["R-COVERAGE"]:
        rd = rules.RULE_DEFINITIONS[rid]
        ds["rule_definition"].append({
            "rule_id": rid, "condition_key": rd["condition"],
            "description": rd["description"], "operator_text": rd["operator"],
        })
    for row in state.get("register_statements", []):
        ds["register_statement"].append({
            "register_id": row["register_id"], "part_id": row["part_id"],
            "plant_id": row["plant_id"], "viewer_id": row["viewer_id"],
            "complete": int(bool(row["complete"])), "valid_from": row["valid_from"],
            "valid_to": row["valid_to"], "source_record_id": row.get("source_record_id"),
        })
    for row in state.get("register_candidates", []):
        ds["register_candidate"].append({
            "register_id": row["register_id"], "route_id": row["route_id"],
            "site_id": row["site_id"],
        })
    for row in state.get("viewers", []):
        ds["viewer"].append({"viewer_id": row["viewer_id"], "label": row["label"]})
    for row in state.get("viewer_access", []):
        ds["viewer_access"].append({
            "viewer_id": row["viewer_id"], "order_id": row["order_id"], "access": row["access"],
        })
    for row in state.get("site_feeds", []):
        ds["site_feed"].append({
            "feed_id": row["feed_id"], "supplier_stated": row["supplier_stated"],
            "observed_date": row["observed_date"], "source_record_id": row.get("source_record_id"),
        })
    return ds
