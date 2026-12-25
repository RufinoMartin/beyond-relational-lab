"""UI-ready replay projection built from a method result and the authorised fixture state."""
import copy

from . import semantics
from .rules import RULE_DEFINITIONS, RULE_ORDER


def _policy_obj(state, policy_id):
    row = next((p for p in state["policies"] if p["policy_id"] == policy_id), None)
    if row is None:
        return None
    rules = {
        "window_start_inclusive": int(row["window_start_inclusive"]),
        "window_end_exclusive": int(row["window_end_exclusive"]),
        "require_through_delivery": int(row["require_through_delivery"]),
    }
    return {
        "policy_id": row["policy_id"],
        "label": row["label"],
        "description": row.get("description", ""),
        "window_start_inclusive": rules["window_start_inclusive"],
        "window_end_exclusive": rules["window_end_exclusive"],
        "require_through_delivery": rules["require_through_delivery"],
        "rules": rules,
    }


def _identity_nodes(state):
    nodes = []
    for row in state["legal_entities"]:
        nodes.append({"id": row["entity_id"], "kind": "legal_entity", "label": row["name"], "country": row.get("country")})
    for row in state["sites"]:
        nodes.append({"id": row["site_id"], "kind": "site", "label": row["name"], "country": row.get("country")})
    for row in state["parts"]:
        nodes.append({"id": row["part_id"], "kind": "part", "label": row["name"], "country": None})
    for row in state["orders"]:
        nodes.append({"id": row["order_id"], "kind": "order", "label": "Order " + row["order_id"], "country": None})
    nodes.sort(key=lambda n: n["id"])
    return nodes


def _all_changes(state):
    """Flatten the applied scenario lineage into ordered (state_id, change) records."""
    out = []
    for item in state.get("lineage_changes", []):
        for change in item.get("changes", []):
            out.append({"state_id": item.get("state_id"), "change": copy.deepcopy(change)})
    return out


def _change_hits_row(change, collection, row_id, id_field, row_fields=None):
    if change.get("collection") != collection or change.get("op") == "set_context":
        return False
    op = change.get("op")
    if op == "add":
        return change.get("row", {}).get(id_field) == row_id
    if op in ("update", "remove"):
        if change.get("id") == row_id:
            return True
        if op == "update" and id_field and change.get("set", {}).get(id_field) == row_id:
            return True
        return False
    if op == "remove_where":
        match = change.get("match", {})
        if not match or row_fields is None:
            return False
        return all(row_fields.get(k) == v for k, v in match.items())
    return False


def _trail_for(state, collection, row_id, id_field, row_fields=None, extra=None):
    matching = []
    for item in _all_changes(state):
        change = item["change"]
        hit = _change_hits_row(change, collection, row_id, id_field, row_fields)
        if not hit and extra is not None:
            hit = extra(change)
        if hit:
            entry = copy.deepcopy(change)
            entry["state_id"] = item["state_id"]
            matching.append(entry)
    return matching


def _source_ref(source_map, source_record_id, observed_date=None, locator=None):
    source = source_map.get(source_record_id) if source_record_id else None
    return {
        "source_record_id": source_record_id,
        "note": source.get("note") if source else None,
        "observed_date": (source.get("observed_date") if source else None) or observed_date,
        "locator": (source.get("locator") if source else None) or locator,
        "source_system": source.get("source_system") if source else None,
    }


