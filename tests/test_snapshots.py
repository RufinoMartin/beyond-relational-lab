"""Replay projection contract and presentation-boundary checks."""
import json
import unittest

import _helpers as H


REQUIRED_KEYS = {
    "state_id", "fixture_version", "policy", "context", "measures", "rows",
    "meaning", "connected_facts", "reasoning", "changes_from_prior",
}


class SnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.states = H.all_states()
        cls.snapshots = {}
        cls.results = {}
        for cid, state in cls.states.items():
            result = H.evaluate(state, "a2_sql")
            cls.results[cid] = result
            from src.snapshot import build_snapshot
            cls.snapshots[cid] = build_snapshot(state, result)

    def test_allowed_snapshots_have_contract_keys(self):
        for cid, snap in self.snapshots.items():
            if self.states[cid]["context"]["viewer_id"] == "restricted_analyst":
                continue
            with self.subTest(case=cid):
                self.assertTrue(REQUIRED_KEYS.issubset(snap.keys()), sorted(REQUIRED_KEYS - set(snap)))
                self.assertEqual(snap["state_id"], cid)
                self.assertIn("as_of", snap["context"])
                self.assertIn("policy", snap["context"])
                self.assertIn("completeness", snap["context"])

    def test_denied_projection_is_exactly_one_key(self):
        for cid in ("T15", "X04"):
            self.assertEqual(self.snapshots[cid], {"access": "denied"})
            self.assertEqual(json.dumps(self.snapshots[cid]), '{"access": "denied"}')

    def test_context_exposes_policy_viewer_scope_and_dates(self):
        snap = self.snapshots["T04"]
        ctx = snap["context"]
        self.assertEqual(ctx["as_of"], "2027-02-01")
        self.assertEqual(ctx["policy"]["policy_id"], "decision")
        self.assertEqual(ctx["viewer_id"], "authorised_planner")
        self.assertEqual(ctx["order_id"], "O-1042")
        self.assertEqual(ctx["component"]["part_id"], "C47")
        self.assertEqual(ctx["component"]["quantity"], 100)
        self.assertEqual(ctx["due_date"], "2027-02-05")
        self.assertEqual(ctx["plant_id"], "DE01")
        self.assertTrue(ctx["disruptions"])
        self.assertEqual(snap["state_id"], "T04")

    def test_t04_t03_show_boundary_reason_not_just_word(self):
        snap4 = self.snapshots["T04"]
        route_m = [e for e in snap4["reasoning"]["route_tests"] if e["route_id"] == "M"][0]
        date_test = [t for t in route_m["tests"] if t["rule_id"] == "R-DATES"][0]
        self.assertEqual(date_test["outcome"], "fail")
        self.assertEqual(date_test["reason"], "exclusive_end")
        self.assertEqual(date_test["operands"]["valid_from"], "2027-01-01")
        self.assertEqual(date_test["operands"]["valid_to"], "2027-02-01")
        self.assertEqual(date_test["operands"]["as_of"], "2027-02-01")
        snap3 = self.snapshots["T03"]
        date_test3 = [t for t in [e for e in snap3["reasoning"]["route_tests"] if e["route_id"] == "M"][0]["tests"] if t["rule_id"] == "R-DATES"][0]
        self.assertEqual(date_test3["outcome"], "pass")

    def test_t05_has_missing_document_diagnostic_and_no_invented_row(self):
        snap = self.snapshots["T05"]
        self.assertEqual(snap["context"]["as_of"], "2027-01-31")
        row_ids = {r["row_id"] for r in snap["rows"]}
        self.assertNotIn("D-077", row_ids)
        self.assertFalse(any(r.get("kind") == "approval_document" and "D-077" in json.dumps(r) for r in snap["rows"]))
        missing = snap["reasoning"]["missing"]
        self.assertTrue(any(m.get("code") == "missing_document" and m.get("approval_id") == "Q-077" for m in missing))
        route_m = [e for e in snap["reasoning"]["route_tests"] if e["route_id"] == "M"][0]
        proof = [t for t in route_m["tests"] if t["rule_id"] == "R-PROOF"][0]
        self.assertEqual((proof["outcome"], proof["reason"]), ("unknown", "missing_approval_document"))
        self.assertFalse(any(t["reason"] == "exclusive_end" for t in route_m["tests"]))

    def test_t07_measures_keep_requirement_and_capacity_separate(self):
        snap = self.snapshots["T07"]
        self.assertEqual(snap["measures"]["required_units"], 100)
        self.assertEqual(snap["measures"]["route_units"]["M"], 99)
        self.assertEqual(snap["measures"]["route_units"]["P"], 100)
        route_m = [e for e in snap["reasoning"]["route_tests"] if e["route_id"] == "M"][0]
        cap = [t for t in route_m["tests"] if t["rule_id"] == "R-CAPACITY"][0]
        self.assertEqual(cap["operands"], {"required_units": 100, "confirmed_units": 99, "unit": "units"})

    def test_measures_document_grain_and_do_not_double_count(self):
        for cid in ("T09", "T10"):
            snap = self.snapshots[cid]
            self.assertEqual(snap["measures"]["grain"], "distinct order")
            self.assertEqual(snap["measures"]["order_ids"], ["O-1042"])
            self.assertEqual(snap["measures"]["distinct_exposed_orders"], 1)
            self.assertEqual(snap["measures"]["path_count"], 2)
            self.assertEqual(snap["measures"]["filters"]["policy_id"], "decision")
        self.assertEqual(self.snapshots["T10"]["connected_facts"]["cycle_witness"],
                         [{"nodes": ["X17", "TW01", "X17"], "edges": ["E-02", "E-CYCLE"]}])

    def test_t09_paths_keep_sequence_and_are_separate_views(self):
        cf = self.snapshots["T09"]["connected_facts"]
        self.assertEqual([p["alias"] for p in cf["structural_paths"]], ["M", "P", "P2"])
        self.assertEqual([p["alias"] for p in cf["impact_paths"]], ["P", "P2"])
        self.assertEqual([p["alias"] for p in cf["coverage_paths"]], ["M"])
        self.assertEqual(cf["impact_paths"][1]["nodes"], ["JP01", "X17", "TW02", "C47", "DE01", "O-1042"])
        self.assertEqual(cf["cycle_witness"], [])

    def test_t21_site_feed_resolves_without_new_route(self):
        snap = self.snapshots["T21"]
        self.assertIn("F-201", {r["row_id"] for r in snap["rows"]})
        crosswalks = snap["meaning"]["crosswalks"]
        self.assertTrue(any(c["stated_value"] == "S201" and c["target_id"] == "TW01" for c in crosswalks))
        roles = snap["meaning"]["roles"]
        feed_roles = [r for r in roles if r["role_id"] == "site_feed_supplier"]
        self.assertEqual(len(feed_roles), 1)
        self.assertEqual(feed_roles[0]["resolved_id"], "TW01")
        self.assertEqual(snap["meaning"]["predicates"][0].keys() >= {"predicate", "domain_kind", "range_kind", "material"}, True)
        self.assertEqual(snap["meaning"]["policy"]["policy_id"], "decision")

    def test_t22_same_facts_changed_policy_and_proof(self):
        s21 = self.snapshots["T21"]
        s22 = self.snapshots["T22"]
        self.assertEqual(s21["rows"], s22["rows"])
        for key in ("nodes", "edges", "structural_paths", "impact_paths", "cycle_witness"):
            self.assertEqual(s21["connected_facts"][key], s22["connected_facts"][key], key)
        self.assertEqual([p["alias"] for p in s21["connected_facts"]["coverage_paths"]], ["M"])
        self.assertEqual(s22["connected_facts"]["coverage_paths"], [])
        self.assertEqual(s22["context"]["policy"]["policy_id"], "through_delivery")
        self.assertEqual(s22["context"]["policy"]["rules"]["require_through_delivery"], 1)
        self.assertEqual(s21["reasoning"]["coverage_rule"]["outcome"], "covered")
        self.assertEqual(s22["reasoning"]["coverage_rule"]["outcome"], "at_risk")
        route_m = [e for e in s22["reasoning"]["route_tests"] if e["route_id"] == "M"][0]
        dates = [t for t in route_m["tests"] if t["rule_id"] == "R-DATES"][0]
        self.assertEqual((dates["outcome"], dates["reason"]), ("fail", "approval_expires_before_delivery"))
        self.assertEqual(dates["operands"]["promised_date"], "2027-02-03")
        self.assertEqual(dates["operands"]["valid_to"], "2027-02-01")

    def test_connected_facts_edges_and_path_references_resolve(self):
        for cid, snap in self.snapshots.items():
            if snap.get("access") == "denied":
                continue
            with self.subTest(case=cid):
                cf = snap["connected_facts"]
                node_ids = {n["id"] for n in cf["nodes"]}
                edge_ids = {e["edge_id"] for e in cf["edges"]}
                self.assertTrue(cf["edges"])
                for e in cf["edges"]:
                    self.assertIn(e["subject_id"], node_ids)
                    self.assertIn(e["object_id"], node_ids)
                    self.assertIn("material", e)
                    self.assertIn(e["predicate"], {p["predicate"] for p in snap["meaning"]["predicates"]})
                for group in ("structural_paths", "impact_paths", "coverage_paths"):
                    for path in cf[group]:
                        self.assertEqual(path["nodes"][0], path["origin"])
                        self.assertEqual(path["nodes"][-1], "O-1042")
                        self.assertTrue(set(path["edges"]).issubset(edge_ids), f"{cid} {group}")
                        self.assertTrue(all(n in node_ids for n in path["nodes"]))
                for w in cf["cycle_witness"]:
                    self.assertTrue(set(w["edges"]).issubset(edge_ids))
                    self.assertTrue(all(n in node_ids for n in w["nodes"]))

    def test_rows_carry_provenance_dates_and_limitations(self):
        snap = self.snapshots["T03"]
        source_rows = [r for r in snap["rows"] if r["kind"] == "source_record"]
        self.assertTrue(source_rows)
        for row in source_rows[:5]:
            self.assertIn("source_system", row)
            self.assertIn("locator", row)
            self.assertIn("observed_date", row)
        doc = [r for r in snap["rows"] if r["row_id"] == "D-077"][0]
        self.assertEqual(doc["fields"]["approval_id"], "Q-077")

    def test_reasoning_records_asserted_derived_disputed_missing(self):
        snap = self.snapshots["T13"]
        reasoning = snap["reasoning"]
        for key in ("asserted", "derived", "disputed", "invalid", "missing", "limitations"):
            self.assertIn(key, reasoning)
        self.assertTrue(reasoning["disputed"])
        self.assertEqual(reasoning["disputed"][0]["reason"], "disputed_approval")
        self.assertTrue(snap["reasoning"]["route_tests"])

    def test_snapshot_is_deterministic(self):
        a = H.evaluate(self.states["T09"], "a2_sql")
        from src.snapshot import build_snapshot
        self.assertEqual(build_snapshot(self.states["T09"], a), build_snapshot(self.states["T09"], a))
        self.assertEqual(json.dumps(build_snapshot(self.states["T09"], a), sort_keys=True),
                         json.dumps(build_snapshot(self.states["T09"], a), sort_keys=True))


if __name__ == "__main__":
    unittest.main()
