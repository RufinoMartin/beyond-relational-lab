"""Scenario inheritance and effective-fixture checks."""
import copy
import unittest

import _helpers as H
from src.fixtures import FixtureError, build_state, validate_state


class FixtureInheritanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.states = H.all_states()

    def test_all_scenarios_build_and_validate(self):
        self.assertEqual(len(self.states), 29)
        for sid, state in self.states.items():
            validate_state(state)

    def test_opening_only_has_tw01_route(self):
        s = self.states["T01"]
        self.assertEqual([r["route_id"] for r in s["routes"]], ["P"])
        self.assertEqual(s["disruptions"], [])
        self.assertEqual(s["context"]["as_of"], "2027-01-31")
        self.assertEqual(s["context"]["policy_id"], "decision")
        self.assertEqual(s["context"]["viewer_id"], "authorised_planner")
        self.assertEqual([r["route_id"] for r in s["register_candidates"]], ["P"])

    def test_t02_outage_and_unavailability_are_distinct_facts(self):
        s = self.states["T02"]
        self.assertEqual([d["site_id"] for d in s["disruptions"]], ["JP01"])
        tw01 = H.find_row(s, "site_availability", site_id="TW01")
        jp01 = H.find_row(s, "site_availability", site_id="JP01")
        self.assertEqual(tw01["available"], 0)
        self.assertEqual(jp01["available"], 0)
        self.assertIn("DSP-JP01", [d["disruption_id"] for d in s["disruptions"]])
        # T20 removes the inability fact but keeps TW01 explicitly able.
        t20 = self.states["T20"]
        self.assertEqual([d["site_id"] for d in t20["disruptions"]], ["JP01"])
        self.assertEqual(H.find_row(t20, "site_availability", site_id="TW01")["available"], 1)
        self.assertIn("SR-CONFIRM-TW01", [r["record_id"] for r in t20["source_records"]])

    def test_t03_adds_my02_route_with_bounded_approval(self):
        s = self.states["T03"]
        self.assertEqual(sorted(r["route_id"] for r in s["routes"]), ["M", "P"])
        self.assertEqual(sorted(r["route_id"] for r in s["register_candidates"]), ["M", "P"])
        q = H.find_row(s, "approvals", approval_id="Q-077")
        self.assertEqual((q["valid_from"], q["valid_to"]), ("2027-01-01", "2027-02-01"))
        self.assertEqual(H.find_row(s, "site_availability", site_id="MY02")["available"], 1)
        self.assertEqual(H.find_row(s, "capacity_commitments", commitment_id="C-077")["confirmed_units"], 100)
        self.assertEqual(H.find_row(s, "delivery_promises", promise_id="L-077")["promised_date"], "2027-02-03")
        self.assertEqual([d["document_id"] for d in s["approval_documents"] if d["approval_id"] == "Q-077"], ["D-077"])
        # MY02 route does not consume X17.
        m_route_edges = [e for e in s["edges"] if e["route_id"] == "M"]
        self.assertEqual([e["edge_id"] for e in m_route_edges], ["E-M-01"])
        self.assertNotIn("X17", {e["subject_id"] for e in m_route_edges} | {e["object_id"] for e in m_route_edges})

    def test_t04_and_t05_diverge_at_the_boundary(self):
        t04 = self.states["T04"]
        self.assertEqual(t04["context"]["as_of"], "2027-02-01")
        self.assertEqual(sorted(d["document_id"] for d in t04["approval_documents"] if d["approval_id"] == "Q-077"), ["D-077"])
        t05 = self.states["T05"]
        self.assertEqual(t05["context"]["as_of"], "2027-01-31", "T05 must not inherit T04's date")
        self.assertEqual([d for d in t05["approval_documents"] if d["approval_id"] == "Q-077"], [])
        # The approval assertion is still reported; only its proof is missing.
        self.assertEqual(H.find_row(t05, "approvals", approval_id="Q-077")["kind"], "approval")
        self.assertEqual(H.find_row(t05, "approvals", approval_id="Q-077")["valid_to"], "2027-02-01")

    def test_register_completeness_changes(self):
        self.assertEqual(H.find_row(self.states["T06"], "register_statements", register_id="REG-C47-DE01")["complete"], 0)
        self.assertEqual(H.find_row(self.states["T18"], "register_statements", register_id="REG-C47-DE01")["complete"], 0)
        self.assertEqual(H.find_row(self.states["T03"], "register_statements", register_id="REG-C47-DE01")["complete"], 1)

    def test_changed_facts_match_descriptions(self):
        self.assertEqual(H.find_row(self.states["T07"], "capacity_commitments", commitment_id="C-077")["confirmed_units"], 99)
        self.assertEqual(H.find_row(self.states["T08"], "approvals", approval_id="Q-077")["plant_id"], "FR01")
        self.assertEqual(H.find_row(self.states["T13"], "approvals", approval_id="Q-901")["kind"], "denial")
        self.assertEqual(H.find_row(self.states["T13"], "approvals", approval_id="Q-901")["authority"], "QA_LEAD")
        self.assertIsNone(H.find_row(self.states["T16"], "approvals", approval_id="Q-077")["valid_to"])
        self.assertEqual(H.find_row(self.states["T17"], "delivery_promises", promise_id="L-077")["promised_date"], "2027-02-06")
        self.assertEqual(H.find_row(self.states["T23"], "delivery_promises", promise_id="L-077")["promised_date"], "2027-02-05")
        self.assertEqual(H.find_row(self.states["T24"], "approvals", approval_id="Q-077")["part_id"], "C48")
        self.assertEqual(H.find_row(self.states["T19"], "approvals", approval_id="Q-077")["valid_from"], "2027-01-01")
        self.assertEqual(self.states["T19"]["context"]["as_of"], "2027-01-01")

    def test_t09_t10_edges_and_t21_feed(self):
        t09 = self.states["T09"]
        self.assertEqual(sorted(r["route_id"] for r in t09["routes"]), ["M", "P", "P2"])
        self.assertEqual(H.find_row(t09, "site_availability", site_id="TW02")["available"], 0)
        t10 = self.states["T10"]
        cyc = H.find_row(t10, "edges", edge_id="E-CYCLE")
        self.assertEqual((cyc["subject_id"], cyc["predicate"], cyc["object_id"]), ("TW01", "produces", "X17"))
        t21 = self.states["T21"]
        feed = H.find_row(t21, "site_feeds", feed_id="F-201")
        self.assertEqual(feed["supplier_stated"], "S201")
        self.assertEqual(len(t21["routes"]), len(self.states["T03"]["routes"]))

    def test_t11_identity_and_t12_focus(self):
        t11 = self.states["T11"]
        v104 = H.find_row(t11, "legal_entities", entity_id="V104")
        v105 = H.find_row(t11, "legal_entities", entity_id="V105")
        self.assertEqual(v104["name"], v105["name"])
        self.assertNotEqual(v104["entity_id"], v105["entity_id"])
        self.assertEqual([a for a in t11["site_aliases"] if a["site_id"] == "V105"], [])
        self.assertEqual(self.states["T12"]["context"]["focus_record"], "G008")

    def test_t14_t15_viewers(self):
        self.assertEqual(self.states["T14"]["context"]["viewer_id"], "authorised_planner")
        self.assertEqual(self.states["T15"]["context"]["viewer_id"], "restricted_analyst")

    def test_build_is_deterministic_and_does_not_mutate_opening(self):
        a = build_state("T03")
        b = build_state("T03")
        self.assertEqual(a, b)
        t01 = build_state("T01")
        self.assertEqual([r["route_id"] for r in t01["routes"]], ["P"])
        self.assertEqual(len(t01["legal_entities"]), 5)

    def test_unknown_scenario_raises(self):
        with self.assertRaises(FixtureError) as ctx:
            build_state("NO-SUCH-CASE")
        self.assertEqual(ctx.exception.code, "unknown_scenario")


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.base = build_state("T03")

    def assert_invalid(self, state, code):
        with self.assertRaises(FixtureError) as ctx:
            validate_state(state)
        self.assertEqual(ctx.exception.code, code, str(ctx.exception))
        return ctx.exception

    def test_malformed_date(self):
        s = copy.deepcopy(self.base)
        s["edges"][0]["valid_from"] = "2027-13-40"
        self.assert_invalid(s, "malformed_date")

    def test_malformed_approval_date_is_not_missing(self):
        s = copy.deepcopy(self.base)
        H.find_row(s, "approvals", approval_id="Q-077")["valid_to"] = "not-a-date"
        self.assert_invalid(s, "malformed_date")
        s2 = copy.deepcopy(self.base)
        H.find_row(s2, "approvals", approval_id="Q-077")["valid_to"] = None
        validate_state(s2)  # missing date is valid input; it becomes an evidence gap

    def test_negative_capacity(self):
        s = copy.deepcopy(self.base)
        H.find_row(s, "capacity_commitments", commitment_id="C-077")["confirmed_units"] = -1
        e = self.assert_invalid(s, "negative_capacity")
        self.assertEqual(e.detail.get("row_id"), "C-077")

    def test_duplicate_identical_and_conflicting_ids(self):
        s = copy.deepcopy(self.base)
        s["parts"].append(copy.deepcopy(H.find_row(s, "parts", part_id="C47")))
        self.assert_invalid(s, "duplicate_id")
        s2 = copy.deepcopy(self.base)
        dup = copy.deepcopy(H.find_row(s2, "legal_entities", entity_id="V104"))
        dup["name"] = "Different Name"
        s2["legal_entities"].append(dup)
        self.assert_invalid(s2, "duplicate_conflicting_id")

    def test_malformed_interval(self):
        s = copy.deepcopy(self.base)
        e = H.find_row(s, "edges", edge_id="E-01")
        e["valid_to"] = e["valid_from"]
        self.assert_invalid(s, "malformed_interval")

    def test_unknown_reference(self):
        s = copy.deepcopy(self.base)
        H.find_row(s, "routes", route_id="M")["candidate_site_id"] = "ZZ99"
        self.assert_invalid(s, "unknown_reference")

    def test_invalid_relation_domain_range(self):
        s = copy.deepcopy(self.base)
        s["edges"].append({
            "edge_id": "E-BAD", "subject_id": "C47", "predicate": "produces",
            "object_id": "X17", "route_id": None,
            "valid_from": "2026-01-01", "valid_to": "2028-01-01",
            "source_record_id": "SR-ROUTE-M",
        })
        self.assert_invalid(s, "invalid_relation")

    def test_missing_field(self):
        s = copy.deepcopy(self.base)
        del s["orders"][0]["due_date"]
        self.assert_invalid(s, "missing_field")

    def test_missing_vs_malformed_distinct_codes(self):
        s_missing = copy.deepcopy(self.base)
        H.find_row(s_missing, "approvals", approval_id="Q-077")["valid_from"] = None
        validate_state(s_missing)
        s_malformed = copy.deepcopy(self.base)
        H.find_row(s_malformed, "approvals", approval_id="Q-077")["valid_from"] = "2027-01-32"
        with self.assertRaises(FixtureError) as ctx:
            validate_state(s_malformed)
        self.assertNotEqual(ctx.exception.code, "missing_field")

    def test_duplicate_contradictory_approval_ids_rejected(self):
        s = copy.deepcopy(self.base)
        dup = copy.deepcopy(H.find_row(s, "approvals", approval_id="Q-077"))
        dup["authority"] = "OTHER_AUTHORITY"
        s["approvals"].append(dup)
        self.assert_invalid(s, "duplicate_conflicting_id")


if __name__ == "__main__":
    unittest.main()
