"""Fixture loading, scenario inheritance and input validation (standard library only)."""
import copy
import datetime
import json
import re
from pathlib import Path

from .semantics import RELATION_BY_PREDICATE

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

ID_FIELDS = {
    "legal_entities": "entity_id",
    "sites": "site_id",
    "site_aliases": "alias_code",
    "parts": "part_id",
    "orders": "order_id",
    "routes": "route_id",
    "edges": "edge_id",
    "approvals": "approval_id",
    "approval_documents": "document_id",
    "capacity_commitments": "commitment_id",
    "delivery_promises": "promise_id",
    "site_availability": "site_id",
    "disruptions": "disruption_id",
    "register_statements": "register_id",
    "viewers": "viewer_id",
    "policies": "policy_id",
    "source_records": "record_id",
    "site_feeds": "feed_id",
}

COMPOSITE_KEYS = {
    "ownership": ("parent_entity_id", "child_entity_id"),
    "order_requirements": ("order_id", "component_part_id"),
    "register_candidates": ("register_id", "route_id"),
    "viewer_access": ("viewer_id", "order_id"),
}

REQUIRED_FIELDS = {
    "legal_entities": ("entity_id", "name", "country"),
    "sites": ("site_id", "name", "country", "operator_entity_id"),
    "site_aliases": ("alias_code", "site_id", "source_system"),
    "ownership": ("parent_entity_id", "child_entity_id", "valid_from", "valid_to"),
    "parts": ("part_id", "name", "unit"),
    "orders": ("order_id", "customer_entity_id", "plant_id", "product_part_id", "quantity", "due_date"),
    "order_requirements": ("order_id", "component_part_id", "quantity", "unit"),
    "routes": ("route_id", "alias", "component_part_id", "candidate_site_id", "destination_plant_id", "order_id"),
    "edges": ("edge_id", "subject_id", "predicate", "object_id", "valid_from", "valid_to"),
    "approvals": ("approval_id", "route_id", "site_id", "part_id", "plant_id", "authority", "kind"),
    "approval_documents": ("document_id", "approval_id", "document_type", "issued_date", "locator"),
    "capacity_commitments": ("commitment_id", "route_id", "site_id", "confirmed_units", "unit"),
    "delivery_promises": ("promise_id", "route_id", "site_id", "promised_date"),
    "site_availability": ("site_id", "available", "observed_date"),
    "disruptions": ("disruption_id", "site_id", "kind", "valid_from", "valid_to", "description"),
    "register_statements": ("register_id", "part_id", "plant_id", "viewer_id", "complete", "valid_from", "valid_to"),
    "register_candidates": ("register_id", "route_id", "site_id"),
    "viewers": ("viewer_id", "label"),
    "viewer_access": ("viewer_id", "order_id", "access"),
    "policies": ("policy_id", "label", "window_start_inclusive", "window_end_exclusive", "require_through_delivery"),
    "source_records": ("record_id", "source_system", "record_type"),
    "site_feeds": ("feed_id", "supplier_stated", "observed_date"),
}

REQUIRED_DATES = {
    "ownership": ("valid_from", "valid_to"),
    "edges": ("valid_from", "valid_to"),
    "disruptions": ("valid_from", "valid_to"),
    "register_statements": ("valid_from", "valid_to"),
    "approval_documents": ("issued_date",),
    "orders": ("due_date",),
    "delivery_promises": ("promised_date",),
    "site_availability": ("observed_date",),
    "site_feeds": ("observed_date",),
}

OPTIONAL_DATES = {
    "approvals": ("valid_from", "valid_to"),
    "source_records": ("observed_date",),
}

INTERVAL_COLLECTIONS = ("ownership", "edges", "disruptions", "register_statements")
NULLABLE_INTERVAL_COLLECTIONS = ("approvals",)

CONTEXT_FIELDS = ("as_of", "policy_id", "viewer_id", "order_id", "focus_record")


class FixtureError(ValueError):
    def __init__(self, code, message, detail=None):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.detail = detail or {}


def _read_json(path):
    with Path(path).open(encoding="utf-8") as fh:
        return json.load(fh)


def load_opening():
    return _read_json(DATA_DIR / "fixture.json")


