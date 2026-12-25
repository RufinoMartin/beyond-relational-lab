"""Reproducible run generator: evaluates every state with every method and writes the evidence package."""
import argparse
import copy
import hashlib
import json
import shutil
import sqlite3
import sys
import time
from pathlib import Path

from src import a1, policy, semantics
from src.a2_sql import A2SqlEngine
from src.engine import METHODS, canonical_core, evaluate_case
from src.fixtures import (
    DATA_DIR, build_all_states, load_opening, load_scenario_defs, load_workloads,
)
from src.paths import MAX_DEPTH, MAX_ROWS
from src.querylog import QueryLogger
from src.snapshot import build_snapshot
from experiments.workloads import run_workloads


class RunError(RuntimeError):
    pass


def _dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")


def _sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _line_count(paths):
    return sum(len(Path(p).read_text(encoding="utf-8").splitlines()) for p in paths)


def _predicate_list_occurrences(files):
    count = 0
    for path in files:
        text = Path(path).read_text(encoding="utf-8")
        count += text.count("predicate IN (")
    return count


def _model_inventory(state):
    conn = a1.build_db(state)
    try:
        a1_counts = {}
        for row in conn.execute("SELECT type, COUNT(*) FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' GROUP BY type ORDER BY type"):
            a1_counts[row[0]] = row[1]
    finally:
        conn.close()
    engine = A2SqlEngine(state)
    try:
        a2_counts = {}
        for row in engine.conn.execute("SELECT type, COUNT(*) FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' GROUP BY type ORDER BY type"):
            a2_counts[row[0]] = row[1]
    finally:
        engine.close()
    return {"a1_sql": a1_counts, "a2_sql": a2_counts}


def _result_map(results_by_method):
    return {
        method: {entry["case_id"]: entry["result"] for entry in payload["results"]}
        for method, payload in results_by_method.items()
    }


def _route_tests(result, route_id):
    for ev in result["route_evaluations"]:
        if ev["route_id"] == route_id:
            return {t["rule_id"]: t for t in ev["tests"]}
    return {}


def result_delta(base, changed):
    """Compare two comparable result mappings and report every changed case and field."""
    changed_cases = []
    fields_by_case = {}
    for key in sorted(set(base) | set(changed)):
        if base.get(key) == changed.get(key):
            continue
        changed_cases.append(key)
        if isinstance(base.get(key), dict) and isinstance(changed.get(key), dict):
            fields = sorted(
                field for field in set(base[key]) | set(changed[key])
                if base[key].get(field) != changed[key].get(field)
            )
            if fields:
                fields_by_case[key] = fields
    return {
        "changed_cases": changed_cases,
        "changed_count": len(changed_cases),
        "changed_fields_by_case": fields_by_case,
    }


def _decision_summary(result):
    if result.get("access") == "denied":
        return {"access": "denied"}
    return {
        "coverage": result["coverage"],
        "exposed": result["exposed"],
        "impact_paths": result["impact_paths"],
        "distinct_exposed_orders": result["distinct_exposed_orders"],
        "covering_sites": result["covering_sites"],
        "route_verdicts": dict(result["route_verdicts"]),
        "route_outcomes": {
            ev["route_id"]: {t["rule_id"]: f"{t['outcome']}:{t['reason']}" for t in ev["tests"]}
            for ev in result["route_evaluations"]
        },
    }


