"""B-experiment workload comparisons (A2 SQL recursion vs A2 Python adjacency)."""
from src.a2_python import A2PythonEngine
from src.a2_sql import A2SqlEngine
from src.engine import canonical_core
from src.fixtures import build_all_states, build_workload_state, load_workloads
from src.querylog import QueryLogger


def _node_sequences(paths):
    return [p["nodes"] for p in paths]


def _run_update_sequence(engine_cls, states):
    engine = engine_cls(states["T03"])
    fresh_engines = []
    try:
        base = engine.evaluate()
        noop = engine.evaluate()

        engine.set_context(as_of="2027-02-01")
        refreshed_t04 = engine.evaluate()
        fresh_t04_engine = engine_cls(states["T04"])
        fresh_engines.append(fresh_t04_engine)
        fresh_t04 = fresh_t04_engine.evaluate()
        date_flip = {
            "refreshed_equals_fresh": canonical_core(refreshed_t04) == canonical_core(fresh_t04),
            "refreshed_coverage": refreshed_t04["coverage"],
            "fresh_coverage": fresh_t04["coverage"],
        }

        engine.set_context(as_of="2027-01-31")
        reverted_date = engine.evaluate()
        date_flip["reverted_equals_base"] = canonical_core(reverted_date) == canonical_core(base)

        engine.set_capacity("C-077", 99)
        cap_99 = engine.evaluate()
        fresh_t07_engine = engine_cls(states["T07"])
        fresh_engines.append(fresh_t07_engine)
        fresh_t07 = fresh_t07_engine.evaluate()
        cap_update = {
            "capacity_99_equals_fresh": canonical_core(cap_99) == canonical_core(fresh_t07),
            "coverage_at_99": cap_99["coverage"],
            "fresh_coverage_at_99": fresh_t07["coverage"],
        }

        engine.set_capacity("C-077", 100)
        cap_restored = engine.evaluate()
        fresh_t03_engine = engine_cls(states["T03"])
        fresh_engines.append(fresh_t03_engine)
        fresh_t03 = fresh_t03_engine.evaluate()
        cap_update["capacity_100_equals_fresh"] = canonical_core(cap_restored) == canonical_core(fresh_t03)
        cap_update["coverage_restored"] = cap_restored["coverage"]

        return {
            "noop_equals_base": canonical_core(noop) == canonical_core(base),
            "noop_equals_fresh": canonical_core(base) == canonical_core(fresh_t03),
            "date_transition": date_flip,
            "capacity_transition": cap_update,
        }
    finally:
        engine.close()
        for fresh_engine in fresh_engines:
            fresh_engine.close()


