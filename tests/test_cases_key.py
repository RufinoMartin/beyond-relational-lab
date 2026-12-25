"""Every frozen case, every method, exact semantics and evidence."""
import unittest

import _helpers as H


EXPECTED_PATHS = {
    "P": {
        "nodes": ["JP01", "X17", "TW01", "C47", "DE01", "O-1042"],
        "edges": ["E-01", "E-02", "E-03", "E-04", "E-05"],
    },
    "M": {
        "nodes": ["MY02", "C47", "DE01", "O-1042"],
        "edges": ["E-M-01", "E-04", "E-05"],
    },
    "P2": {
        "nodes": ["JP01", "X17", "TW02", "C47", "DE01", "O-1042"],
        "edges": ["E-01", "E-P2-01", "E-P2-02", "E-04", "E-05"],
    },
}


class CaseKeyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.states = H.all_states()
        cls.cases = H.read_cases()
        cls.results = {}
        cls.snapshots = {}
        for method in ("a1_sql", "a2_sql", "a2_python"):
            cls.results[method] = {}
            for row in cls.cases:
                cid = row["id"]
                result = H.evaluate(cls.states[cid], method)
                cls.results[method][cid] = result
                cls.snapshots[(method, cid)] = cls._snapshot(cls.states[cid], result)

    @staticmethod
    def _snapshot(state, result):
        from src.snapshot import build_snapshot
        return build_snapshot(state, result)

    def test_all_key_cases_present_for_every_method(self):
        for method, res in self.results.items():
            self.assertEqual(sorted(res), sorted(r["id"] for r in self.cases))
            self.assertEqual(len(res), 24)

    def test_verdict_fields_match_frozen_key_all_methods(self):
        for method in ("a1_sql", "a2_sql", "a2_python"):
            for row in self.cases:
                cid = row["id"]
                result = self.results[method][cid]
                with self.subTest(method=method, case=cid):
                    if row["access"] == "denied":
                        self.assertEqual(result, {"access": "denied"})
                        self.assertEqual(self.snapshots[(method, cid)], {"access": "denied"})
                        continue
                    self.assertEqual(result["access"], "allow")
                    self.assertEqual(result["exposed"], int(row["exposed"]))
                    self.assertEqual(result["impact_paths"], row["impact_paths"])
                    self.assertEqual(result["distinct_exposed_orders"], int(row["distinct_exposed_orders"]))
                    self.assertEqual(result["coverage"], row["coverage"])
                    self.assertEqual(result["covering_sites"], row["covering_sites"])

    def test_impact_paths_disclose_exact_ordered_nodes_and_edges(self):
        for method in ("a1_sql", "a2_sql", "a2_python"):
            for row in self.cases:
                cid = row["id"]
                result = self.results[method][cid]
                if result.get("access") == "denied":
                    continue
                aliases = [] if result["impact_paths"] == "-" else result["impact_paths"].split("+")
                self.assertEqual([p["alias"] for p in result["impact_paths_detail"]], aliases)
                for path in result["impact_paths_detail"]:
                    expected = EXPECTED_PATHS[path["alias"]]
                    self.assertEqual(path["nodes"], expected["nodes"], f"{method} {cid} {path['alias']}")
                    self.assertEqual(path["edges"], expected["edges"], f"{method} {cid} {path['alias']}")

    def test_distinct_exposed_orders_is_not_path_count(self):
        for method in ("a1_sql", "a2_sql", "a2_python"):
            for cid in ("T01", "T02", "T03", "T09", "T10"):
                result = self.results[method][cid]
                order_ids = {p["nodes"][-1] for p in result["impact_paths_detail"]}
                self.assertEqual(result["distinct_exposed_orders"], len(order_ids))
                self.assertLessEqual(len(order_ids), 1)
            r9 = self.results[method]["T09"]
            r10 = self.results[method]["T10"]
            self.assertEqual(r9["impact_paths"], "P+P2")
            self.assertEqual(r9["distinct_exposed_orders"], 1)
            self.assertEqual(len(r9["impact_paths_detail"]), 2)
            self.assertEqual(r10["impact_paths"], "P+P2")
            self.assertEqual(r10["distinct_exposed_orders"], 1)
            self.assertEqual(len(r10["impact_paths_detail"]), 2)

    def test_cycle_witness_only_where_a_cycle_exists(self):
        for method in ("a1_sql", "a2_sql", "a2_python"):
            for row in self.cases:
                cid = row["id"]
                result = self.results[method][cid]
                if result.get("access") == "denied":
                    continue
                if cid == "T10":
                    self.assertEqual(result["cycle_witness"], [{"nodes": ["X17", "TW01", "X17"], "edges": ["E-02", "E-CYCLE"]}])
                else:
                    self.assertEqual(result["cycle_witness"], [], f"{method} {cid}")

    def test_covering_sites_equal_winning_route_sites(self):
        for method in ("a1_sql", "a2_sql", "a2_python"):
            for row in self.cases:
                cid = row["id"]
                result = self.results[method][cid]
                if result.get("access") == "denied":
                    continue
                expected = sorted(
                    e["site_id"] for e in result["route_evaluations"] if e["verdict"] == "pass"
                )
                self.assertEqual(result["covering_site_ids"], expected)
                self.assertEqual(result["covering_sites"], "+".join(expected) if expected else "-")
                self.assertEqual(result["covering_sites"], row["covering_sites"])

    def test_route_tests_are_complete_and_consistent(self):
        for method in ("a1_sql", "a2_sql", "a2_python"):
            for cid, result in self.results[method].items():
                if result.get("access") == "denied":
                    continue
                for ev in result["route_evaluations"]:
                    outcomes = [t["outcome"] for t in ev["tests"]]
                    self.assertEqual(len(ev["tests"]), 7)
                    self.assertEqual(
                        [t["rule_id"] for t in ev["tests"]],
                        ["R-AVAIL", "R-PART", "R-PLANT", "R-PROOF", "R-DATES", "R-CAPACITY", "R-DELIVERY"],
                    )
                    expected_verdict = "fail" if "fail" in outcomes else ("unknown" if "unknown" in outcomes else "pass")
                    self.assertEqual(ev["verdict"], expected_verdict)
                    for test in ev["tests"]:
                        self.assertIn(test["outcome"], ("pass", "fail", "unknown"))
                        self.assertTrue(test["reason"])
                        self.assertTrue(test["rule_id"].startswith("R-"))
                        self.assertIsInstance(test["operands"], dict)
                        self.assertIsInstance(test["supporting_row_ids"], list)


if __name__ == "__main__":
    unittest.main()
