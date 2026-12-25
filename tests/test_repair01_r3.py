"""R3 regressions: disrupted-site reachability, traversal bounds, duplicate path identity."""
import unittest

import _helpers as H
import repair01_helpers as R
from src.a2_python import A2PythonEngine
from src.a2_sql import A2SqlEngine
from src.engine import METHODS, evaluate_case
from src.snapshot import build_snapshot


def _deep_chain_changes(pairs):
    changes = [
        {"op": "remove", "collection": "edges", "id_field": "edge_id", "id": "E-01"},
    ]
    previous = "JP01"
    for i in range(1, pairs + 1):
        part = f"DP{i}"
        site = f"DS{i}"
        changes.append({"op": "add", "collection": "parts", "row": {
            "part_id": part, "name": f"Deep part {i}", "unit": "units",
            "source_record_id": "SR-PART-X17"}})
        changes.append({"op": "add", "collection": "sites", "row": {
            "site_id": site, "name": f"Deep site {i}", "country": "XX",
            "operator_entity_id": "V107", "source_record_id": "SR-SITE-JP01"}})
        changes.append({"op": "add", "collection": "edges", "row": {
            "edge_id": f"ED{i}-P", "subject_id": previous, "predicate": "produces",
            "object_id": part, "route_id": None, "valid_from": "2026-01-01",
            "valid_to": "2028-01-01", "source_record_id": "SR-EDGE-P-UPSTREAM"}})
        changes.append({"op": "add", "collection": "edges", "row": {
            "edge_id": f"ED{i}-C", "subject_id": part, "predicate": "consumed_at",
            "object_id": site, "route_id": None, "valid_from": "2026-01-01",
            "valid_to": "2028-01-01", "source_record_id": "SR-EDGE-P-UPSTREAM"}})
        previous = site
    changes.append({"op": "add", "collection": "edges", "row": {
        "edge_id": "ED-FINAL", "subject_id": previous, "predicate": "produces",
        "object_id": "X17", "route_id": None, "valid_from": "2026-01-01",
        "valid_to": "2028-01-01", "source_record_id": "SR-EDGE-P-UPSTREAM"}})
    return changes