def _explanation(kind, fields, state, source_map):
    if kind == "route":
        return (
            f"Effective route {fields.get('route_id')}: component={fields.get('component_part_id')}, "
            f"candidate_site={fields.get('candidate_site_id')}, destination_plant={fields.get('destination_plant_id')}, "
            f"order={fields.get('order_id')}."
        )
    if kind == "approval_assertion":
        docs = sorted(
            d["document_id"] for d in state.get("approval_documents", [])
            if d.get("approval_id") == fields.get("approval_id")
        )
        valid_from = fields.get("valid_from") if fields.get("valid_from") is not None else "missing"
        valid_to = fields.get("valid_to") if fields.get("valid_to") is not None else "missing"
        return (
            f"Effective approval assertion {fields.get('approval_id')}: kind={fields.get('kind')}, "
            f"site={fields.get('site_id')}, part={fields.get('part_id')}, plant={fields.get('plant_id')}, "
            f"authority={fields.get('authority')}, valid_from={valid_from}, valid_to={valid_to}, "
            f"supporting_documents={docs if docs else 'none'}."
        )
    if kind == "approval_document":
        return (
            f"Effective approval document {fields.get('document_id')}: approval={fields.get('approval_id')}, "
            f"type={fields.get('document_type')}, issued_date={fields.get('issued_date')}, "
            f"locator={fields.get('locator')}."
        )
    if kind == "capacity_commitment":
        return (
            f"Effective capacity commitment {fields.get('commitment_id')}: route={fields.get('route_id')}, "
            f"site={fields.get('site_id')}, confirmed_units={fields.get('confirmed_units')}, "
            f"unit={fields.get('unit')}."
        )
    if kind == "delivery_promise":
        return (
            f"Effective delivery promise {fields.get('promise_id')}: route={fields.get('route_id')}, "
            f"site={fields.get('site_id')}, promised_date={fields.get('promised_date')}."
        )
    if kind == "site_availability":
        return (
            f"Effective site availability: site={fields.get('site_id')}, "
            f"available={int(bool(fields.get('available')))}, observed_date={fields.get('observed_date')}."
        )
    if kind == "disruption":
        return (
            f"Effective disruption {fields.get('disruption_id')}: site={fields.get('site_id')}, "
            f"kind={fields.get('kind')}, valid_from={fields.get('valid_from')}, "
            f"valid_to={fields.get('valid_to')}, description={fields.get('description')}."
        )
    if kind == "register_statement":
        candidates = sorted(
            (c for c in state.get("register_candidates", []) if c.get("register_id") == fields.get("register_id")),
            key=lambda c: (c.get("route_id", ""), c.get("site_id", "")),
        )
        listing = ", ".join(f"{c.get('route_id')}:{c.get('site_id')}" for c in candidates) or "none"
        complete = int(bool(fields.get("complete")))
        complete_text = "complete" if complete == 1 else "incomplete"
        return (
            f"Effective register statement {fields.get('register_id')}: part={fields.get('part_id')}, "
            f"plant={fields.get('plant_id')}, viewer={fields.get('viewer_id')}, "
            f"complete={complete} ({complete_text}), candidates={len(candidates)} [{listing}]."
        )
    if kind == "register_candidate":
        return (
            f"Effective register candidate: register={fields.get('register_id')}, "
            f"route={fields.get('route_id')}, site={fields.get('site_id')}."
        )
    if kind == "site_crosswalk":
        return (
            f"Effective site crosswalk: {fields.get('alias_code')} -> site {fields.get('site_id')} "
            f"(source {fields.get('source_system')})."
        )
    if kind == "site_feed":
        resolved = fields.get("resolved_site_id")
        return (
            f"Effective site feed {fields.get('feed_id')}: supplier_stated={fields.get('supplier_stated')}, "
            f"resolved_site_id={resolved if resolved is not None else 'unresolved'}."
        )
    if kind == "ownership":
        return (
            f"Effective ownership: {fields.get('parent_entity_id')} -> {fields.get('child_entity_id')} "
            f"({fields.get('relation')}), valid {fields.get('valid_from')}..{fields.get('valid_to')}."
        )
    return f"Effective fact {kind} {fields}."