def _policy_toggle_observation(states):
    base_summary = {}
    changed_summary = {}
    for sid in sorted(states):
        for target, policy_id in ((base_summary, "decision"), (changed_summary, "through_delivery")):
            state = copy.deepcopy(states[sid])
            state["context"]["policy_id"] = policy_id
            result = evaluate_case(state, "a2_sql")
            target[sid] = _decision_summary(result)
    delta = result_delta(base_summary, changed_summary)
    decision_fields = (
        "coverage", "exposed", "impact_paths", "distinct_exposed_orders",
        "covering_sites", "route_verdicts",
    )
    base_decisions = {sid: {k: v for k, v in summary.items() if k in decision_fields}
                      for sid, summary in base_summary.items()}
    changed_decisions = {sid: {k: v for k, v in summary.items() if k in decision_fields}
                         for sid, summary in changed_summary.items()}
    decision_delta = result_delta(base_decisions, changed_decisions)
    return {
        "inputs": {
            "state_set": "all supported states",
            "state_count": len(states),
            "base_policy": "decision",
            "changed_policy": "through_delivery",
            "method": "a2_sql",
            "fields_compared": [
                "coverage", "exposed", "impact_paths", "distinct_exposed_orders",
                "covering_sites", "route_verdicts", "route_outcomes",
            ],
            "note": "Each side is a separate evaluation of the same fixed states with only the policy_id context toggled.",
        },
        "changed_cases": delta["changed_cases"],
        "changed_count": delta["changed_count"],
        "changed_fields_by_case": delta["changed_fields_by_case"],
        "decision_changed_cases": decision_delta["changed_cases"],
        "decision_changed_count": decision_delta["changed_count"],
        "decision_changed_fields_by_case": decision_delta["changed_fields_by_case"],
    }


