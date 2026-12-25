"""Semantic controls, opposing cases and unlabelled adversarial scenarios."""
import unittest

import _helpers as H


def _result(states, cid, method="a2_sql"):
    return H.evaluate(states[cid], method)


def _test(result, route_id, rule_id):
    ev = [e for e in result["route_evaluations"] if e["route_id"] == route_id][0]
    return [t for t in ev["tests"] if t["rule_id"] == rule_id][0]


class ControlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.states = H.all_states()
        cls.results = {cid: _result(cls.states, cid) for cid in cls.states}

    # ---- one handler per frozen `check` label ----
    def check_original_proof_P(self):
        r = self.results["T01"]
        self.assertEqual(r["coverage"], "covered")
        self.assertEqual(r["covering_sites"], "TW01")
        self.assertEqual([p["alias"] for p in r["coverage_paths"]], ["P"])
        self.assertEqual(r["exposed"], 0)

    def check_complete_no_alternative(self):
        r = self.results["T02"]
        self.assertEqual(r["coverage"], "at_risk")
        self.assertEqual(r["exposing"] if "exposing" in r else r["impact_paths"], "P")
        self.assertEqual(r["covering_sites"], "-")
        self.assertTrue(r["coverage_inputs"]["register_complete"])
        self.assertFalse(r["coverage_inputs"]["any_pass"])
        self.assertFalse(r["coverage_inputs"]["any_unknown"])

    def check_alternative_proof_M(self):
        r = self.results["T03"]
        self.assertEqual(r["coverage"], "covered")
        self.assertEqual(r["covering_sites"], "MY02")
        self.assertEqual([p["alias"] for p in r["coverage_paths"]], ["M"])
        self.assertEqual(r["impact_paths"], "P")  # interrupted path stays lit

    def check_exclusive_end(self):
        r = self.results["T04"]
        self.assertEqual(r["coverage"], "at_risk")
        dates = _test(r, "M", "R-DATES")
        self.assertEqual((dates["outcome"], dates["reason"]), ("fail", "exclusive_end"))
        self.assertEqual(dates["operands"]["valid_to"], "2027-02-01")
        self.assertEqual(dates["operands"]["as_of"], "2027-02-01")
        # Same route passes at T03, one day earlier.
        dates3 = _test(self.results["T03"], "M", "R-DATES")
        self.assertEqual(dates3["outcome"], "pass")

    def check_missing_evidence(self):
        r = self.results["T05"]
        self.assertEqual(r["coverage"], "unknown")
        self.assertEqual(r["context"] if "context" in r else self.states["T05"]["context"]["as_of"], "2027-01-31")
        proof = _test(r, "M", "R-PROOF")
        self.assertEqual((proof["outcome"], proof["reason"]), ("unknown", "missing_approval_document"))
        dates = _test(r, "M", "R-DATES")
        self.assertEqual(dates["outcome"], "pass", "missing proof must not be reported as expiry")
        self.assertNotEqual(dates["reason"], "exclusive_end")

    def check_incomplete_register(self):
        r = self.results["T06"]
        self.assertEqual(r["coverage"], "unknown")
        self.assertFalse(r["coverage_inputs"]["register_complete"])
        self.assertFalse(r["coverage_inputs"]["any_pass"])

    def check_insufficient_capacity(self):
        r = self.results["T07"]
        self.assertEqual(r["coverage"], "at_risk")
        cap = _test(r, "M", "R-CAPACITY")
        self.assertEqual((cap["outcome"], cap["reason"]), ("fail", "insufficient_capacity"))
        self.assertEqual(cap["operands"]["required_units"], 100)
        self.assertEqual(cap["operands"]["confirmed_units"], 99)

    def check_wrong_plant(self):
        r = self.results["T08"]
        self.assertEqual(r["coverage"], "at_risk")
        scope = _test(r, "M", "R-PLANT")
        self.assertEqual((scope["outcome"], scope["reason"]), ("fail", "wrong_plant"))
        self.assertEqual(scope["operands"]["approval_plant_id"], "FR01")
        self.assertEqual(scope["operands"]["required_plant_id"], "DE01")

    def check_retain_two_paths(self):
        r = self.results["T09"]
        self.assertEqual(r["impact_paths"], "P+P2")
        self.assertEqual([p["alias"] for p in r["impact_paths_detail"]], ["P", "P2"])
        self.assertEqual(r["distinct_exposed_orders"], 1)
        self.assertEqual(r["coverage"], "covered")

    def check_cycle_flag(self):
        r = self.results["T10"]
        self.assertEqual(r["cycle_witness"], [{"nodes": ["X17", "TW01", "X17"], "edges": ["E-02", "E-CYCLE"]}])
        self.assertEqual(r["impact_paths"], "P+P2")
        self.assertEqual(len(r["impact_paths_detail"]), 2)

    def check_distinct_identity(self):
        s = self.states["T11"]
        r = self.results["T11"]
        entities = {e["entity_id"]: e for e in s["legal_entities"]}
        self.assertEqual(entities["V104"]["name"], entities["V105"]["name"])
        self.assertNotIn("V105", {e["subject_id"] for e in s["edges"]} | {e["object_id"] for e in s["edges"]})
        self.assertEqual(r["coverage"], "covered")
        self.assertEqual(r["covering_sites"], "MY02")

    def check_no_parent_supply(self):
        r = self.results["T12"]
        self.assertEqual(r["coverage"], "at_risk")
        self.assertEqual([p["alias"] for p in r["structural_paths"]], ["P"])
        # No route, approval, capacity or delivery is attached to G008.
        s = self.states["T12"]
        for coll in ("routes", "approvals", "capacity_commitments", "delivery_promises"):
            self.assertNotIn("G008", {str(v) for row in s[coll] for v in row.values()})
        # Ownership/operator edges exist but are non-material.
        owns = [e for e in s["ownership"] if e["parent_entity_id"] == "G008" and e["child_entity_id"] == "V104"]
        self.assertEqual(len(owns), 1)

    def check_disputed_approval(self):
        r = self.results["T13"]
        self.assertEqual(r["coverage"], "unknown")
        proof = _test(r, "M", "R-PROOF")
        self.assertEqual((proof["outcome"], proof["reason"]), ("unknown", "disputed_approval"))
        self.assertEqual(proof["operands"]["disputed"], 1)
        # A contradiction is not a definitive denial.
        self.assertNotEqual(r["coverage"], "at_risk")

    def check_permitted_evidence(self):
        r = self.results["T14"]
        self.assertEqual(r["access"], "allow")
        self.assertEqual(r["coverage"], "covered")
        self.assertEqual(r["covering_sites"], "MY02")

    def check_no_disclosure(self):
        r = self.results["T15"]
        self.assertEqual(r, {"access": "denied"})
        self.assertEqual(set(r), {"access"})

    def check_unknown_date(self):
        r = self.results["T16"]
        self.assertEqual(r["coverage"], "unknown")
        dates = _test(r, "M", "R-DATES")
        self.assertEqual((dates["outcome"], dates["reason"]), ("unknown", "missing_approval_date"))
        self.assertIsNone(dates["operands"]["valid_to"])

    def check_late_delivery(self):
        r = self.results["T17"]
        self.assertEqual(r["coverage"], "at_risk")
        deliv = _test(r, "M", "R-DELIVERY")
        self.assertEqual((deliv["outcome"], deliv["reason"]), ("fail", "late_delivery"))
        self.assertEqual(deliv["operands"]["promised_date"], "2027-02-06")
        self.assertEqual(deliv["operands"]["due_date"], "2027-02-05")

    def check_positive_proof_wins(self):
        r = self.results["T18"]
        self.assertEqual(r["coverage"], "covered", "a proven route beats an incomplete register")
        self.assertFalse(r["coverage_inputs"]["register_complete"])
        self.assertTrue(r["coverage_inputs"]["any_pass"])
        self.assertEqual(r["covering_sites"], "MY02")

    def check_inclusive_start(self):
        r = self.results["T19"]
        self.assertEqual(r["coverage"], "covered")
        dates = _test(r, "M", "R-DATES")
        self.assertEqual(dates["outcome"], "pass")
        self.assertEqual(dates["operands"]["as_of"], dates["operands"]["valid_from"])

    def check_reach_not_failure(self):
        r = self.results["T20"]
        self.assertEqual(r["exposed"], 1)
        self.assertEqual(r["impact_paths"], "P")
        self.assertEqual(r["coverage"], "covered")
        self.assertEqual(r["covering_sites"], "TW01")
        avail = _test(r, "P", "R-AVAIL")
        self.assertEqual(avail["outcome"], "pass")
        dates = _test(r, "P", "R-DATES")
        self.assertEqual(dates["outcome"], "pass")

    def check_site_crosswalk(self):
        s = self.states["T21"]
        r = self.results["T21"]
        feed = H.find_row(s, "site_feeds", feed_id="F-201")
        self.assertEqual(feed["supplier_stated"], "S201")
        alias = H.find_row(s, "site_aliases", alias_code=feed["supplier_stated"])
        self.assertEqual(alias["site_id"], "TW01")
        self.assertEqual(len(s["sites"]), len(self.states["T03"]["sites"]))
        self.assertEqual(len(s["routes"]), len(self.states["T03"]["routes"]))
        self.assertEqual(len(s["legal_entities"]), len(self.states["T03"]["legal_entities"]))
        self.assertEqual(r["coverage"], "covered")
        self.assertEqual(r["covering_sites"], "MY02")
        self.assertEqual(r["impact_paths"], "P")

    def check_approval_expires_before_delivery(self):
        r = self.results["T22"]
        self.assertEqual(r["coverage"], "at_risk")
        dates = _test(r, "M", "R-DATES")
        self.assertEqual((dates["outcome"], dates["reason"]), ("fail", "approval_expires_before_delivery"))
        self.assertEqual(dates["operands"]["require_through_delivery"], 1)
        self.assertEqual(dates["operands"]["promised_date"], "2027-02-03")

    def check_inclusive_due_date(self):
        r = self.results["T23"]
        self.assertEqual(r["coverage"], "covered")
        deliv = _test(r, "M", "R-DELIVERY")
        self.assertEqual(deliv["outcome"], "pass")
        self.assertEqual(deliv["operands"]["promised_date"], deliv["operands"]["due_date"])

    def check_wrong_part(self):
        r = self.results["T24"]
        self.assertEqual(r["coverage"], "at_risk")
        part = _test(r, "M", "R-PART")
        self.assertEqual((part["outcome"], part["reason"]), ("fail", "wrong_part"))
        self.assertEqual(part["operands"]["approval_part_id"], "C48")
        self.assertEqual(part["operands"]["required_part_id"], "C47")

    # ---- unlabelled controls and cross-method parity ----
    def test_all_frozen_check_labels_have_a_semantic_handler(self):
        labels = [r["check"] for r in H.read_cases()]
        self.assertEqual(len(labels), 24)
        for label in labels:
            handler = getattr(self, f"check_{label}")
            self.assertTrue(callable(handler), f"no handler for check {label}")
            handler()

    def test_all_handlers_also_hold_under_a1_sql_and_python_traversal(self):
        for method in ("a1_sql", "a2_python"):
            for cid in ("T03", "T04", "T05", "T09", "T10", "T15", "T21", "T22"):
                self.assertEqual(
                    H.canonical(H.evaluate(self.states[cid], method)),
                    H.canonical(self.results[cid]),
                    f"{method} {cid}",
                )

    def test_empty_complete_roster_is_negative_evidence(self):
        r = self.results["X01"]
        self.assertEqual(r["coverage"], "at_risk")
        self.assertTrue(r["coverage_inputs"]["register_complete"])
        self.assertFalse(r["coverage_inputs"]["any_pass"])
        self.assertFalse(r["coverage_inputs"]["any_unknown"])
        self.assertEqual(r["exposed"], 1)
        self.assertEqual(r["route_evaluations"], [])

    def test_missing_register_is_unknown_not_at_risk(self):
        r = self.results["X02"]
        self.assertEqual(r["coverage"], "unknown")
        self.assertFalse(r["register"]["present"])
        self.assertFalse(r["coverage_inputs"]["register_complete"])

    def test_empty_incomplete_roster_is_unknown(self):
        r = self.results["X03"]
        self.assertEqual(r["coverage"], "unknown")
        self.assertFalse(r["coverage_inputs"]["register_complete"])

    def test_missing_availability_is_unknown_not_fail(self):
        r = self.results["X05"]
        self.assertEqual(r["coverage"], "unknown")
        avail = _test(r, "M", "R-AVAIL")
        self.assertEqual((avail["outcome"], avail["reason"]), ("unknown", "missing_availability"))
        self.assertEqual(r["route_verdicts"]["M"], "unknown")

    def test_refusal_is_indistinguishable_across_contrasting_worlds(self):
        self.assertEqual(self.results["T15"], {"access": "denied"})
        self.assertEqual(self.results["X04"], {"access": "denied"})
        self.assertEqual(self.results["T15"], self.results["X04"])
        self.assertNotEqual(
            H.canonical(self.results["T02"]), H.canonical(self.results["T03"]),
            "the contrasting allowed worlds genuinely differ",
        )

    def test_t14_equal_to_t03_but_t15_denied(self):
        self.assertEqual(H.canonical(self.results["T14"]), H.canonical(self.results["T03"]))
        self.assertEqual(self.results["T15"], {"access": "denied"})

    def test_policy_flip_keeps_facts_identical(self):
        t21 = self.states["T21"]
        t22 = self.states["T22"]
        for coll in ("sites", "routes", "edges", "approvals", "approval_documents", "capacity_commitments",
                     "delivery_promises", "site_availability", "disruptions", "register_statements",
                     "register_candidates", "site_feeds", "source_records"):
            self.assertEqual(t21[coll], t22[coll], coll)
        r21 = self.results["T21"]
        r22 = self.results["T22"]
        self.assertEqual(r21["coverage"], "covered")
        self.assertEqual(r22["coverage"], "at_risk")
        self.assertEqual(r21["impact_paths"], r22["impact_paths"])


if __name__ == "__main__":
    unittest.main()