def load_scenario_defs():
    return _read_json(DATA_DIR / "scenarios.json")["scenarios"]


def load_workloads():
    return _read_json(DATA_DIR / "workloads.json")


def _check_date(value, row_id, field):
    if not isinstance(value, str) or not DATE_RE.match(value):
        raise FixtureError("malformed_date", f"malformed date {value!r}", {"row_id": row_id, "field": field, "value": value})
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        raise FixtureError("malformed_date", f"malformed date {value!r}", {"row_id": row_id, "field": field, "value": value})


def _check_interval(row, row_id, coll):
    vf, vt = row.get("valid_from"), row.get("valid_to")
    if coll in NULLABLE_INTERVAL_COLLECTIONS:
        if vf is not None and vt is not None and vf >= vt:
            raise FixtureError("malformed_interval", "valid_from must be before valid_to", {"row_id": row_id, "collection": coll})
    else:
        if vf >= vt:
            raise FixtureError("malformed_interval", "valid_from must be before valid_to", {"row_id": row_id, "collection": coll})


def validate_state(state):
    """Validate structure, types, dates, identifiers, references and relation domains."""
    # Basic collection shapes and required fields.
    for coll, id_field in ID_FIELDS.items():
        rows = state.get(coll, [])
        if not isinstance(rows, list):
            raise FixtureError("invalid_collection", f"{coll} must be a list", {"collection": coll})
        seen = {}
        for row in rows:
            if not isinstance(row, dict):
                raise FixtureError("invalid_row", f"{coll} row must be an object", {"collection": coll})
            for field in REQUIRED_FIELDS[coll]:
                if field not in row:
                    raise FixtureError("missing_field", f"missing field {field} in {coll}", {"collection": coll, "row_id": row.get(id_field), "field": field})
            row_id = row[id_field]
            canonical = json.dumps(row, sort_keys=True, ensure_ascii=False)
            if row_id in seen:
                if seen[row_id] == canonical:
                    raise FixtureError("duplicate_id", f"duplicate id {row_id} in {coll}", {"collection": coll, "row_id": row_id})
                raise FixtureError("duplicate_conflicting_id", f"conflicting duplicate id {row_id} in {coll}", {"collection": coll, "row_id": row_id})
            seen[row_id] = canonical
    for coll, key_fields in COMPOSITE_KEYS.items():
        rows = state.get(coll, [])
        seen = {}
        for row in rows:
            for field in REQUIRED_FIELDS[coll]:
                if field not in row:
                    raise FixtureError("missing_field", f"missing field {field} in {coll}", {"collection": coll, "field": field})
            key = tuple(row.get(f) for f in key_fields)
            canonical = json.dumps(row, sort_keys=True, ensure_ascii=False)
            if key in seen:
                if seen[key] == canonical:
                    raise FixtureError("duplicate_id", f"duplicate key {key} in {coll}", {"collection": coll, "row_id": key})
                raise FixtureError("duplicate_conflicting_id", f"conflicting duplicate key {key} in {coll}", {"collection": coll, "row_id": key})
            seen[key] = canonical

    # Dates and intervals.
    for coll, fields in REQUIRED_DATES.items():
        id_field = ID_FIELDS.get(coll, "row")
        for row in state.get(coll, []):
            row_id = row.get(id_field)
            for field in fields:
                _check_date(row[field], row_id, field)
    for coll, fields in OPTIONAL_DATES.items():
        id_field = ID_FIELDS.get(coll, "row")
        for row in state.get(coll, []):
            row_id = row.get(id_field)
            for field in fields:
                if row.get(field) is not None:
                    _check_date(row[field], row_id, field)
    for coll in INTERVAL_COLLECTIONS + NULLABLE_INTERVAL_COLLECTIONS:
        id_field = ID_FIELDS.get(coll, "row")
        for row in state.get(coll, []):
            _check_interval(row, row.get(id_field), coll)
    for coll in ("source_records",):
        for row in state.get(coll, []):
            _check_date(row["observed_date"], row["record_id"], "observed_date") if row.get("observed_date") is not None else None

    # Numeric constraints.
    for row in state.get("capacity_commitments", []):
        value = row["confirmed_units"]
        if isinstance(value, bool) or not isinstance(value, int):
            raise FixtureError("invalid_capacity", "confirmed_units must be an integer", {"row_id": row["commitment_id"], "value": value})
        if value < 0:
            raise FixtureError("negative_capacity", "confirmed_units must not be negative", {"row_id": row["commitment_id"], "value": value})
    for coll, field in (("orders", "quantity"), ("order_requirements", "quantity")):
        for row in state.get(coll, []):
            value = row[field]
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise FixtureError("invalid_quantity", f"{field} must be a positive integer", {"collection": coll, "value": value})
    for row in state.get("site_availability", []):
        if row["available"] not in (0, 1, True, False):
            raise FixtureError("invalid_availability", "available must be 0 or 1", {"site_id": row["site_id"]})
    for row in state.get("register_statements", []):
        if row["complete"] not in (0, 1, True, False):
            raise FixtureError("invalid_register_flag", "complete must be 0 or 1", {"register_id": row["register_id"]})
    for row in state.get("policies", []):
        for field in ("window_start_inclusive", "window_end_exclusive", "require_through_delivery"):
            if row[field] not in (0, 1, True, False):
                raise FixtureError("invalid_policy_flag", f"{field} must be 0 or 1", {"policy_id": row["policy_id"]})
    for row in state.get("approvals", []):
        if row["kind"] not in ("approval", "denial"):
            raise FixtureError("invalid_assertion_kind", "kind must be approval or denial", {"approval_id": row["approval_id"]})

    # Reference integrity.
    entities = {r["entity_id"] for r in state.get("legal_entities", [])}
    sites = {r["site_id"] for r in state.get("sites", [])}
    parts = {r["part_id"] for r in state.get("parts", [])}
    orders = {r["order_id"] for r in state.get("orders", [])}
    routes = {r["route_id"] for r in state.get("routes", [])}
    approvals = {r["approval_id"] for r in state.get("approvals", [])}
    registers = {r["register_id"] for r in state.get("register_statements", [])}
    viewers = {r["viewer_id"] for r in state.get("viewers", [])}
    policies = {r["policy_id"] for r in state.get("policies", [])}
    sources = {r["record_id"] for r in state.get("source_records", [])}

    def need(condition, what, detail):
        if not condition:
            raise FixtureError("unknown_reference", f"unknown reference: {what}", detail)

    kinds = {}
    for e in state.get("legal_entities", []):
        kinds[e["entity_id"]] = "legal_entity"
    for s in state.get("sites", []):
        kinds[s["site_id"]] = "site"
    for p in state.get("parts", []):
        kinds[p["part_id"]] = "part"
    for o in state.get("orders", []):
        kinds[o["order_id"]] = "order"

    for row in state.get("sites", []):
        need(row["operator_entity_id"] in entities, row["operator_entity_id"], {"collection": "sites", "row_id": row["site_id"]})
    for row in state.get("site_aliases", []):
        need(row["site_id"] in sites, row["site_id"], {"collection": "site_aliases", "row_id": row["alias_code"]})
    for row in state.get("ownership", []):
        need(row["parent_entity_id"] in entities and row["child_entity_id"] in entities, "ownership entity", {"collection": "ownership"})
    for row in state.get("orders", []):
        need(row["customer_entity_id"] in entities, row["customer_entity_id"], {"collection": "orders", "row_id": row["order_id"]})
        need(row["plant_id"] in sites, row["plant_id"], {"collection": "orders", "row_id": row["order_id"]})
        need(row["product_part_id"] in parts, row["product_part_id"], {"collection": "orders", "row_id": row["order_id"]})
    for row in state.get("order_requirements", []):
        need(row["order_id"] in orders, row["order_id"], {"collection": "order_requirements"})
        need(row["component_part_id"] in parts, row["component_part_id"], {"collection": "order_requirements"})
    for row in state.get("routes", []):
        need(row["component_part_id"] in parts, row["component_part_id"], {"collection": "routes", "row_id": row["route_id"]})
        need(row["candidate_site_id"] in sites, row["candidate_site_id"], {"collection": "routes", "row_id": row["route_id"]})
        need(row["destination_plant_id"] in sites, row["destination_plant_id"], {"collection": "routes", "row_id": row["route_id"]})
        need(row["order_id"] in orders, row["order_id"], {"collection": "routes", "row_id": row["route_id"]})
    for row in state.get("edges", []):
        rel = RELATION_BY_PREDICATE.get(row["predicate"])
        if rel is None:
            raise FixtureError("invalid_relation", f"unknown predicate {row['predicate']}", {"edge_id": row["edge_id"]})
        if row["subject_id"] not in kinds:
            raise FixtureError("unknown_reference", f"unknown edge subject {row['subject_id']}", {"edge_id": row["edge_id"]})
        if row["object_id"] not in kinds:
            raise FixtureError("unknown_reference", f"unknown edge object {row['object_id']}", {"edge_id": row["edge_id"]})
        if kinds[row["subject_id"]] != rel["domain_kind"] or kinds[row["object_id"]] != rel["range_kind"]:
            raise FixtureError("invalid_relation", "predicate domain/range mismatch", {"edge_id": row["edge_id"], "predicate": row["predicate"]})
        if row.get("route_id") is not None:
            need(row["route_id"] in routes, row["route_id"], {"collection": "edges", "row_id": row["edge_id"]})
    for row in state.get("approvals", []):
        need(row["route_id"] in routes, row["route_id"], {"collection": "approvals", "row_id": row["approval_id"]})
        need(row["site_id"] in sites, row["site_id"], {"collection": "approvals", "row_id": row["approval_id"]})
        need(row["part_id"] in parts, row["part_id"], {"collection": "approvals", "row_id": row["approval_id"]})
        need(row["plant_id"] in sites, row["plant_id"], {"collection": "approvals", "row_id": row["approval_id"]})
    for row in state.get("approval_documents", []):
        need(row["approval_id"] in approvals, row["approval_id"], {"collection": "approval_documents", "row_id": row["document_id"]})
    route_by_id = {r["route_id"]: r for r in state.get("routes", [])}
    part_units = {p["part_id"]: p["unit"] for p in state.get("parts", [])}
    requirements_by_key = {
        (r["order_id"], r["component_part_id"]): r
        for r in state.get("order_requirements", [])
    }
    for row in state.get("approvals", []):
        route = route_by_id.get(row["route_id"])
        if route is not None and row["site_id"] != route["candidate_site_id"]:
            raise FixtureError(
                "inconsistent_reference",
                "approval site_id does not match route candidate site",
                {"collection": "approvals", "row_id": row["approval_id"],
                 "site_id": row["site_id"], "route_candidate_site_id": route["candidate_site_id"]},
            )
    for row in state.get("capacity_commitments", []):
        need(row["route_id"] in routes and row["site_id"] in sites, "capacity ref", {"row_id": row["commitment_id"]})
        route = route_by_id.get(row["route_id"])
        if route is not None and row["site_id"] != route["candidate_site_id"]:
            raise FixtureError(
                "inconsistent_reference",
                "capacity site_id does not match route candidate site",
                {"collection": "capacity_commitments", "row_id": row["commitment_id"],
                 "site_id": row["site_id"], "route_candidate_site_id": route["candidate_site_id"]},
            )
        if route is not None:
            requirement = requirements_by_key.get((route["order_id"], route["component_part_id"]))
            expected_unit = requirement["unit"] if requirement is not None else part_units.get(route["component_part_id"])
            if expected_unit is not None and row["unit"] != expected_unit:
                raise FixtureError(
                    "inconsistent_unit",
                    "capacity unit does not match the required component unit",
                    {"collection": "capacity_commitments", "row_id": row["commitment_id"],
                     "unit": row["unit"], "required_unit": expected_unit},
                )
    for row in state.get("delivery_promises", []):
        need(row["route_id"] in routes and row["site_id"] in sites, "delivery ref", {"row_id": row["promise_id"]})
        route = route_by_id.get(row["route_id"])
        if route is not None and row["site_id"] != route["candidate_site_id"]:
            raise FixtureError(
                "inconsistent_reference",
                "delivery site_id does not match route candidate site",
                {"collection": "delivery_promises", "row_id": row["promise_id"],
                 "site_id": row["site_id"], "route_candidate_site_id": route["candidate_site_id"]},
            )
    for row in state.get("site_availability", []):
        need(row["site_id"] in sites, row["site_id"], {"collection": "site_availability"})
    for row in state.get("disruptions", []):
        need(row["site_id"] in sites, row["site_id"], {"collection": "disruptions", "row_id": row["disruption_id"]})
    for row in state.get("register_statements", []):
        need(row["part_id"] in parts, row["part_id"], {"collection": "register_statements", "row_id": row["register_id"]})
        need(row["plant_id"] in sites, row["plant_id"], {"collection": "register_statements", "row_id": row["register_id"]})
        need(row["viewer_id"] in viewers, row["viewer_id"], {"collection": "register_statements", "row_id": row["register_id"]})
    for row in state.get("register_candidates", []):
        need(row["register_id"] in registers, row["register_id"], {"collection": "register_candidates"})
        need(row["route_id"] in routes, row["route_id"], {"collection": "register_candidates"})
        need(row["site_id"] in sites, row["site_id"], {"collection": "register_candidates"})
        route = route_by_id.get(row["route_id"])
        if route is not None and row["site_id"] != route["candidate_site_id"]:
            raise FixtureError(
                "inconsistent_reference",
                "register candidate site_id does not match route candidate site",
                {"collection": "register_candidates", "row_id": row["route_id"],
                 "site_id": row["site_id"], "route_candidate_site_id": route["candidate_site_id"]},
            )
        statement = next((r for r in state.get("register_statements", []) if r["register_id"] == row["register_id"]), None)
        if statement is not None and route is not None:
            if statement["part_id"] != route["component_part_id"] or statement["plant_id"] != route["destination_plant_id"]:
                raise FixtureError(
                    "inconsistent_reference",
                    "register candidate route scope differs from register statement scope",
                    {"collection": "register_candidates", "row_id": row["route_id"],
                     "register_id": row["register_id"]},
                )
    for row in state.get("viewer_access", []):
        need(row["viewer_id"] in viewers, row["viewer_id"], {"collection": "viewer_access"})
        need(row["order_id"] in orders, row["order_id"], {"collection": "viewer_access"})
        if row["access"] not in ("allow", "denied"):
            raise FixtureError("invalid_access", "access must be allow or denied", {"viewer_id": row["viewer_id"]})
    for row in state.get("site_feeds", []):
        need(row.get("source_record_id") in sources if row.get("source_record_id") else True, row.get("source_record_id"), {"collection": "site_feeds", "row_id": row["feed_id"]})

    # Source record references across collections.
    ref_collections = (
        "legal_entities", "sites", "site_aliases", "ownership", "parts", "orders",
        "order_requirements", "routes", "edges", "approvals", "approval_documents",
        "capacity_commitments", "delivery_promises", "site_availability", "disruptions",
        "register_statements", "site_feeds",
    )
    for coll in ref_collections:
        id_field = ID_FIELDS.get(coll)
        for row in state.get(coll, []):
            ref = row.get("source_record_id")
            if ref is not None and ref not in sources:
                raise FixtureError("unknown_reference", f"unknown source record {ref}", {"collection": coll, "row_id": row.get(id_field) if id_field else None})

    ctx = state.get("context", {})
    if "as_of" in ctx:
        _check_date(ctx["as_of"], "context", "as_of")
    if ctx.get("policy_id") is not None and ctx["policy_id"] not in policies:
        raise FixtureError("unknown_reference", f"unknown policy {ctx['policy_id']}", {"field": "policy_id"})
    if ctx.get("viewer_id") is not None and ctx["viewer_id"] not in viewers:
        raise FixtureError("unknown_reference", f"unknown viewer {ctx['viewer_id']}", {"field": "viewer_id"})
    if ctx.get("order_id") is not None and ctx["order_id"] not in orders:
        raise FixtureError("unknown_reference", f"unknown order {ctx['order_id']}", {"field": "order_id"})


