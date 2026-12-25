"""Shared route qualification and coverage policy evaluator (used by A2 SQL and A2 Python)."""
from .rules import RULE_DEFINITIONS, RULE_ORDER


def decide_coverage(any_pass, any_unknown, register_complete):
    if any_pass:
        return "covered"
    if any_unknown or not register_complete:
        return "unknown"
    return "at_risk"


def _test(rule_id, outcome, reason, operands, supporting):
    meta = RULE_DEFINITIONS[rule_id]
    return {
        "rule_id": rule_id,
        "condition": meta["condition"],
        "operator": meta["operator"],
        "unit": meta["unit"],
        "outcome": outcome,
        "reason": reason,
        "operands": operands,
        "supporting_row_ids": sorted(set(supporting)),
    }


def _denial_disputes(a, denial_rows, policy, as_of, promised):
    """A denial with same authority/scope contradicts only while its interval intersects the required window."""
    matching = []
    required_end = as_of
    if int(policy.get("require_through_delivery", 0)) == 1 and promised:
        required_end = promised if promised >= as_of else as_of
    for d in denial_rows:
        if not (
            d["authority"] == a["authority"]
            and d["site_id"] == a["site_id"]
            and d["part_id"] == a["part_id"]
            and d["plant_id"] == a["plant_id"]
        ):
            continue
        if d.get("valid_from") is None or d.get("valid_to") is None:
            matching.append(d)  # indeterminate dates cannot clear a contradiction
            continue
        if d["valid_from"] <= required_end and d["valid_to"] > as_of:
            matching.append(d)
    return sorted(matching, key=lambda d: d["approval_id"])