def _build_a_comparison(states, results_by_method, scenario_defs):
    rm = _result_map(results_by_method)
    differences = []
    for sid in sorted(states):
        left = canonical_core(rm["a1_sql"][sid])
        right = canonical_core(rm["a2_sql"][sid])
        if left != right:
            differences.append({"case_id": sid})

    t02 = states["T02"]
    t03 = states["T03"]
    t04 = states["T04"]
    t05 = states["T05"]
    t09 = states["T09"]
    t11 = states["T11"]
    t12 = states["T12"]
    t13 = states["T13"]
    t20 = states["T20"]
    t21 = states["T21"]

    r = rm["a2_sql"]
    m05 = _route_tests(r["T05"], "M")
    m13 = _route_tests(r["T13"], "M")
    m04 = _route_tests(r["T04"], "M")
    m03 = _route_tests(r["T03"], "M")
    m_path = next(p for p in r["T09"]["structural_paths"] if p["alias"] == "M")

    a1_db = a1.build_db(t21)
    try:
        feed_rows = a1_db.execute("SELECT feed_id, supplier_stated, resolved_site_id FROM v_site_feed_resolved ORDER BY feed_id").fetchall()
    finally:
        a1_db.close()
    role_feed = [b for b in semantics.resolve_role_bindings(t21) if b["role_id"] == "site_feed_supplier"]

    a1_files = [
        Path(__file__).resolve().parent.parent / "src" / "sql" / "a1_schema.sql",
        Path(__file__).resolve().parent.parent / "src" / "sql" / "a1_eval.sql",
        Path(__file__).resolve().parent.parent / "src" / "a1.py",
    ]
    a2_files = [
        Path(__file__).resolve().parent.parent / "src" / "sql" / "a2_schema.sql",
        Path(__file__).resolve().parent.parent / "src" / "semantics.py",
        Path(__file__).resolve().parent.parent / "src" / "a2_model.py",
        Path(__file__).resolve().parent.parent / "src" / "policy.py",
        Path(__file__).resolve().parent.parent / "src" / "a2_sql.py",
        Path(__file__).resolve().parent.parent / "src" / "a2_python.py",
    ]

    feed_resolved_both = (
        len(feed_rows) == 1 and feed_rows[0][2] == "TW01"
        and len(role_feed) == 1 and role_feed[0]["resolved_id"] == "TW01"
    )

    false_checks = [
        {
            "id": "t12_ownership_is_not_supply",
            "description": "G008 ownership/operator chain creates no supply route, qualification or coverage.",
            "passed": (
                r["T12"]["coverage"] == "at_risk"
                and all(p["origin"] != "G008" for p in r["T12"]["structural_paths"])
                and all(e["subject_id"] != "G008" and e["object_id"] != "G008" for e in t12["edges"])
                and any(o["parent_entity_id"] == "G008" and o["child_entity_id"] == "V104" for o in t12["ownership"])
            ),
        },
        {
            "id": "t21_site_feed_not_new_supplier_or_route",
            "description": "site_feed supplier=S201 resolves through the existing S201->TW01 crosswalk; counts unchanged from T03.",
            "passed": (
                len(t21["routes"]) == len(t03["routes"])
                and len(t21["sites"]) == len(t03["sites"])
                and len(t21["legal_entities"]) == len(t03["legal_entities"])
                and feed_resolved_both
                and r["T21"]["covering_sites"] == "MY02"
            ),
        },
        {
            "id": "t09_my02_does_not_use_x17",
            "description": "Route M has its own site-specific supply facts and never traverses X17/TW01.",
            "passed": (
                "X17" not in m_path["nodes"] and "TW01" not in m_path["nodes"]
                and [e["edge_id"] for e in t09["edges"] if e["route_id"] == "M"] == ["E-M-01"]
            ),
        },
        {
            "id": "t11_same_display_name_not_merged",
            "description": "V105 shares V104's display name but remains a distinct identity with no mapping.",
            "passed": (
                len(t11["legal_entities"]) == len(t03["legal_entities"]) + 1
                and next(e for e in t11["legal_entities"] if e["entity_id"] == "V104")["name"]
                == next(e for e in t11["legal_entities"] if e["entity_id"] == "V105")["name"]
                and not any(a["site_id"] == "V105" for a in t11["site_aliases"])
            ),
        },
        {
            "id": "t05_missing_proof_not_expiry",
            "description": "Removing the supporting document yields an evidence gap at the in-window date; dates still pass.",
            "passed": (
                t05["context"]["as_of"] == "2027-01-31"
                and m05["R-PROOF"]["outcome"] == "unknown"
                and m05["R-PROOF"]["reason"] == "missing_approval_document"
                and m05["R-DATES"]["outcome"] == "pass"
                and r["T05"]["coverage"] == "unknown"
            ),
        },
        {
            "id": "t13_dispute_is_not_definitive_denial",
            "description": "Equal-authority contradiction is unresolved, not at_risk.",
            "passed": (
                m13["R-PROOF"]["outcome"] == "unknown"
                and m13["R-PROOF"]["reason"] == "disputed_approval"
                and r["T13"]["coverage"] == "unknown"
            ),
        },
        {
            "id": "t02_availability_is_a_separate_fact",
            "description": "TW01 inability is an explicit availability fact; T20 keeps the same exposure with TW01 explicitly able.",
            "passed": (
                next(a for a in t02["site_availability"] if a["site_id"] == "TW01")["available"] == 0
                and [d["site_id"] for d in t20["disruptions"]] == ["JP01"]
                and next(a for a in t20["site_availability"] if a["site_id"] == "TW01")["available"] == 1
                and r["T20"]["exposed"] == 1 and r["T20"]["coverage"] == "covered"
            ),
        },
        {
            "id": "t20_exposure_does_not_imply_failure",
            "description": "An exposed order can still be covered by another route or a reachable site.",
            "passed": r["T20"]["exposed"] == 1 and r["T20"]["coverage"] == "covered" and r["T03"]["exposed"] == 1 and r["T03"]["coverage"] == "covered",
        },
        {
            "id": "t04_boundary_flip_isolated_to_date",
            "description": "T03 and T04 facts are identical except as_of; the approval window flip is exclusive-end only.",
            "passed": (
                all(t03[coll] == t04[coll] for coll in ("routes", "edges", "approvals", "approval_documents",
                    "capacity_commitments", "delivery_promises", "site_availability", "disruptions",
                    "register_statements", "register_candidates"))
                and m03["R-DATES"]["outcome"] == "pass"
                and m04["R-DATES"]["outcome"] == "fail"
                and m04["R-DATES"]["reason"] == "exclusive_end"
            ),
        },
        {
            "id": "empty_complete_roster_is_negative_evidence",
            "description": "Complete empty candidate roster yields at_risk rather than unknown.",
            "passed": rm["a2_sql"]["X01"]["coverage"] == "at_risk" and rm["a2_sql"]["X01"]["route_evaluations"] == [],
        },
        {
            "id": "missing_register_is_not_empty_roster",
            "description": "Absent register statement is unknown, not at_risk.",
            "passed": rm["a2_sql"]["X02"]["coverage"] == "unknown" and not rm["a2_sql"]["X02"]["register"]["present"],
        },
        {
            "id": "refusal_does_not_reveal_world",
            "description": "Restricted viewer projection is identical on contrasting underlying facts.",
            "passed": r["T15"] == {"access": "denied"} and rm["a2_sql"]["X04"] == {"access": "denied"},
        },
    ]

    predicate_occurrences = _predicate_list_occurrences(a1_files)
    a2_shared_files = [
        Path(__file__).resolve().parent.parent / "src" / "semantics.py",
        Path(__file__).resolve().parent.parent / "src" / "a2_model.py",
        Path(__file__).resolve().parent.parent / "src" / "policy.py",
        Path(__file__).resolve().parent.parent / "src" / "rules.py",
    ]
    a2_sql_path_files = [
        Path(__file__).resolve().parent.parent / "src" / "sql" / "a2_schema.sql",
        Path(__file__).resolve().parent.parent / "src" / "a2_sql.py",
    ]
    a2_python_files = [
        Path(__file__).resolve().parent.parent / "src" / "a2_python.py",
    ]
    policy_observation = _policy_toggle_observation(states)
    t03_core = canonical_core(rm["a2_sql"]["T03"])
    t21_core = canonical_core(rm["a2_sql"]["T21"])
    feed_changed_fields = sorted(
        key for key in set(t03_core) | set(t21_core) if t03_core.get(key) != t21_core.get(key)
    )
    t21_definition = next((s for s in scenario_defs if s.get("id") == "T21"), {})
    site_feed_observation = {
        "from": "T03",
        "to": "T21",
        "inputs": {
            "from_state": "T03",
            "to_state": "T21",
            "method": "a2_sql",
            "target_state_input_changes": copy.deepcopy(t21_definition.get("changes", [])),
            "note": "Separate evaluations of the two built states; the target state differs from T03 only by the listed site_feed and source_record data rows.",
        },
        "changed_fields": feed_changed_fields,
        "base_mapping_outputs": copy.deepcopy(rm["a2_sql"]["T03"].get("mapping_outputs", [])),
        "changed_mapping_outputs": copy.deepcopy(rm["a2_sql"]["T21"].get("mapping_outputs", [])),
        "base_unmapped_items": copy.deepcopy(rm["a2_sql"]["T03"].get("unmapped_items", [])),
        "changed_unmapped_items": copy.deepcopy(rm["a2_sql"]["T21"].get("unmapped_items", [])),
    }
    manual_inventory = {
        "unit": "source text lines counted from the checked-out files; manual inventory, not a timing or maintenance-cost measurement",
        "a1_sql_lines": _line_count(a1_files),
        "a2_shared_semantics_policy_lines": _line_count(a2_shared_files),
        "a2_sql_path_lines": _line_count(a2_sql_path_files),
        "a2_python_traversal_lines": _line_count(a2_python_files),
        "scope_files": {
            "a1_sql": [p.name for p in a1_files],
            "a2_shared_semantics_policy": [p.name for p in a2_shared_files],
            "a2_sql_path": [p.name for p in a2_sql_path_files],
            "a2_python_traversal": [p.name for p in a2_python_files],
        },
    }

    return {
        "schema_version": "a-comparison-v1",
        "methods": ["a1_sql", "a2_sql"],
        "agreement": {
            "cases_compared": len(states),
            "agree": len(states) - len(differences),
            "differences": differences,
            "fields_compared": "canonical_core: exposure, paths, coverage, route tests with operands/reasons/supporting ids, mapping outputs, unmapped items, diagnostics, bounds",
        },
        "counting_units": {
            "rule_copy": "an executable predicate location that can independently diverge; calls and shared evaluator use are not counted",
            "mapping_location": "a named file/view/table row that resolves a source token to a canonical identity",
            "edit": "a named file change or data-row change",
            "time": "wall-clock time not measured; no time claim is made",
        },
        "model_inventory": _model_inventory(t03),
        "vocabulary_locations": {
            "a1_sql_material_predicate_lists": predicate_occurrences,
            "a1_sql_extra_label_map": len(a1.A1_PREDICATE_LABELS),
            "a2_relation_type_catalog_rows": len(semantics.RELATION_TYPES),
            "note": "A1 repeats the material predicate list in SQL CHECK/CTE text and a label map; A2 has one relation_type catalog consumed by SQL loading, Python traversal and evidence projection.",
        },
        "change_exercise": {
            "time": "unmeasured",
            "scope": "Fixture toggles evaluated as separate comparable runs; code-size counts are manual inventory, not measured maintenance cost.",
            "observations": {
                "policy_toggle_all_states": policy_observation,
                "site_feed_toggle_t03_to_t21": site_feed_observation,
            },
            "manual_inventory": manual_inventory,
        },
        "false_implication_checks": false_checks,
        "shared_code": [
            "src/fixtures.py (loading, scenario inheritance, validation)",
            "src/rules.py + src/semantics.py (rule metadata and explicit semantic catalog)",
            "src/access.py (visibility-first projection)",
            "src/paths.py + src/engine.py (result assembly, dispatch, canonical parity comparison)",
            "src/snapshot.py (shared evidence projection)",
            "tests/ harness and scenario data",
        ],
        "distinct_implementation": {
            "a1_sql": "Conventional normalised schema with FKs/CHECKs; qualification predicates, coverage partition and path recursion are SQL views/queries; snapshot vocabulary has its own label map.",
            "a2_sql": "Explicit identity kinds, contextual roles, source mappings, relation types (material flag), policy versions/rules; SQL recursive traversal reads the relation_type catalog; qualification is the shared Python policy evaluator over typed facts.",
            "blind_spots": "Shared fixture loader and snapshot projection mean both share loader/validation bugs; shared policy evaluator for A2 SQL and A2 Python means policy bugs are not independently tested there; A1 SQL predicates are independently implemented.",
        },
        "star_schema_counterexample": (
            "A stable monthly single-source sales report (one fact table with conformed date, product and region dimensions, "
            "no identity ambiguity across source systems, no contextual roles and no dated policy versions) is better served by "
            "a conventional star schema: an explicit semantic layer would add mapping and governance cost without changing any "
            "decision. The semantic model is justified here only by cross-source identity, contextual roles and policy/evidence questions."
        ),
        "conclusion": (
            "No semantic benefit was demonstrated on the verdicts: both models agree on all states. A2 consolidates the "
            "predicate vocabulary into one catalog and shares it across SQL loading, both execution paths and evidence "
            "projection, at the cost of more declaration tables and code. A1 is shorter and simpler for direct SQL "
            "consumers. The result is an honest tie on outcomes; maintenance advantage is not measured, and timing is unmeasured."
        ),
    }