def _rows(state):
    source_map = {r["record_id"]: r for r in state["source_records"]}
    fact_rows = []
    linked_changes_by_source = {}
    id_fields = {
        "routes": "route_id", "approvals": "approval_id", "approval_documents": "document_id",
        "capacity_commitments": "commitment_id", "delivery_promises": "promise_id",
        "site_availability": "site_id", "disruptions": "disruption_id",
        "register_statements": "register_id", "register_candidates": None,
        "site_aliases": "alias_code", "site_feeds": "feed_id", "ownership": None,
    }

    def add(collection, key, row_id, kind, fields, source_record_id=None,
            effective_from=None, effective_to=None, observed_date=None, trail_extra=None):
        row = {
            "row_id": row_id,
            "kind": kind,
            "fields": fields,
            "source_record_id": source_record_id,
            "source_system": (source_map.get(source_record_id) or {}).get("source_system"),
            "locator": (source_map.get(source_record_id) or {}).get("locator") or fields.get("locator"),
            "observed_date": (source_map.get(source_record_id) or {}).get("observed_date") or observed_date,
            "effective_from": effective_from,
            "effective_to": effective_to,
            "limitations": _explanation(kind, fields, state, source_map),
            "original_observation": _source_ref(source_map, source_record_id, observed_date, fields.get("locator")),
            "override_trail": _trail_for(state, collection, key, id_fields.get(collection), fields, trail_extra),
        }
        if source_record_id:
            linked_changes_by_source.setdefault(source_record_id, []).extend(row["override_trail"])
        fact_rows.append(row)

    for r in sorted(state["routes"], key=lambda r: r["route_id"]):
        add("routes", r["route_id"], r["route_id"], "route", dict(r), r.get("source_record_id"))
    for r in sorted(state["approvals"], key=lambda r: r["approval_id"]):
        add("approvals", r["approval_id"], r["approval_id"], "approval_assertion", dict(r),
            r.get("source_record_id"), r.get("valid_from"), r.get("valid_to"))
    for r in sorted(state["approval_documents"], key=lambda r: r["document_id"]):
        add("approval_documents", r["document_id"], r["document_id"], "approval_document", dict(r),
            r.get("source_record_id"), observed_date=r.get("issued_date"))
    for r in sorted(state["capacity_commitments"], key=lambda r: r["commitment_id"]):
        add("capacity_commitments", r["commitment_id"], r["commitment_id"], "capacity_commitment", dict(r),
            r.get("source_record_id"))
    for r in sorted(state["delivery_promises"], key=lambda r: r["promise_id"]):
        add("delivery_promises", r["promise_id"], r["promise_id"], "delivery_promise", dict(r),
            r.get("source_record_id"))
    for r in sorted(state["site_availability"], key=lambda r: r["site_id"]):
        add("site_availability", r["site_id"], f"AVAIL:{r['site_id']}", "site_availability", dict(r),
            r.get("source_record_id"), observed_date=r.get("observed_date"))
    for r in sorted(state["disruptions"], key=lambda r: r["disruption_id"]):
        add("disruptions", r["disruption_id"], r["disruption_id"], "disruption", dict(r),
            r.get("source_record_id"), r.get("valid_from"), r.get("valid_to"))
    for r in sorted(state["register_statements"], key=lambda r: r["register_id"]):
        def roster_extra(change, register_id=r["register_id"]):
            return (change.get("collection") == "register_candidates"
                    and ((change.get("row") or {}).get("register_id") == register_id
                         or (change.get("match") or {}).get("register_id") == register_id)
                    and change.get("op") in ("add", "remove_where", "remove", "update"))
        add("register_statements", r["register_id"], r["register_id"], "register_statement", dict(r),
            r.get("source_record_id"), r.get("valid_from"), r.get("valid_to"), trail_extra=roster_extra)
    for r in sorted(state["register_candidates"], key=lambda r: (r["register_id"], r["route_id"])):
        def candidate_extra(change, reg=r["register_id"], route=r["route_id"]):
            if change.get("collection") != "register_candidates":
                return False
            if change.get("op") == "add":
                row = change.get("row") or {}
                return row.get("register_id") == reg and row.get("route_id") == route
            if change.get("op") == "remove_where":
                match = change.get("match") or {}
                return (match.get("register_id") in (None, reg)) and (match.get("route_id") in (None, route))
            return change.get("id") == route and (change.get("row") or {}).get("register_id") == reg
        add("register_candidates", f"{r['register_id']}:{r['route_id']}",
            f"RC:{r['register_id']}:{r['route_id']}", "register_candidate", dict(r),
            trail_extra=candidate_extra)
    for r in sorted(state["site_aliases"], key=lambda r: r["alias_code"]):
        add("site_aliases", r["alias_code"], r["alias_code"], "site_crosswalk", dict(r),
            r.get("source_record_id"))
    mappings = semantics.term_mappings_for_state(state)
    for r in sorted(state["site_feeds"], key=lambda r: r["feed_id"]):
        resolved = None
        for m in mappings:
            if m["stated_value"] == r["supplier_stated"] and m["target_kind"] == "site":
                resolved = m["target_id"]
                break
        fields = dict(r)
        fields["resolved_site_id"] = resolved
        add("site_feeds", r["feed_id"], r["feed_id"], "site_feed", fields,
            r.get("source_record_id"), observed_date=r.get("observed_date"))
    for r in sorted(state["ownership"], key=lambda r: (r["parent_entity_id"], r["child_entity_id"])):
        add("ownership", (r["parent_entity_id"], r["child_entity_id"]),
            f"OWN-{r['parent_entity_id']}-{r['child_entity_id']}", "ownership", dict(r),
            r.get("source_record_id"), r.get("valid_from"), r.get("valid_to"))

    source_rows = []
    for r in sorted(state["source_records"], key=lambda r: r["record_id"]):
        direct_trail = _trail_for(state, "source_records", r["record_id"], "record_id", r)
        linked = linked_changes_by_source.get(r["record_id"], [])
        combined = []
        seen = set()
        for entry in direct_trail + linked:
            marker = repr(sorted(entry.items()))
            if marker not in seen:
                seen.add(marker)
                combined.append(entry)
        note = r.get("note") or ""
        observed = r.get("observed_date") or "unknown date"
        limitations = (
            f"Original source observation dated {observed}: {note} "
            "This is the dated original observation; effective facts and scenario overrides are shown separately."
        )
        source_rows.append({
            "row_id": r["record_id"],
            "kind": "source_record",
            "fields": {
                "record_id": r["record_id"],
                "source_system": r["source_system"],
                "record_type": r["record_type"],
                "asserted_value": r.get("asserted_value"),
                "observed_date": r.get("observed_date"),
                "locator": r.get("locator"),
                "note": r.get("note"),
            },
            "source_record_id": r["record_id"],
            "source_system": r["source_system"],
            "locator": r.get("locator"),
            "observed_date": r.get("observed_date"),
            "effective_from": None,
            "effective_to": None,
            "limitations": limitations,
            "original_observation": {
                "source_record_id": r["record_id"],
                "note": r.get("note"),
                "observed_date": r.get("observed_date"),
                "locator": r.get("locator"),
                "source_system": r["source_system"],
            },
            "override_trail": combined,
            "superseded_by_scenario_changes": copy.deepcopy(linked),
        })
    rows = source_rows + fact_rows
    rows.sort(key=lambda row: row["row_id"])
    return rows


