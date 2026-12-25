"""Method dispatch and canonical comparison projection."""
from . import a1
from .a2_python import A2PythonEngine
from .a2_sql import A2SqlEngine

METHODS = ("a1_sql", "a2_sql", "a2_python")


def evaluate_case(state, method, logger=None):
    if method == "a1_sql":
        return a1.evaluate_case(state, logger=logger)
    if method == "a2_sql":
        engine = A2SqlEngine(state, logger=logger)
        try:
            return engine.evaluate()
        finally:
            engine.close()
    if method == "a2_python":
        return A2PythonEngine(state, logger=logger).evaluate()
    raise ValueError(f"unknown method {method}")


def _canonical_evaluations(evaluations):
    out = []
    for ev in evaluations:
        tests = []
        for t in ev["tests"]:
            tests.append({
                "rule_id": t["rule_id"],
                "condition": t["condition"],
                "operator": t["operator"],
                "unit": t["unit"],
                "outcome": t["outcome"],
                "reason": t["reason"],
                "operands": t["operands"],
                "supporting_row_ids": list(t["supporting_row_ids"]),
            })
        out.append({
            "route_id": ev["route_id"],
            "alias": ev["alias"],
            "site_id": ev["site_id"],
            "verdict": ev["verdict"],
            "winning": ev["winning"],
            "tests": tests,
        })
    return out


def canonical_core(result):
    """Method-independent business result used for parity checks (excludes query metadata)."""
    if result.get("access") == "denied" or result == {"access": "denied"}:
        return {"access": "denied"}
    keys = [
        "exposed", "impact_paths", "distinct_exposed_orders", "coverage",
        "covering_sites", "covering_site_ids", "route_verdicts", "structural_paths",
        "impact_paths_detail", "coverage_paths", "cycle_witness", "disruptions",
        "register", "coverage_inputs", "diagnostics", "paths_bounds",
        "mapping_outputs", "unmapped_items",
    ]
    out = {"access": "allow"}
    for key in keys:
        out[key] = result.get(key)
    out["route_evaluations"] = _canonical_evaluations(result["route_evaluations"])
    return out