class R3ReachabilityTests(unittest.TestCase):
    def test_mid_chain_disruption_reaches_order(self):
        state = R.derive("T02", [
            {"op": "update", "collection": "disruptions", "id_field": "disruption_id",
             "id": "DSP-JP01", "set": {"site_id": "TW01", "description": "TW01 outage only"}},
        ], label="U-R3-mid-disruption")
        for method, result in R.evaluate_all(state).items():
            self.assertEqual(result["exposed"], 1, method)
            self.assertEqual(result["impact_paths"], "P", method)
            self.assertEqual(result["distinct_exposed_orders"], 1, method)
            self.assertEqual([p["nodes"] for p in result["impact_paths_detail"]],
                             [["TW01", "C47", "DE01", "O-1042"]], method)
            self.assertEqual([p["alias"] for p in result["structural_paths"]], ["P"], method)

    def test_depth_bound_signals_truncation_and_withholds_negative(self):
        five = R.derive("T02", _deep_chain_changes(5), label="U-R3-depth5")
        for method, result in R.evaluate_all(five).items():
            self.assertEqual(result["exposed"], 1, method)
            self.assertEqual(result["impact_paths"], "P", method)
            self.assertFalse(result["paths_bounds"]["bound_hit"], method)
            self.assertTrue(result["paths_bounds"]["complete"], method)
            self.assertFalse(result["paths_bounds"]["depth_truncated"], method)

        six = R.derive("T02", _deep_chain_changes(6), label="U-R3-depth6")
        for method, result in R.evaluate_all(six).items():
            self.assertTrue(result["paths_bounds"]["bound_hit"], method)
            self.assertFalse(result["paths_bounds"]["complete"], method)
            self.assertTrue(result["paths_bounds"]["depth_truncated"], method)
            self.assertIn("traversal_bound_hit", [d["code"] for d in result["diagnostics"]], method)
            self.assertEqual(result["coverage"], "unknown", method)
            self.assertIsNone(result["exposed"], method)
            self.assertIsNone(result["distinct_exposed_orders"], method)
        snap = build_snapshot(six, evaluate_case(six, "a2_sql"))
        self.assertFalse(snap["reasoning"]["path_bounds"]["complete"])
        self.assertFalse(snap["measures"]["traversal_complete"])
        self.assertTrue(any("bound" in text.lower() or "truncat" in text.lower()
                            for text in snap["reasoning"]["limitations"]))

    def test_minimal_discover_paths_depth_boundary(self):
        state = R.derive("T02", [], label="U-R3-minimal")
        for engine_cls in (A2SqlEngine, A2PythonEngine):
            engine = engine_cls(state)
            try:
                shallow = engine.discover_paths("O-1042", "2027-01-31", max_depth=4)
                self.assertEqual(shallow["simple_paths"], [], engine_cls.__name__)
                self.assertTrue(shallow["bounds"]["bound_hit"], engine_cls.__name__)
                self.assertTrue(shallow["bounds"]["depth_truncated"], engine_cls.__name__)
                self.assertIn("traversal_bound_hit", [d["code"] for d in shallow["diagnostics"]])
                exact = engine.discover_paths("O-1042", "2027-01-31", max_depth=5)
                self.assertEqual([p["nodes"] for p in exact["simple_paths"]],
                                 [["JP01", "X17", "TW01", "C47", "DE01", "O-1042"]], engine_cls.__name__)
                self.assertFalse(exact["bounds"]["bound_hit"], "terminal exactly on boundary is not truncation")
                self.assertTrue(exact["bounds"]["complete"], engine_cls.__name__)
            finally:
                engine.close()

    def test_duplicate_edge_has_same_path_identity_at_both_grains(self):
        state = R.derive("T02", [
            {"op": "add", "collection": "edges", "row": {
                "edge_id": "E-01-DUP", "subject_id": "JP01", "predicate": "produces",
                "object_id": "X17", "route_id": None, "valid_from": "2026-01-01",
                "valid_to": "2028-01-01", "source_record_id": "SR-EDGE-P-UPSTREAM"}},
        ], label="U-R3-duplicate-edge")
        for method in METHODS:
            result = evaluate_case(state, method)
            self.assertEqual(result["impact_paths"], "P", method)
            self.assertEqual(len(result["impact_paths_detail"]), 1, method)
            self.assertEqual(result["distinct_exposed_orders"], 1, method)
        sql_engine = A2SqlEngine(state)
        py_engine = A2PythonEngine(state)
        try:
            gs = sql_engine.group_exposed_orders()
            gp = py_engine.group_exposed_orders()
        finally:
            sql_engine.close()
        py_engine.close()
        self.assertEqual(gs, gp)
        self.assertEqual(gs["rows"], [{"order_id": "O-1042", "path_count": 1, "distinct_orders": 1}])
        self.assertEqual(gs["total_distinct_orders"], 1)

    def test_distinct_paths_and_existing_state_controls_preserved(self):
        states = H.all_states()
        for cid in ("T09", "T10"):
            for method in METHODS:
                result = H.evaluate(states[cid], method)
                self.assertEqual(result["impact_paths"], "P+P2", f"{cid} {method}")
                self.assertEqual(len(result["impact_paths_detail"]), 2)
                self.assertEqual(result["distinct_exposed_orders"], 1)
        for cid in ("T20",):
            for method in METHODS:
                result = H.evaluate(states[cid], method)
                self.assertEqual((result["exposed"], result["coverage"]), (1, "covered"), method)

    def test_group_and_snapshot_propagate_bounds(self):
        six = R.derive("T02", _deep_chain_changes(6), label="U-R3-group-bounds")
        sql_engine = A2SqlEngine(six)
        py_engine = A2PythonEngine(six)
        try:
            gs = sql_engine.group_exposed_orders()
            gp = py_engine.group_exposed_orders()
        finally:
            sql_engine.close()
        py_engine.close()
        self.assertEqual(gs, gp)
        self.assertTrue(gs["bounds"]["bound_hit"])
        self.assertFalse(gs["bounds"]["complete"])


if __name__ == "__main__":
    unittest.main()