def _connected_facts(state, result):
    kind_of = {}
    for e in state["legal_entities"]:
        kind_of[e["entity_id"]] = "legal_entity"
    for s in state["sites"]:
        kind_of[s["site_id"]] = "site"
    for p in state["parts"]:
        kind_of[p["part_id"]] = "part"
    for o in state["orders"]:
        kind_of[o["order_id"]] = "order"
    source_map = {r["record_id"]: r for r in state["source_records"]}
    edges = []
    for e in sorted(state["edges"], key=lambda x: x["edge_id"]):
        rt = semantics.RELATION_BY_PREDICATE[e["predicate"]]
        source = source_map.get(e.get("source_record_id"))
        edges.append({
            "edge_id": e["edge_id"],
            "subject_id": e["subject_id"],
            "subject_kind": kind_of.get(e["subject_id"]),
            "predicate": e["predicate"],
            "predicate_label": rt["label"],
            "object_id": e["object_id"],
            "object_kind": kind_of.get(e["object_id"]),
            "route_id": e.get("route_id"),
            "material": int(rt["material"]),
            "effective_from": e["valid_from"],
            "effective_to": e["valid_to"],
            "source_record_id": e.get("source_record_id"),
            "source_system": source.get("source_system") if source else None,
            "direction": "subject_to_object",
        })
    for s in sorted(state["sites"], key=lambda x: x["site_id"]):
        rt = semantics.RELATION_BY_PREDICATE["operates"]
        source = source_map.get(s.get("source_record_id"))
        edges.append({
            "edge_id": f"OPS-{s['operator_entity_id']}-{s['site_id']}",
            "subject_id": s["operator_entity_id"],
            "subject_kind": kind_of.get(s["operator_entity_id"]),
            "predicate": "operates",
            "predicate_label": rt["label"],
            "object_id": s["site_id"],
            "object_kind": kind_of.get(s["site_id"]),
            "route_id": None,
            "material": int(rt["material"]),
            "effective_from": "2026-01-01",
            "effective_to": "2028-01-01",
            "source_record_id": s.get("source_record_id"),
            "source_system": source.get("source_system") if source else None,
            "direction": "subject_to_object",
        })
    for o in sorted(state["ownership"], key=lambda x: (x["parent_entity_id"], x["child_entity_id"])):
        rt = semantics.RELATION_BY_PREDICATE["owns"]
        source = source_map.get(o.get("source_record_id"))
        edges.append({
            "edge_id": f"OWN-{o['parent_entity_id']}-{o['child_entity_id']}",
            "subject_id": o["parent_entity_id"],
            "subject_kind": kind_of.get(o["parent_entity_id"]),
            "predicate": "owns",
            "predicate_label": rt["label"],
            "object_id": o["child_entity_id"],
            "object_kind": kind_of.get(o["child_entity_id"]),
            "route_id": None,
            "material": int(rt["material"]),
            "effective_from": o["valid_from"],
            "effective_to": o["valid_to"],
            "source_record_id": o.get("source_record_id"),
            "source_system": source.get("source_system") if source else None,
            "direction": "subject_to_object",
        })
    edges.sort(key=lambda e: e["edge_id"])
    return {
        "nodes": _identity_nodes(state),
        "edges": edges,
        "structural_paths": copy.deepcopy(result["structural_paths"]),
        "impact_paths": copy.deepcopy(result["impact_paths_detail"]),
        "coverage_paths": copy.deepcopy(result["coverage_paths"]),
        "cycle_witness": copy.deepcopy(result["cycle_witness"]),
    }