def _build_transitions(states, scenario_defs):
    state_ids = sorted(states)
    state_map = {
        sid: {
            "base": states[sid].get("base"),
            "change_note": states[sid].get("change_note", ""),
            "snapshot": f"snapshots/{sid}.json",
        }
        for sid in state_ids
    }
    transitions = []
    for definition in scenario_defs:
        if definition["base"] != "opening":
            transitions.append({
                "from": definition["base"],
                "to": definition["id"],
                "label": definition.get("change_note", ""),
                "valid": True,
            })
    transitions.extend([
        {"from": "T04", "to": "T03", "label": "restore 31 January", "valid": True},
        {"from": "T07", "to": "T03", "label": "restore capacity 100", "valid": True},
        {"from": "T22", "to": "T21", "label": "switch policy back to decision", "valid": True},
        {"from": "T03", "to": "T03", "label": "no-op control", "valid": True, "noop": True},
    ])
    transitions.sort(key=lambda t: (t["from"], t["to"], t["label"]))
    invalid = [
        {
            "from": "T04",
            "to": "T05",
            "valid": False,
            "reason": "T05 starts at T03; an expired state must not be carried into the missing-proof control",
        }
    ]
    return {
        "schema_version": "transitions-v1",
        "states": state_map,
        "transitions": transitions,
        "invalid_transitions": invalid,
    }