def _evaluate_approval_candidate(a, docs_by_approval, denial_rows, route, policy, as_of, delivery):
    approval_id = a["approval_id"]
    doc_ids = sorted(d["document_id"] for d in docs_by_approval.get(approval_id, []))
    component = route["component_part_id"]
    destination = route["destination_plant_id"]
    site_id = route["candidate_site_id"]

    # R-PART
    if a["part_id"] == component:
        part = _test("R-PART", "pass", "part_scope_matches",
                     {"required_part_id": component, "approval_part_id": a["part_id"]}, [approval_id])
    else:
        part = _test("R-PART", "fail", "wrong_part",
                     {"required_part_id": component, "approval_part_id": a["part_id"]}, [approval_id])

    # R-PLANT (destination plant and candidate-site consistency)
    plant_ops = {
        "required_plant_id": destination,
        "approval_plant_id": a["plant_id"],
        "required_site_id": site_id,
        "approval_site_id": a["site_id"],
    }
    if a["plant_id"] != destination:
        plant = _test("R-PLANT", "fail", "wrong_plant", plant_ops, [approval_id])
    elif a["site_id"] != site_id:
        plant = _test("R-PLANT", "fail", "wrong_site", plant_ops, [approval_id])
    else:
        plant = _test("R-PLANT", "pass", "destination_scope_matches", plant_ops, [approval_id])

    # R-PROOF
    promised = delivery["promised_date"] if delivery else None
    dispute_rows = _denial_disputes(a, denial_rows, policy, as_of, promised)
    disputed = bool(dispute_rows)
    matching_denial_ids = [d["approval_id"] for d in dispute_rows]
    if disputed:
        proof = _test("R-PROOF", "unknown", "disputed_approval",
                      {"approval_ids": [approval_id], "document_ids": doc_ids,
                       "denial_ids": [d["approval_id"] for d in denial_rows],
                       "disputed": 1, "matching_denial_ids": matching_denial_ids},
                      [approval_id] + doc_ids + matching_denial_ids)
    elif doc_ids:
        proof = _test("R-PROOF", "pass", "documented_approval",
                      {"approval_ids": [approval_id], "document_ids": doc_ids,
                       "denial_ids": [d["approval_id"] for d in denial_rows],
                       "disputed": 0, "matching_denial_ids": []},
                      [approval_id] + doc_ids)
    else:
        proof = _test("R-PROOF", "unknown", "missing_approval_document",
                      {"approval_ids": [approval_id], "document_ids": [],
                       "denial_ids": [d["approval_id"] for d in denial_rows],
                       "disputed": 0, "matching_denial_ids": []},
                      [approval_id])

    # R-DATES
    promise_ids = [delivery["promise_id"]] if delivery and delivery.get("promise_id") else []
    date_ops = {
        "approval_id": approval_id,
        "valid_from": a.get("valid_from"),
        "valid_to": a.get("valid_to"),
        "as_of": as_of,
        "promised_date": promised,
        "require_through_delivery": int(policy["require_through_delivery"]),
        "window_start_inclusive": int(policy["window_start_inclusive"]),
        "window_end_exclusive": int(policy["window_end_exclusive"]),
    }
    support = [approval_id] + promise_ids
    if a.get("valid_from") is None or a.get("valid_to") is None:
        dates = _test("R-DATES", "unknown", "missing_approval_date", date_ops, support)
    else:
        vf, vt = a["valid_from"], a["valid_to"]
        start_ok = (as_of >= vf) if policy["window_start_inclusive"] else (as_of > vf)
        end_ok = (as_of < vt) if policy["window_end_exclusive"] else (as_of <= vt)
        if not start_ok:
            dates = _test("R-DATES", "fail", "not_yet_valid", date_ops, support)
        elif not end_ok:
            reason = "exclusive_end" if policy["window_end_exclusive"] else "after_end"
            dates = _test("R-DATES", "fail", reason, date_ops, support)
        elif policy["require_through_delivery"]:
            if not promised:
                dates = _test("R-DATES", "unknown", "missing_delivery_promise", date_ops, support)
            else:
                pstart_ok = (promised >= vf) if policy["window_start_inclusive"] else (promised > vf)
                pend_ok = (promised < vt) if policy["window_end_exclusive"] else (promised <= vt)
                if not pstart_ok:
                    dates = _test("R-DATES", "fail", "approval_starts_after_delivery", date_ops, support)
                elif not pend_ok:
                    dates = _test("R-DATES", "fail", "approval_expires_before_delivery", date_ops, support)
                else:
                    dates = _test("R-DATES", "pass", "approval_covers_decision_and_delivery", date_ops, support)
        else:
            dates = _test("R-DATES", "pass", "approval_covers_decision_date", date_ops, support)

    outcomes = [part["outcome"], plant["outcome"], proof["outcome"], dates["outcome"]]
    if "fail" in outcomes:
        status = "fail"
    elif "unknown" in outcomes:
        status = "unknown"
    else:
        status = "pass"
    return {
        "approval_id": approval_id,
        "authority": a["authority"],
        "document_ids": doc_ids,
        "status": status,
        "disputed": disputed,
        "tests": {"R-PART": part, "R-PLANT": plant, "R-PROOF": proof, "R-DATES": dates},
    }


def _combine_proof_operands(approval_rows, denial_rows, all_doc_ids, chosen, chosen_tests):
    proof_ops = chosen_tests["R-PROOF"]["operands"]
    selected_id = chosen["approval_id"] if chosen else None
    selected_docs = chosen["document_ids"] if chosen else []
    operands = {
        "approval_ids": [a["approval_id"] for a in approval_rows],
        "document_ids": all_doc_ids,
        "denial_ids": [d["approval_id"] for d in denial_rows],
        "disputed": proof_ops.get("disputed", 0),
        "matching_denial_ids": list(proof_ops.get("matching_denial_ids", [])),
        "selected_approval_id": selected_id,
        "selected_document_ids": selected_docs,
    }
    return operands