def _reasoning(state, result):
    route_tests = copy.deepcopy(result["route_evaluations"])
    disputed = []
    missing = []
    seen_missing = set()
    for ev in result["route_evaluations"]:
        for test in ev["tests"]:
            if test["outcome"] != "unknown":
                continue
            if test["reason"] == "disputed_approval":
                disputed.append({
                    "route_id": ev["route_id"],
                    "rule_id": test["rule_id"],
                    "reason": test["reason"],
                    "supporting_row_ids": list(test["supporting_row_ids"]),
                })
                continue
            entry = {
                "code": test["reason"],
                "route_id": ev["route_id"],
                "rule_id": test["rule_id"],
                "reason": test["reason"],
                "supporting_row_ids": list(test["supporting_row_ids"]),
            }
            if test["reason"] == "missing_approval_document":
                entry["approval_id"] = test.get("operands", {}).get("selected_approval_id")
                entry["required"] = "supporting_document"
                entry["code"] = "missing_document"
            key = (entry["code"], ev["route_id"], tuple(entry["supporting_row_ids"]))
            if key not in seen_missing:
                seen_missing.add(key)
                missing.append(entry)

    asserted = []
    for coll, id_field, kind in (
        ("disruptions", "disruption_id", "disruption"),
        ("approvals", "approval_id", "approval_assertion"),
        ("approval_documents", "document_id", "approval_document"),
        ("capacity_commitments", "commitment_id", "capacity_commitment"),
        ("delivery_promises", "promise_id", "delivery_promise"),
        ("site_availability", "site_id", "site_availability"),
        ("register_statements", "register_id", "register_statement"),
        ("register_candidates", "route_id", "register_candidate"),
        ("site_aliases", "alias_code", "site_crosswalk"),
        ("site_feeds", "feed_id", "site_feed"),
        ("ownership", "child_entity_id", "ownership"),
    ):
        for row in sorted(state[coll], key=lambda r: str(r.get(id_field))):
            ident = row.get("site_id") if coll == "site_availability" else row.get(id_field)
            if coll == "register_candidates":
                ident = f"{row['register_id']}:{row['route_id']}"
            if coll == "ownership":
                ident = f"{row['parent_entity_id']}->{row['child_entity_id']}"
            asserted.append({"kind": kind, "id": ident})

    register_id = result.get("register", {}).get("register_id")
    coverage_rule = {
        "rule_id": "R-COVERAGE",
        "inputs": dict(result["coverage_inputs"]),
        "operator": RULE_DEFINITIONS["R-COVERAGE"]["operator"],
        "outcome": result["coverage"],
        "supporting_row_ids": [register_id] if register_id else [],
    }
    bounds = copy.deepcopy(result.get("paths_bounds", {}))
    complete = bool(result.get("traversal_complete", True))
    limitations = [
        "Synthetic fixture only; calendar dates, no local time or current date.",
        "Coverage is conditional on documented evidence and is not a customer guarantee.",
        "Register completeness covers the candidate roster for this part, plant, assessment date and viewer, not every document.",
        "Access refusal is a simulated projection boundary, not a production security control.",
    ]
    if not complete:
        limitations.append(
            "Traversal bound reached: path discovery is incomplete/truncated at the configured depth or row limit; "
            "definitive negative exposure and coverage results are withheld as unknown."
        )
    return {
        "route_tests": route_tests,
        "coverage_rule": coverage_rule,
        "asserted": asserted,
        "derived": {
            "coverage": result["coverage"],
            "impact_paths": result["impact_paths"],
            "distinct_exposed_orders": result["distinct_exposed_orders"],
            "route_verdicts": dict(result["route_verdicts"]),
        },
        "disputed": disputed,
        "invalid": [],
        "missing": missing,
        "path_bounds": bounds,
        "diagnostics": copy.deepcopy(result.get("diagnostics", [])),
        "limitations": limitations,
    }


