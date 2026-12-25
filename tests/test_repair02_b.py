"""Repair 02 B: bounded grouping must group the same retained proof set shown in detail."""
import copy
import unittest

import _helpers as H
from src.a2_python import A2PythonEngine
from src.a2_sql import A2SqlEngine
from src.querylog import QueryLogger


# Review 02 B retained-detail table; group counts must match the retained detail, not a second walk.
RETAINED_EXPECTATIONS = {
    ("T09", 1): 1,
    ("T09", 2): 2,
    ("T10", 1): 0,
    ("T10", 2): 1,
    ("T10", 3): 2,
}


class Repair02BTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.states = H.all_states()

    def _engines(self, cid):
        return A2SqlEngine(self.states[cid]), A2PythonEngine(self.states[cid])

    @staticmethod
    def _close(*engines):
        for engine in engines:
            engine.close()

    def test_group_counts_match_retained_detail_for_capped_walks(self):
        for (cid, n), expected_retained in RETAINED_EXPECTATIONS.items():
            sql_engine, py_engine = self._engines(cid)
            try:
                for name, engine in (("sql", sql_engine), ("python", py_engine)):
                    with self.subTest(case=cid, max_rows=n, engine=name):
                        detail = engine.discover_impact_paths(
                            "O-1042", "2027-01-31", max_depth=16, max_rows=n
                        )
                        retained_paths = detail["simple_paths"]
                        self.assertEqual(len(retained_paths), expected_retained)
                        retained_orders = sorted({p["nodes"][-1] for p in retained_paths})
                        group = engine.group_exposed_orders(
                            "O-1042", "2027-01-31", max_depth=16, max_rows=n
                        )
                        self.assertEqual(group["grain"], "order_id")
                        self.assertEqual(group["total_distinct_orders"], len(retained_orders))
                        expected_rows = []
                        for oid in retained_orders:
                            count = sum(1 for p in retained_paths if p["nodes"][-1] == oid)
                            expected_rows.append({"order_id": oid, "path_count": count, "distinct_orders": 1})
                        self.assertEqual(group["rows"], expected_rows)
                        self.assertEqual(group["bounds"], detail["bounds"])
                        self.assertEqual(group["diagnostics"], detail["diagnostics"])
                        self.assertEqual(group["rows"], sorted(group["rows"], key=lambda r: r["order_id"]))
                        for row in group["rows"]:
                            self.assertGreater(row["path_count"], 0)
                        if expected_retained == 0:
                            self.assertEqual(group["rows"], [])
                            # An empty retained proof set on an incomplete walk is not proof of no exposure.
                            self.assertTrue(group["bounds"]["bound_hit"])
                            self.assertFalse(group["bounds"]["complete"])
                            self.assertIn("traversal_bound_hit", [d["code"] for d in group["diagnostics"]])
            finally:
                self._close(sql_engine, py_engine)

    def test_sql_python_group_outputs_are_identical_under_caps(self):
        for (cid, n) in RETAINED_EXPECTATIONS:
            sql_engine, py_engine = self._engines(cid)
            try:
                gs = sql_engine.group_exposed_orders("O-1042", "2027-01-31", max_depth=16, max_rows=n)
                gp = py_engine.group_exposed_orders("O-1042", "2027-01-31", max_depth=16, max_rows=n)
                self.assertEqual(gs, gp, f"{cid} n={n}")
            finally:
                self._close(sql_engine, py_engine)

    def test_default_duplicate_cycle_and_midchain_controls_preserved(self):
        # Default result remains complete and two-path for T09/T10.
        for cid in ("T09", "T10"):
            sql_engine, py_engine = self._engines(cid)
            try:
                gs = sql_engine.group_exposed_orders()
                gp = py_engine.group_exposed_orders()
                self.assertEqual(gs, gp)
                self.assertEqual(gs["rows"], [{"order_id": "O-1042", "path_count": 2, "distinct_orders": 1}])
                self.assertEqual(gs["bounds"]["bound_hit"], False)
                self.assertEqual(gs["total_distinct_orders"], 1)
            finally:
                self._close(sql_engine, py_engine)

        # Mid-chain disruption changes the impact origin but still counts one path.
        mid = copy.deepcopy(H.all_states()["T02"])
        mid["disruptions"][0]["site_id"] = "TW01"
        mid["disruptions"][0]["description"] = "TW01 outage only"
        sql_engine, py_engine = A2SqlEngine(mid), A2PythonEngine(mid)
        try:
            gs = sql_engine.group_exposed_orders()
            gp = py_engine.group_exposed_orders()
            self.assertEqual(gs, gp)
            self.assertEqual(gs["rows"], [{"order_id": "O-1042", "path_count": 1, "distinct_orders": 1}])
            detail = sql_engine.discover_impact_paths("O-1042", "2027-01-31")
            self.assertEqual([p["nodes"] for p in detail["simple_paths"]],
                             [["TW01", "C47", "DE01", "O-1042"]])
        finally:
            self._close(sql_engine, py_engine)

    def test_sql_group_remains_genuine_sql_grouping(self):
        logger = QueryLogger()
        engine = A2SqlEngine(self.states["T09"], logger=logger)
        try:
            group = engine.group_exposed_orders(max_rows=1)
            self.assertEqual(group["rows"], [{"order_id": "O-1042", "path_count": 1, "distinct_orders": 1}])
            group_entries = [e for e in logger.entries if "group_exposed" in e["query_id"]]
            self.assertTrue(group_entries, "group_exposed SQL query must be logged")
            sql_text = group_entries[-1]["sql"]
            self.assertIn("GROUP BY order_id", sql_text)
            self.assertIn("retained", sql_text)
            self.assertEqual(group_entries[-1]["rows"], [["O-1042", 1, 1]])
        finally:
            engine.close()


if __name__ == "__main__":
    unittest.main()