def _evaluate_route(route, bundle, as_of, policy, order, requirement):
    route_id = route["route_id"]
    site_id = route["candidate_site_id"]
    component = route["component_part_id"]
    destination = route["destination_plant_id"]

    assertions = sorted(bundle["approvals_by_route"].get(route_id, []), key=lambda r: r["approval_id"])
    approval_rows = [a for a in assertions if a["kind"] == "approval"]
    denial_rows = [a for a in assertions if a["kind"] == "denial"]
    approval_ids = [a["approval_id"] for a in approval_rows]
    denial_ids = [a["approval_id"] for a in denial_rows]
    docs_by_approval = bundle.get("documents_by_approval", {})
    all_doc_ids = sorted(
        d["document_id"]
        for a in assertions
        for d in docs_by_approval.get(a["approval_id"], [])
    )
    delivery = bundle.get("delivery_by_route", {}).get(route_id)
    promised = delivery["promised_date"] if delivery else None
    promise_ids = [delivery["promise_id"]] if delivery and delivery.get("promise_id") else []

    tests = {}

    # R-AVAIL
    avail = bundle.get("availability", {}).get(site_id)
    avail_val = None if avail is None else int(bool(avail["available"]))
    if avail is None:
        outcome, reason = "unknown", "missing_availability"
    elif avail_val == 1:
        outcome, reason = "pass", "available"
    else:
        outcome, reason = "fail", "site_unavailable"
    tests["R-AVAIL"] = _test(
        "R-AVAIL", outcome, reason,
        {"site_id": site_id, "available": avail_val},
        [f"AVAIL:{site_id}"] if avail is not None else [],
    )

    candidate_evals = [
        _evaluate_approval_candidate(a, docs_by_approval, denial_rows, route, policy, as_of, delivery)
        for a in approval_rows
    ]
    passing = [c for c in candidate_evals if c["status"] == "pass"]
    unknowns = [c for c in candidate_evals if c["status"] == "unknown"]
    if passing:
        chosen = sorted(passing, key=lambda c: c["approval_id"])[0]
    elif unknowns:
        chosen = sorted(unknowns, key=lambda c: c["approval_id"])[0]
    elif candidate_evals:
        chosen = sorted(candidate_evals, key=lambda c: c["approval_id"])[0]
    else:
        chosen = None

    public_candidates = []
    for c in candidate_evals:
        public_candidates.append({
            "approval_id": c["approval_id"],
            "authority": c["authority"],
            "document_ids": list(c["document_ids"]),
            "status": c["status"],
            "disputed": bool(c["disputed"]),
            "winning": bool(passing and c is chosen),
            "disqualifiers": [
                {"rule_id": rule_id, "outcome": t["outcome"], "reason": t["reason"]}
                for rule_id in ("R-PART", "R-PLANT", "R-PROOF", "R-DATES")
                for t in [c["tests"][rule_id]]
                if t["outcome"] != "pass"
            ],
        })

    if chosen is not None:
        chosen_tests = chosen["tests"]
        tests["R-PART"] = chosen_tests["R-PART"]
        tests["R-PLANT"] = chosen_tests["R-PLANT"]
        proof_test = chosen_tests["R-PROOF"]
        proof_test = dict(proof_test)
        proof_test["operands"] = _combine_proof_operands(approval_rows, denial_rows, all_doc_ids, chosen, chosen_tests)
        tests["R-PROOF"] = proof_test
        tests["R-DATES"] = chosen_tests["R-DATES"]
    else:
        tests["R-PART"] = _test(
            "R-PART", "unknown", "missing_approval_record",
            {"required_part_id": component, "approval_part_id": None},
            approval_ids + denial_ids,
        )
        tests["R-PLANT"] = _test(
            "R-PLANT", "unknown", "missing_approval_record",
            {"required_plant_id": destination, "approval_plant_id": None,
             "required_site_id": site_id, "approval_site_id": None},
            approval_ids + denial_ids,
        )
        if denial_rows:
            proof = _test("R-PROOF", "fail", "denied",
                          {"approval_ids": [], "document_ids": all_doc_ids,
                           "denial_ids": denial_ids, "disputed": 0, "matching_denial_ids": [],
                           "selected_approval_id": None, "selected_document_ids": []},
                          denial_ids)
        else:
            proof = _test("R-PROOF", "unknown", "missing_approval_record",
                          {"approval_ids": [], "document_ids": all_doc_ids,
                           "denial_ids": [], "disputed": 0, "matching_denial_ids": [],
                           "selected_approval_id": None, "selected_document_ids": []},
                          [])
        tests["R-PROOF"] = proof
        tests["R-DATES"] = _test(
            "R-DATES", "unknown", "missing_approval_record",
            {"approval_id": None, "valid_from": None, "valid_to": None,
             "as_of": as_of, "promised_date": promised,
             "require_through_delivery": int(policy["require_through_delivery"]),
             "window_start_inclusive": int(policy["window_start_inclusive"]),
             "window_end_exclusive": int(policy["window_end_exclusive"])},
            promise_ids,
        )

    # R-CAPACITY
    capacity = bundle.get("capacity_by_route", {}).get(route_id)
    req_qty = requirement["quantity"] if requirement else None
    req_unit = requirement["unit"] if requirement else None
    unit = req_unit if requirement else (capacity["unit"] if capacity else None)
    cap_ops = {
        "required_units": req_qty,
        "confirmed_units": capacity["confirmed_units"] if capacity else None,
        "unit": unit,
    }
    cap_support = [capacity["commitment_id"]] if capacity else []
    if req_qty is None:
        outcome, reason = "unknown", "missing_requirement"
    elif capacity is None:
        outcome, reason = "unknown", "missing_capacity_commitment"
    elif capacity.get("site_id") != site_id:
        outcome, reason = "fail", "wrong_site"
    elif capacity.get("unit") != req_unit:
        outcome, reason = "fail", "unit_mismatch"
    elif capacity["confirmed_units"] < req_qty:
        outcome, reason = "fail", "insufficient_capacity"
    else:
        outcome, reason = "pass", "capacity_sufficient"
    tests["R-CAPACITY"] = _test("R-CAPACITY", outcome, reason, cap_ops, cap_support)

    # R-DELIVERY
    deliv_ops = {
        "promised_date": delivery["promised_date"] if delivery else None,
        "due_date": order["due_date"] if order else None,
    }
    deliv_support = promise_ids
    if delivery is None or not delivery.get("promised_date"):
        outcome, reason = "unknown", "missing_delivery_promise"
    elif delivery.get("site_id") != site_id:
        outcome, reason = "fail", "wrong_site"
    elif order is None or not order.get("due_date"):
        outcome, reason = "unknown", "missing_due_date"
    elif delivery["promised_date"] > order["due_date"]:
        outcome, reason = "fail", "late_delivery"
    else:
        outcome, reason = "pass", "delivery_on_time"
    tests["R-DELIVERY"] = _test("R-DELIVERY", outcome, reason, deliv_ops, deliv_support)

    ordered_tests = [tests[rid] for rid in RULE_ORDER]
    outcomes = [t["outcome"] for t in ordered_tests]
    if "fail" in outcomes:
        verdict = "fail"
    elif "unknown" in outcomes:
        verdict = "unknown"
    else:
        verdict = "pass"
    return {
        "route_id": route_id,
        "alias": route["alias"],
        "site_id": site_id,
        "verdict": verdict,
        "winning": verdict == "pass",
        "tests": ordered_tests,
        "approval_candidates": public_candidates,
    }