def _apply_change(state, change):
    op = change.get("op")
    if op == "set_context":
        field = change["field"]
        if field not in CONTEXT_FIELDS:
            raise FixtureError("invalid_change", f"unknown context field {field}", {"change": change})
        state["context"][field] = change.get("value")
        return
    coll = change.get("collection")
    if coll not in state or not isinstance(state[coll], list):
        raise FixtureError("unknown_collection", f"unknown collection {coll}", {"change": change})
    if op == "add":
        state[coll].append(copy.deepcopy(change["row"]))
        return
    if op in ("update", "remove"):
        id_field, ident = change["id_field"], change["id"]
        matches = [i for i, row in enumerate(state[coll]) if row.get(id_field) == ident]
        if len(matches) != 1:
            raise FixtureError("unknown_row", f"expected one {coll} row {ident}, found {len(matches)}", {"change": change})
        if op == "update":
            state[coll][matches[0]].update(copy.deepcopy(change["set"]))
        else:
            state[coll].pop(matches[0])
        return
    if op == "remove_where":
        match = change.get("match", {})
        before = len(state[coll])
        state[coll] = [row for row in state[coll] if not all(row.get(k) == v for k, v in match.items())]
        if len(state[coll]) == before:
            raise FixtureError("unknown_row", f"remove_where matched nothing in {coll}", {"change": change})
        return
    raise FixtureError("unknown_change_op", f"unknown change op {op}", {"change": change})