def _build_catalogue(fixture, scenario_defs):
    return {
        "schema_version": "catalogue-v1",
        "fixture_version": fixture["fixture_version"],
        "note": "Original synthetic source rows, mappings, scenario changes, relationship direction and evidence references. No expected verdicts.",
        "source_records": fixture["source_records"],
        "identities": {
            "legal_entities": fixture["legal_entities"],
            "sites": fixture["sites"],
            "site_aliases": fixture["site_aliases"],
            "ownership": fixture["ownership"],
            "parts": fixture["parts"],
            "orders": fixture["orders"],
            "order_requirements": fixture["order_requirements"],
        },
        "relationship_direction": [
            {
                "predicate": row["predicate"],
                "label": row["label"],
                "domain_kind": row["domain_kind"],
                "range_kind": row["range_kind"],
                "material": row["material"],
                "direction_text": row["direction_text"],
            }
            for row in semantics.RELATION_TYPES
        ],
        "policies": fixture["policies"],
        "viewers": fixture["viewers"],
        "scenarios": [
            {
                "state_id": s["id"],
                "base": s["base"],
                "change_note": s.get("change_note", ""),
                "changes": s.get("changes", []),
            }
            for s in scenario_defs
        ],
    }


def run(out_dir):
    started = time.perf_counter()
    out = Path(out_dir)
    if out.exists():
        if any(out.iterdir()):
            raise RunError("output directory exists and is not empty; use a fresh path")
    else:
        out.mkdir(parents=True)

    fixture = load_opening()
    scenario_defs = load_scenario_defs()
    workloads_doc = load_workloads()
    states = build_all_states()
    state_ids = sorted(states)

    input_dir = out / "inputs"
    input_dir.mkdir(parents=True, exist_ok=True)
    for name in ("fixture.json", "scenarios.json", "workloads.json"):
        shutil.copyfile(DATA_DIR / name, input_dir / name)

    results_by_method = {}
    queries_by_method = {}
    snapshots_by_method = {}
    snapshots_canonical = {}

    for method in METHODS:
        logger = QueryLogger()
        entries = []
        for sid in state_ids:
            state = states[sid]
            result = evaluate_case(state, method, logger=logger)
            if result.get("access") == "denied":
                result = {"access": "denied"}
                snapshot = {"access": "denied"}
            else:
                refs = [
                    f"queries/{method}.json#{e['query_id']}"
                    for e in logger.entries
                    if e["query_id"].startswith(sid + ":")
                ]
                result = dict(result)
                result["query_refs"] = refs
                snapshot = build_snapshot(state, result)
                snapshot["query_refs"] = refs
            entries.append({
                "case_id": sid,
                "method": method,
                "verification_status": "pending_key_check",
                "errors": [],
                "result": result,
            })
            snapshots_by_method[(method, sid)] = snapshot
            if method == "a2_sql":
                snapshots_canonical[sid] = snapshot
        results_by_method[method] = {
            "schema_version": "results-v1",
            "method": method,
            "results": entries,
        }
        queries_by_method[method] = {
            "schema_version": "queries-v1",
            "method": method,
            "note": "Executed SQL statements from this run; bind parameters, columns and returned rows are recorded. Python traversal executes no SQL.",
            "entries": logger.entries,
        }

    for method in METHODS:
        _dump(out / "results" / f"{method}.json", results_by_method[method])
        _dump(out / "queries" / f"{method}.json", queries_by_method[method])
    for sid in state_ids:
        _dump(out / "snapshots" / f"{sid}.json", snapshots_canonical[sid])
        for method in METHODS:
            _dump(out / "snapshots_by_method" / method / f"{sid}.json", snapshots_by_method[(method, sid)])

    workload_logger = QueryLogger()
    workload_artifact = run_workloads(states=states, workloads_doc=workloads_doc, logger=workload_logger)
    _dump(out / "queries" / "workloads.json", {
        "schema_version": "queries-v1",
        "method": "workload_sql",
        "note": "Executed SQL statements for B workload comparisons.",
        "entries": workload_logger.entries,
    })
    _dump(out / "comparison" / "b_workload.json", workload_artifact)

    a_comparison = _build_a_comparison(states, results_by_method, scenario_defs)
    _dump(out / "comparison" / "a_comparison.json", a_comparison)

    rm = _result_map(results_by_method)
    parity_differences = []
    for sid in state_ids:
        cores = {m: canonical_core(rm[m][sid]) for m in METHODS}
        if not (cores["a1_sql"] == cores["a2_sql"] == cores["a2_python"]):
            parity_differences.append({"case_id": sid})
    _dump(out / "comparison" / "method_parity.json", {
        "schema_version": "method-parity-v1",
        "methods": list(METHODS),
        "cases_compared": len(state_ids),
        "differences": parity_differences,
        "agree": not parity_differences,
    })

    coverage_rows = []
    for combo in a1.coverage_rule_rows():
        coverage_rows.append(combo)
    python_rows = []
    for any_pass in (0, 1):
        for any_unknown in (0, 1):
            for complete in (0, 1):
                python_rows.append({
                    "any_pass": any_pass,
                    "any_unknown": any_unknown,
                    "complete": complete,
                    "coverage": policy.decide_coverage(bool(any_pass), bool(any_unknown), bool(complete)),
                })
    _dump(out / "comparison" / "coverage_table.json", {
        "schema_version": "coverage-table-v1",
        "a1_sql": coverage_rows,
        "a2_python": python_rows,
    })

    _dump(out / "transitions.json", _build_transitions(states, scenario_defs))
    _dump(out / "fixtures" / "catalogue.json", _build_catalogue(fixture, scenario_defs))

    manifest = {
        "schema_version": "run-v1",
        "fixture_version": fixture["fixture_version"],
        "methods": list(METHODS),
        "supported_cases": state_ids,
        "inputs": {
            name: _sha_file(input_dir / name)
            for name in ("fixture.json", "scenarios.json", "workloads.json")
        },
        "parameters": {
            "max_depth": MAX_DEPTH,
            "max_rows": MAX_ROWS,
            "as_of_default": fixture["defaults"]["as_of"],
            "policy_versions": sorted(p["policy_id"] for p in fixture["policies"]),
            "path_algorithm": "path-local visited simple paths; bounded depth/rows; cycle rows canonicalised",
            "duplicate_semantics": "path-local membership prevents repeated nodes; duplicate node sequences deduped; parallel edge routes not merged",
            "fixed_seed": "not applicable: no randomness",
        },
        "result_digests": {
            method: _sha_file(out / "results" / f"{method}.json") for method in METHODS
        },
        "volatile_files": ["environment.json", "volatile.json"],
        "volatile_note": "environment.json and volatile.json are run metadata excluded from deterministic replay comparison.",
    }
    files = {}
    for path in sorted(out.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(out).as_posix()
        if rel in ("manifest.json", "environment.json", "volatile.json"):
            continue
        files[rel] = _sha_file(path)
    manifest["files"] = files
    _dump(out / "manifest.json", manifest)

    _dump(out / "environment.json", {
        "python_version": sys.version.split()[0],
        "python_implementation": sys.implementation.name,
        "sqlite_version": sqlite3.sqlite_version,
    })
    _dump(out / "volatile.json", {
        "elapsed_seconds": round(time.perf_counter() - started, 6),
    })
    return {"cases": len(state_ids), "methods": list(METHODS)}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Generate a reproducible Beyond Relational pilot run.")
    parser.add_argument("--out", required=True, help="fresh output directory, e.g. output/run-a")
    args = parser.parse_args(argv)
    try:
        summary = run(args.out)
    except RunError as exc:
        print(f"RUN ERROR: {exc}", file=sys.stderr)
        return 2
    print(f"RUN OK: {summary['cases']} states x {len(summary['methods'])} methods written to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