def evaluate_bundle(bundle, as_of):
    register = bundle.get("register", {})
    candidate_ids = list(register.get("candidate_route_ids", []))
    routes_by_id = {r["route_id"]: r for r in bundle.get("routes", [])}
    order = bundle.get("order")
    requirements = bundle.get("requirements_by_part", {})
    policy = bundle["policy"]

    evaluations = []
    for route_id in sorted(candidate_ids):
        route = routes_by_id.get(route_id)
        if route is None:
            continue
        requirement = requirements.get(route["component_part_id"])
        evaluations.append(_evaluate_route(route, bundle, as_of, policy, order, requirement))

    verdicts = {ev["route_id"]: ev["verdict"] for ev in evaluations}
    covering = sorted(ev["site_id"] for ev in evaluations if ev["verdict"] == "pass")
    any_pass = any(ev["verdict"] == "pass" for ev in evaluations)
    any_unknown = any(ev["verdict"] == "unknown" for ev in evaluations)
    register_complete = bool(register.get("present")) and bool(register.get("complete"))
    coverage = decide_coverage(any_pass, any_unknown, register_complete)
    return {
        "route_evaluations": evaluations,
        "route_verdicts": verdicts,
        "covering_site_ids": covering,
        "coverage_inputs": {
            "any_pass": any_pass,
            "any_unknown": any_unknown,
            "register_complete": register_complete,
        },
        "coverage": coverage,
        "conditions": [dict(t, route_id=ev["route_id"]) for ev in evaluations for t in ev["tests"]],
    }
