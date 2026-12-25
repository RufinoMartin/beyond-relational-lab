"""Explicit semantic catalog for the A2 model: identity kinds, roles, relation types, mappings."""
from .rules import RULE_DEFINITIONS, RULE_ORDER

IDENTITY_KINDS = [
    {"kind_id": "legal_entity", "description": "Legal entity (company or group)"},
    {"kind_id": "site", "description": "Physical plant or supply site"},
    {"kind_id": "part", "description": "Part or material"},
    {"kind_id": "order", "description": "Customer order"},
]

RELATION_TYPES = [
    {
        "predicate": "produces",
        "label": "produces",
        "domain_kind": "site",
        "range_kind": "part",
        "material": 1,
        "direction_text": "site -> part (subject produces object)",
    },
    {
        "predicate": "consumed_at",
        "label": "consumed at",
        "domain_kind": "part",
        "range_kind": "site",
        "material": 1,
        "direction_text": "part -> site (subject consumed at object)",
    },
    {
        "predicate": "manufactures",
        "label": "manufactures",
        "domain_kind": "site",
        "range_kind": "part",
        "material": 1,
        "direction_text": "site -> part (subject manufactures object)",
    },
    {
        "predicate": "required_at",
        "label": "required at",
        "domain_kind": "part",
        "range_kind": "site",
        "material": 1,
        "direction_text": "part -> site (subject required at object)",
    },
    {
        "predicate": "assembles",
        "label": "assembles for",
        "domain_kind": "site",
        "range_kind": "order",
        "material": 1,
        "direction_text": "site -> order (subject assembles for object)",
    },
    {
        "predicate": "owns",
        "label": "owns",
        "domain_kind": "legal_entity",
        "range_kind": "legal_entity",
        "material": 0,
        "direction_text": "legal_entity -> legal_entity (ownership; not a material dependency)",
    },
    {
        "predicate": "operates",
        "label": "operates",
        "domain_kind": "legal_entity",
        "range_kind": "site",
        "material": 0,
        "direction_text": "legal_entity -> site (operator; not a material dependency)",
    },
]

RELATION_BY_PREDICATE = {row["predicate"]: row for row in RELATION_TYPES}

ROLE_TYPES = [
    {"role_id": "procurement_supplier", "label": "Procurement supplier record", "identity_kind": "legal_entity"},
    {"role_id": "engineering_site_code", "label": "Engineering site code", "identity_kind": "site"},
    {"role_id": "finance_parent", "label": "Finance parent ownership record", "identity_kind": "legal_entity"},
    {"role_id": "production_source", "label": "Production source record", "identity_kind": "site"},
    {"role_id": "sourcing_candidate", "label": "Sourcing candidate record", "identity_kind": "site"},
    {"role_id": "order_record", "label": "Order record", "identity_kind": "order"},
    {"role_id": "site_feed_supplier", "label": "Site feed supplier designation", "identity_kind": "site"},
]

ROLE_BY_ID = {row["role_id"]: row for row in ROLE_TYPES}

TERM_MAPPINGS = [
    {
        "mapping_id": "MAP-S201-TW01",
        "stated_value": "S201",
        "target_kind": "site",
        "target_id": "TW01",
        "origin_source": "engineering",
        "note": "Shared crosswalk: S201 means site TW01 in engineering records and site feeds.",
    },
]


def term_mappings_for_state(state):
    """Mapping facts come from the state's site_alias crosswalks (never a hardcoded code)."""
    mappings = []
    for row in sorted(state.get("site_aliases", []), key=lambda r: (r["alias_code"], r["site_id"])):
        mappings.append({
            "mapping_id": f"MAP-{row['alias_code']}-{row['site_id']}",
            "stated_value": row["alias_code"],
            "target_kind": "site",
            "target_id": row["site_id"],
            "origin_source": row["source_system"],
            "note": row.get("note", ""),
        })
    return mappings

SOURCE_ROLE_RULES = [
    {"source_system": "procurement", "record_type": "supplier_record", "role_id": "procurement_supplier", "resolve": "identity"},
    {"source_system": "engineering", "record_type": "site_record", "role_id": "engineering_site_code", "resolve": "term_mapping"},
    {"source_system": "finance", "record_type": "ownership_record", "role_id": "finance_parent", "resolve": "identity"},
    {"source_system": "production", "record_type": "source_record", "role_id": "production_source", "resolve": "identity"},
    {"source_system": "sourcing", "record_type": "candidate_record", "role_id": "sourcing_candidate", "resolve": "identity"},
    {"source_system": "orders", "record_type": "order_record", "role_id": "order_record", "resolve": "identity"},
    {"source_system": "site_feed", "record_type": "supplier_feed", "role_id": "site_feed_supplier", "resolve": "term_mapping"},
]


def identity_ids(state):
    ids = set()
    for coll, field in (("legal_entities", "entity_id"), ("sites", "site_id"), ("parts", "part_id"), ("orders", "order_id")):
        for row in state.get(coll, []):
            ids.add(row[field])
    return ids


def term_mapping_for_kind(state, stated_value, target_kind):
    for row in term_mappings_for_state(state):
        if row["stated_value"] == stated_value and row["target_kind"] == target_kind:
            return row
    return None


def resolve_role_bindings(state):
    """Resolve source-record assertions to canonical identities through the explicit catalog."""
    bindings = []
    known_identities = identity_ids(state)
    by_key = {(r["source_system"], r["record_type"]): r for r in SOURCE_ROLE_RULES}
    for record in sorted(state.get("source_records", []), key=lambda r: r["record_id"]):
        rule = by_key.get((record["source_system"], record.get("record_type")))
        if rule is None:
            continue
        role = ROLE_BY_ID[rule["role_id"]]
        stated = record.get("asserted_value")
        resolved_id = None
        mapping_id = None
        if rule["resolve"] == "term_mapping":
            mapping = term_mapping_for_kind(state, stated, role["identity_kind"])
            if mapping is not None:
                resolved_id = mapping["target_id"]
                mapping_id = mapping["mapping_id"]
        else:
            if stated in known_identities:
                resolved_id = stated
        bindings.append({
            "binding_id": "RB-" + record["record_id"],
            "source_record_id": record["record_id"],
            "role_id": rule["role_id"],
            "role_label": role["label"],
            "stated_value": stated,
            "resolved_id": resolved_id,
            "mapping_id": mapping_id,
        })
    bindings.sort(key=lambda b: b["binding_id"])
    return bindings


def rule_definitions():
    return [RULE_DEFINITIONS[rid] for rid in RULE_ORDER + ["R-COVERAGE"]]
