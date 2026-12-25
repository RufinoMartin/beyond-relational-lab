"""Path discovery: structural paths, impact paths, cycle diagnostics, bounds."""
import unittest

import _helpers as H


def path_by_alias(result, alias):
    matches = [p for p in result["structural_paths"] if p["alias"] == alias]
    if len(matches) != 1:
        raise AssertionError(f"expected one structural path {alias}, got {matches}")
    return matches[0]


class PathTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.states = H.all_states()

    def all_method_results(self, cid):
        return {m: H.evaluate(self.states[cid], m) for m in ("a1_sql", "a2_sql", "a2_python")}

    def test_structural_path_p_exists_even_when_not_exposed(self):
        for method, result in self.all_method_results("T01").items():
            p = path_by_alias(result, "P")
            self.assertEqual(p["nodes"], ["JP01", "X17", "TW01", "C47", "DE01", "O-1042"])
            self.assertEqual(result["impact_paths"], "-")
            self.assertEqual(result["exposed"], 0)
            self.assertEqual(result["impact_paths_detail"], [])
            self.assertEqual(result["distinct_exposed_orders"], 0)

    def test_t02_exposes_structural_p_but_route_fails(self):
        for method, result in self.all_method_results("T02").items():
            self.assertEqual([p["alias"] for p in result["structural_paths"]], ["P"])
            self.assertEqual([p["alias"] for p in result["impact_paths_detail"]], ["P"])
            self.assertEqual(result["route_verdicts"]["P"], "fail")
            avail = [t for t in result["route_evaluations"][0]["tests"] if t["rule_id"] == "R-AVAIL"][0]
            self.assertEqual((avail["outcome"], avail["reason"]), ("fail", "site_unavailable"))

    def test_t03_separates_exposure_from_coverage(self):
        for method, result in self.all_method_results("T03").items():
            self.assertEqual(sorted(p["alias"] for p in result["structural_paths"]), ["M", "P"])
            self.assertEqual([p["alias"] for p in result["impact_paths_detail"]], ["P"])
            self.assertEqual([p["alias"] for p in result["coverage_paths"]], ["M"])
            self.assertEqual(result["coverage"], "covered")
            self.assertEqual(result["covering_sites"], "MY02")

    def test_my02_route_does_not_use_x17(self):
        for method, result in self.all_method_results("T03").items():
            m = path_by_alias(result, "M")
            self.assertEqual(m["nodes"], ["MY02", "C47", "DE01", "O-1042"])
            self.assertNotIn("X17", m["nodes"])
            self.assertNotIn("TW01", m["nodes"])

    def test_t09_keeps_both_proofs_and_counts_one_order(self):
        for method, result in self.all_method_results("T09").items():
            self.assertEqual(sorted(p["alias"] for p in result["structural_paths"]), ["M", "P", "P2"])
            self.assertEqual([p["alias"] for p in result["impact_paths_detail"]], ["P", "P2"])
            self.assertEqual([p["alias"] for p in result["coverage_paths"]], ["M"])
            self.assertEqual(result["distinct_exposed_orders"], 1)
            self.assertEqual(result["cycle_witness"], [])
            self.assertEqual(result["route_verdicts"]["P2"], "fail")
            p2 = path_by_alias(result, "P2")
            self.assertEqual(p2["nodes"], ["JP01", "X17", "TW02", "C47", "DE01", "O-1042"])
            self.assertEqual(p2["edges"], ["E-01", "E-P2-01", "E-P2-02", "E-04", "E-05"])

    def test_t10_cycle_is_diagnostic_not_extra_path(self):
        for method, result in self.all_method_results("T10").items():
            self.assertEqual(len(result["structural_paths"]), 3)
            self.assertEqual([p["alias"] for p in result["impact_paths_detail"]], ["P", "P2"])
            self.assertEqual(result["cycle_witness"], [{"nodes": ["X17", "TW01", "X17"], "edges": ["E-02", "E-CYCLE"]}])
            self.assertIn("cycle_detected", [d["code"] for d in result["diagnostics"]])
            self.assertEqual(result["paths_bounds"]["bound_hit"], False)

    def test_t12_ownership_is_not_a_material_path(self):
        for method, result in self.all_method_results("T12").items():
            self.assertEqual(sorted(p["alias"] for p in result["structural_paths"]), ["P"])
            self.assertEqual(result["coverage"], "at_risk")
            self.assertNotIn("G008", {p["origin"] for p in result["structural_paths"]})
            g_edges = [e for e in result["connected_edge_ids"] if e.startswith("OWN-")] if "connected_edge_ids" in result else []
            self.assertEqual(g_edges, [])

    def test_bounds_and_deterministic_order(self):
        for method, result in self.all_method_results("T10").items():
            self.assertEqual(result["paths_bounds"]["max_depth"], 16)
            self.assertEqual(result["paths_bounds"]["max_rows"], 5000)
            self.assertTrue(result["structural_paths"])
            for path in result["structural_paths"]:
                self.assertEqual(path["nodes"][0], path["origin"])
                self.assertEqual(path["nodes"][-1], "O-1042")


if __name__ == "__main__":
    unittest.main()