def build_state(scenario_id, opening=None, scenario_defs=None):
    if opening is None:
        opening = load_opening()
    if scenario_defs is None:
        scenario_defs = load_scenario_defs()
    defs = {s["id"]: s for s in scenario_defs}
    state = copy.deepcopy(opening)
    state["context"] = copy.deepcopy(opening["defaults"])
    if scenario_id == "opening":
        state.update({"scenario_id": "opening", "base": None, "change_note": "opening snapshot", "changes": [], "lineage": [], "lineage_changes": []})
        return state
    if scenario_id not in defs:
        raise FixtureError("unknown_scenario", f"unknown scenario {scenario_id}", {"scenario_id": scenario_id})
    chain = []
    seen = set()
    cur = scenario_id
    while cur != "opening":
        if cur in seen:
            raise FixtureError("scenario_cycle", "scenario base cycle", {"scenario_id": scenario_id})
        if cur not in defs:
            raise FixtureError("unknown_base", f"unknown base scenario {cur}", {"scenario_id": cur})
        seen.add(cur)
        chain.append(defs[cur])
        cur = defs[cur]["base"]
    chain.reverse()
    lineage_changes = []
    for definition in chain:
        for change in definition.get("changes", []):
            _apply_change(state, change)
        lineage_changes.append({
            "state_id": definition["id"],
            "base": definition["base"],
            "change_note": definition.get("change_note", ""),
            "changes": copy.deepcopy(definition.get("changes", [])),
        })
    leaf = defs[scenario_id]
    state.update({
        "scenario_id": scenario_id,
        "base": leaf["base"],
        "change_note": leaf.get("change_note", ""),
        "changes": copy.deepcopy(leaf.get("changes", [])),
        "lineage": [d["id"] for d in chain],
        "lineage_changes": lineage_changes,
    })
    return state


def build_all_states():
    opening = load_opening()
    defs = load_scenario_defs()
    states = {}
    for definition in defs:
        sid = definition["id"]
        state = build_state(sid, opening=opening, scenario_defs=defs)
        validate_state(state)
        states[sid] = state
    return states


def build_workload_state(workloads_doc=None, opening=None, scenario_defs=None):
    if workloads_doc is None:
        workloads_doc = load_workloads()
    chain = workloads_doc["deeper_chain"]
    state = build_state("opening", opening=opening, scenario_defs=scenario_defs)
    for coll, rows in chain["additions"].items():
        state.setdefault(coll, []).extend(copy.deepcopy(rows))
    state["context"]["order_id"] = "W-OUT"
    state["context"]["as_of"] = chain["as_of_open"]
    state["scenario_id"] = "W_deeper_chain"
    state["base"] = "opening"
    state["change_note"] = chain["description"]
    state["changes"] = [{"op": "add", "collection": coll, "row": row} for coll, rows in chain["additions"].items() for row in rows]
    state["lineage"] = []
    state["lineage_changes"] = []
    validate_state(state)
    return state
