"""B-execution workload: identical semantics over SQLite recursion and Python adjacency."""
import unittest

import _helpers as H
from src.a2_python import A2PythonEngine
from src.a2_sql import A2SqlEngine


def _nodes_list(paths):
    return [p["nodes"] for p in paths]


class BWorkloadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.states = H.all_states()
        cls.workloads = H.load_workloads()
        cls.workload_state = None  # built lazily

    def wstate(self):
        from src.fixtures import build_workload_state
        return build_workload_state(self.workloads)

    def engines(self, state):
        return A2SqlEngine(state), A2PythonEngine(state)

    def test_deeper_chain_parity_and_expected_sequence(self):
        chain = self.workloads["deeper_chain"]
        state = self.wstate()
        sql_eng, py_eng = self.engines(state)
        for engine in (sql_eng, py_eng):
            opened = engine.discover_paths("W-OUT", chain["as_of_open"], max_depth=16, max_rows=5000)
            self.assertEqual(_nodes_list(opened["simple_paths"]), [chain["expected_nodes_at_2027_01_31"]])
            self.assertNotIn(chain["off_path_branch_node"], opened["simple_paths"][0]["nodes"])
            broken = engine.discover_paths("W-OUT", chain["as_of_broken"], max_depth=16, max_rows=5000)
            self.assertEqual(_nodes_list(broken["simple_paths"]), [])
            self.assertEqual(broken["cycle_witness"], [])

    def test_convergence_and_cycle_parity(self):
        for cid in ("T09", "T10"):
            sql_eng, py_eng = self.engines(self.states[cid])
            rs = sql_eng.evaluate()
            rp = py_eng.evaluate()
            self.assertEqual(H.canonical(rs), H.canonical(rp), cid)
            self.assertEqual([p["alias"] for p in rs["impact_paths_detail"]], ["P", "P2"])
            self.assertEqual(rs["distinct_exposed_orders"], 1)
            if cid == "T10":
                self.assertEqual(rs["cycle_witness"], [{"nodes": ["X17", "TW01", "X17"], "edges": ["E-02", "E-CYCLE"]}])
            else:
                self.assertEqual(rs["cycle_witness"], [])

    def test_direct_lookup_parity(self):
        for cid, expected in (("T03", 100), ("T07", 99)):
            sql_eng, py_eng = self.engines(self.states[cid])
            self.assertEqual(sql_eng.lookup_capacity("M")["confirmed_units"], expected)
            self.assertEqual(py_eng.lookup_capacity("M")["confirmed_units"], expected)
            self.assertEqual(sql_eng.lookup_capacity("M"), py_eng.lookup_capacity("M"))

    def test_group_aggregation_parity_and_grain(self):
        for cid in ("T09", "T10"):
            sql_eng, py_eng = self.engines(self.states[cid])
            gs = sql_eng.group_exposed_orders()
            gp = py_eng.group_exposed_orders()
            self.assertEqual(gs, gp)
            self.assertEqual(gs["grain"], "order_id")
            self.assertEqual(gs["total_distinct_orders"], 1)
            self.assertEqual(gs["rows"], [{"order_id": "O-1042", "path_count": 2, "distinct_orders": 1}])

    def test_update_then_requery_matches_fresh_rebuild_sql(self):
        self._update_transitions(A2SqlEngine)

    def test_update_then_requery_matches_fresh_rebuild_python(self):
        self._update_transitions(A2PythonEngine)

    def _update_transitions(self, engine_cls):
        # T03 -> T04 (date) and T03 -> T07 -> T03 (capacity), plus no-op control.
        engine = engine_cls(self.states["T03"])
        base = engine.evaluate()
        noop = engine.evaluate()
        self.assertEqual(H.canonical(base), H.canonical(noop))
        self.assertEqual(H.canonical(base), H.canonical(engine_cls(self.states["T03"]).evaluate()))

        engine.set_context(as_of="2027-02-01")
        refreshed = engine.evaluate()
        fresh_t04 = engine_cls(self.states["T04"]).evaluate()
        self.assertEqual(H.canonical(refreshed), H.canonical(fresh_t04))
        self.assertEqual(refreshed["coverage"], "at_risk")

        engine.set_context(as_of="2027-01-31")
        self.assertEqual(H.canonical(engine.evaluate()), H.canonical(base))

        engine.set_capacity("C-077", 99)
        refreshed = engine.evaluate()
        fresh_t07 = engine_cls(self.states["T07"]).evaluate()
        self.assertEqual(H.canonical(refreshed), H.canonical(fresh_t07))
        self.assertEqual(refreshed["coverage"], "at_risk")

        engine.set_capacity("C-077", 100)
        refreshed = engine.evaluate()
        self.assertEqual(H.canonical(refreshed), H.canonical(base))
        self.assertEqual(refreshed["coverage"], "covered")

    def test_experiment_workload_artifact_shape(self):
        from experiments.workloads import run_workloads
        artifact = run_workloads()
        self.assertTrue(artifact["all_equal"])
        names = {c["check"] for c in artifact["checks"]}
        for required in (
            "deeper_chain_open", "deeper_chain_broken", "direct_lookup_t03",
            "direct_lookup_t07", "group_aggregation_t09", "group_aggregation_t10",
            "convergence_cycle_t10", "update_t03_to_t04", "capacity_update_t03_t07_t03",
            "noop_control",
        ):
            self.assertIn(required, names)
        for check in artifact["checks"]:
            self.assertTrue(check["equal"], check["check"])
        self.assertIn("elapsed_time", artifact["parameters"])
        self.assertEqual(artifact["parameters"]["elapsed_time"], "unmeasured")


if __name__ == "__main__":
    unittest.main()