def build_snapshot(state, result):
    if result.get("access") == "denied" or result == {"access": "denied"}:
        return {"access": "denied"}
    ctx = state["context"]
    order_id = ctx["order_id"]
    order = next(o for o in state["orders"] if o["order_id"] == order_id)
    reqs = sorted(
        (r for r in state["order_requirements"] if r["order_id"] == order_id),
        key=lambda r: r["component_part_id"],
    )
    requirement = reqs[0]
    part_by_id = {p["part_id"]: p for p in state["parts"]}
    as_of = ctx["as_of"]
    policy_obj = _policy_obj(state, ctx["policy_id"])
    disruptions = [
        dict(d) for d in sorted(state["disruptions"], key=lambda d: d["disruption_id"])
        if as_of >= d["valid_from"] and as_of < d["valid_to"]
    ]
    register = result["register"]
    route_units = {}
    for route in sorted(state["routes"], key=lambda r: r["route_id"]):
        cap = next((c for c in state["capacity_commitments"] if c["route_id"] == route["route_id"]), None)
        route_units[route["route_id"]] = cap["confirmed_units"] if cap else None
    order_ids = sorted({p["nodes"][-1] for p in result["impact_paths_detail"]})
    complete = bool(result.get("traversal_complete", True))
    measures = {
        "filters": {
            "order_id": order_id,
            "component_part_id": requirement["component_part_id"],
            "plant_id": order["plant_id"],
            "as_of": as_of,
            "policy_id": ctx["policy_id"],
            "viewer_id": ctx["viewer_id"],
        },
        "grain": "distinct order",
        "order_ids": order_ids,
        "distinct_exposed_orders": result["distinct_exposed_orders"],
        "path_count": len(result["impact_paths_detail"]),
        "required_units": requirement["quantity"],
        "route_units": route_units,
        "structural_path_count": len(result["structural_paths"]),
        "coverage_path_count": len(result["coverage_paths"]),
        "traversal_complete": complete,
    }
    context = {
        "fixture_version": state["fixture_version"],
        "as_of": as_of,
        "policy": policy_obj,
        "viewer_id": ctx["viewer_id"],
        "viewer_scope": "allow",
        "order_id": order_id,
        "product": {
            "part_id": order["product_part_id"],
            "quantity": order["quantity"],
            "unit": part_by_id.get(order["product_part_id"], {}).get("unit"),
        },
        "plant_id": order["plant_id"],
        "component": {
            "part_id": requirement["component_part_id"],
            "quantity": requirement["quantity"],
            "unit": requirement["unit"],
        },
        "due_date": order["due_date"],
        "assessment_basis": (
            "Fixed synthetic evidence for this scenario; the assessment date is a counterfactual validity test, "
            "not a claim about what the planner knew on that date."
        ),
        "disruptions": disruptions,
        "completeness": {
            "present": bool(register["present"]),
            "complete": bool(register["complete"]),
            "register_id": register["register_id"],
        },
        "register_complete": bool(register["complete"]),
        "focus_record": ctx.get("focus_record"),
        "scope": {
            "part_id": requirement["component_part_id"],
            "plant_id": order["plant_id"],
            "viewer_id": ctx["viewer_id"],
            "as_of": as_of,
            "register_id": register["register_id"],
            "candidate_routes": list(register["candidate_route_ids"]),
        },
    }
    meaning = {
        "classes": [dict(x) for x in semantics.IDENTITY_KINDS],
        "roles": semantics.resolve_role_bindings(state),
        "crosswalks": semantics.term_mappings_for_state(state),
        "predicates": [dict(x) for x in semantics.RELATION_TYPES],
        "policy": policy_obj,
        "rule_ids": sorted(RULE_DEFINITIONS),
        "mapping_outputs": copy.deepcopy(result.get("mapping_outputs", [])),
        "unmapped_items": copy.deepcopy(result.get("unmapped_items", [])),
    }
    lineage = state.get("lineage_changes", [])
    snapshot = {
        "state_id": state.get("scenario_id"),
        "fixture_version": state["fixture_version"],
        "policy": policy_obj,
        "context": context,
        "measures": measures,
        "rows": _rows(state),
        "meaning": meaning,
        "connected_facts": _connected_facts(state, result),
        "reasoning": _reasoning(state, result),
        "diagnostics": copy.deepcopy(result.get("diagnostics", [])),
        "changes_from_prior": {
            "base": state.get("base"),
            "change_note": state.get("change_note", ""),
            "changes": copy.deepcopy(state.get("changes", [])),
            "effective_change_trail": copy.deepcopy(lineage),
            "override_trail": _all_changes(state),
        },
    }
    return snapshot