def run_workloads(states=None, workloads_doc=None, logger=None):
    states = states if states is not None else build_all_states()
    workloads_doc = workloads_doc if workloads_doc is not None else load_workloads()
    logger = logger if logger is not None else QueryLogger()
    chain = workloads_doc["deeper_chain"]
    params = workloads_doc["parameters"]
    max_depth = int(params["max_depth"])
    max_rows = int(params["max_rows"])
    ws = build_workload_state(workloads_doc)

    checks = []

    def add(check_id, sql_value, py_value, equal, expected=None):
        entry = {"check": check_id, "sql": sql_value, "python": py_value, "equal": bool(equal)}
        if expected is not None:
            entry["expected"] = expected
        checks.append(entry)

    sql_ws = A2SqlEngine(ws, logger=logger)
    py_ws = A2PythonEngine(ws)
    try:
        open_sql = sql_ws.discover_paths("W-OUT", chain["as_of_open"], max_depth=max_depth, max_rows=max_rows, query_tag="workload:deeper_chain_open")
        open_py = py_ws.discover_paths("W-OUT", chain["as_of_open"], max_depth=max_depth, max_rows=max_rows)
        seq_sql = _node_sequences(open_sql["simple_paths"])
        seq_py = _node_sequences(open_py["simple_paths"])
        expected_open = [chain["expected_nodes_at_2027_01_31"]]
        add("deeper_chain_open", seq_sql, seq_py,
            seq_sql == seq_py == expected_open and chain["off_path_branch_node"] not in str(seq_sql),
            expected_open)
        broken_sql = sql_ws.discover_paths("W-OUT", chain["as_of_broken"], max_depth=max_depth, max_rows=max_rows, query_tag="workload:deeper_chain_broken")
        broken_py = py_ws.discover_paths("W-OUT", chain["as_of_broken"], max_depth=max_depth, max_rows=max_rows)
        seq_sql_b = _node_sequences(broken_sql["simple_paths"])
        seq_py_b = _node_sequences(broken_py["simple_paths"])
        add("deeper_chain_broken", seq_sql_b, seq_py_b,
            seq_sql_b == seq_py_b == chain["expected_nodes_at_2027_07_01"], chain["expected_nodes_at_2027_07_01"])
    finally:
        sql_ws.close()

    for cid, expected_units in (("T03", 100), ("T07", 99)):
        s = A2SqlEngine(states[cid], logger=logger)
        p = A2PythonEngine(states[cid])
        try:
            sv = s.lookup_capacity("M")
            pv = p.lookup_capacity("M")
            add(f"direct_lookup_{cid.lower()}", sv, pv,
                sv == pv and sv is not None and sv["confirmed_units"] == expected_units,
                {"route_id": "M", "confirmed_units": expected_units})
        finally:
            s.close()

    for cid in ("T09", "T10"):
        s = A2SqlEngine(states[cid], logger=logger)
        p = A2PythonEngine(states[cid])
        try:
            sg = s.group_exposed_orders()
            pg = p.group_exposed_orders()
            add(f"group_aggregation_{cid.lower()}", sg, pg, sg == pg,
                {"grain": "order_id", "rows": [{"order_id": "O-1042", "path_count": 2, "distinct_orders": 1}], "total_distinct_orders": 1})
            sr = s.evaluate()
            pr = p.evaluate()
            equal_core = canonical_core(sr) == canonical_core(pr)
            detail = {
                "impact_paths": [pth["alias"] for pth in sr["impact_paths_detail"]],
                "distinct_exposed_orders": sr["distinct_exposed_orders"],
                "cycle_witness": sr["cycle_witness"],
                "identical_core": equal_core,
            }
            add(f"convergence_cycle_{cid.lower()}", detail, detail,
                equal_core and [pth["alias"] for pth in sr["impact_paths_detail"]] == ["P", "P2"]
                and sr["distinct_exposed_orders"] == 1
                and (sr["cycle_witness"] == [{"nodes": ["X17", "TW01", "X17"], "edges": ["E-02", "E-CYCLE"]}] if cid == "T10" else sr["cycle_witness"] == []))
        finally:
            s.close()

    sql_updates = _run_update_sequence(A2SqlEngine, states)
    py_updates = _run_update_sequence(A2PythonEngine, states)
    add("update_t03_to_t04",
        {"refreshed_equals_fresh": sql_updates["date_transition"]["refreshed_equals_fresh"],
         "reverted_equals_base": sql_updates["date_transition"]["reverted_equals_base"],
         "refreshed_coverage": sql_updates["date_transition"]["refreshed_coverage"]},
        {"refreshed_equals_fresh": py_updates["date_transition"]["refreshed_equals_fresh"],
         "reverted_equals_base": py_updates["date_transition"]["reverted_equals_base"],
         "refreshed_coverage": py_updates["date_transition"]["refreshed_coverage"]},
        sql_updates["date_transition"]["refreshed_equals_fresh"]
        and py_updates["date_transition"]["refreshed_equals_fresh"]
        and sql_updates["date_transition"]["reverted_equals_base"]
        and py_updates["date_transition"]["reverted_equals_base"])
    add("capacity_update_t03_t07_t03",
        {"capacity_99_equals_fresh": sql_updates["capacity_transition"]["capacity_99_equals_fresh"],
         "capacity_100_equals_fresh": sql_updates["capacity_transition"]["capacity_100_equals_fresh"],
         "coverage_sequence": ["covered",
                               sql_updates["capacity_transition"]["coverage_at_99"],
                               sql_updates["capacity_transition"]["coverage_restored"]]},
        {"capacity_99_equals_fresh": py_updates["capacity_transition"]["capacity_99_equals_fresh"],
         "capacity_100_equals_fresh": py_updates["capacity_transition"]["capacity_100_equals_fresh"],
         "coverage_sequence": ["covered",
                               py_updates["capacity_transition"]["coverage_at_99"],
                               py_updates["capacity_transition"]["coverage_restored"]]},
        sql_updates["capacity_transition"]["capacity_99_equals_fresh"]
        and py_updates["capacity_transition"]["capacity_99_equals_fresh"]
        and sql_updates["capacity_transition"]["capacity_100_equals_fresh"]
        and py_updates["capacity_transition"]["capacity_100_equals_fresh"]
        and sql_updates["capacity_transition"]["coverage_at_99"] == "at_risk"
        and sql_updates["capacity_transition"]["coverage_restored"] == "covered")
    add("noop_control",
        {"noop_equals_base": sql_updates["noop_equals_base"], "noop_equals_fresh": sql_updates["noop_equals_fresh"]},
        {"noop_equals_base": py_updates["noop_equals_base"], "noop_equals_fresh": py_updates["noop_equals_fresh"]},
        all([sql_updates["noop_equals_base"], sql_updates["noop_equals_fresh"],
             py_updates["noop_equals_base"], py_updates["noop_equals_fresh"]]))

    return {
        "schema_version": "b-workload-v1",
        "parameters": {
            "methods": ["a2_sql", "a2_python"],
            "max_depth": max_depth,
            "max_rows": max_rows,
            "fixed_seed": "not applicable: deterministic fixture with no randomness",
            "elapsed_time": "unmeasured",
            "shared_policy_evaluator": "src/policy.py",
            "shared_semantics": "src/semantics.py, src/a2_model.py",
            "path_discovery": "SQLite recursive CTE vs Python adjacency DFS (path-local visited)",
        },
        "checks": checks,
        "all_equal": all(c["equal"] for c in checks),
        "scope_note": "Correctness and parity on a tiny synthetic fixture only; not a production performance claim.",
    }
