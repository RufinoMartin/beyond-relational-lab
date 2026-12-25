"""R1 regressions: one coherent approval qualification must support the entire decision."""
import copy
import unittest

import _helpers as H
import repair01_helpers as R
from src.fixtures import validate_state


def _route_eval(result, route_id="M"):
    return [e for e in result["route_evaluations"] if e["route_id"] == route_id][0]


def _test_of(route_eval, rule_id):
    return [t for t in route_eval["tests"] if t["rule_id"] == rule_id][0]


def _dup_approval_changes(part_q077, plant_q078):
    changes = [
        {"op": "add", "collection": "approvals", "row": {
            "approval_id": "Q-078", "route_id": "M", "site_id": "MY02", "part_id": "C47",
            "plant_id": plant_q078, "authority": "QA_LEAD", "kind": "approval",
            "valid_from": "2027-01-01", "valid_to": "2027-02-01", "source_record_id": "SR-Q077"}},
        {"op": "add", "collection": "approval_documents", "row": {
            "document_id": "D-078", "approval_id": "Q-078", "document_type": "qualification_approval",
            "issued_date": "2027-01-05", "locator": "quality://documents/D-078", "source_record_id": "SR-D077"}},
    ]
    if part_q077 != "C47":
        changes.append({"op": "update", "collection": "approvals", "id_field": "approval_id",
                        "id": "Q-077", "set": {"part_id": part_q077}})
    return changes


class R1ApprovalCoherenceTests(unittest.TestCase):
    def test_two_approvals_cannot_lend_fields_across_records(self):
        table = [
            ("C47", "DE01", "covered", "Q-077"),
            ("C47", "FR01", "covered", "Q-077"),
            ("C48", "DE01", "covered", "Q-078"),
            ("C48", "FR01", "at_risk", None),
        ]
        for part77, plant78, expected_coverage, winner in table:
            with self.subTest(part77=part77, plant78=plant78):
                state = R.derive("T03", _dup_approval_changes(part77, plant78), label=f"U-R1-{part77}-{plant78}")
                results = R.evaluate_all(state)
                for method, result in results.items():
                    self.assertEqual(result["coverage"], expected_coverage, method)
                    if expected_coverage == "covered":
                        self.assertEqual(result["covering_sites"], "MY02", method)
                        ev = _route_eval(result)
                        proof = _test_of(ev, "R-PROOF")
                        self.assertEqual(proof["outcome"], "pass")
                        self.assertIn(winner, proof["supporting_row_ids"], method)
                        self.assertIn("D-" + winner.split("-")[1], proof["supporting_row_ids"], method)
                        self.assertEqual(proof["operands"]["selected_approval_id"], winner)
                        self.assertEqual(proof["operands"]["selected_document_ids"], ["D-" + winner.split("-")[1]])
                        cands = [c for c in ev.get("approval_candidates", []) if c.get("winning")]
                        self.assertEqual(len(cands), 1, method)
                        self.assertEqual(cands[0]["approval_id"], winner)
                        self.assertIn("D-" + winner.split("-")[1], cands[0]["document_ids"])
                    else:
                        self.assertEqual(result["covering_sites"], "-", method)
                        ev = _route_eval(result)
                        self.assertEqual(ev["verdict"], "fail", method)
                        self.assertEqual(len(ev.get("approval_candidates", [])), 2, method)
                        self.assertFalse(any(c.get("winning") for c in ev["approval_candidates"]))
                # Row order must not change the verdict.
                shuffled = copy.deepcopy(state)
                shuffled["approvals"].reverse()
                shuffled["approval_documents"].reverse()
                validate_state(shuffled)
                for method, result in R.evaluate_all(shuffled).items():
                    self.assertEqual(result["coverage"], expected_coverage, f"shuffled {method}")

    def test_renewal_after_expired_approval_wins_regardless_of_sort_order(self):
        for renewal_id in ("Q-078", "Q-070"):
            with self.subTest(renewal_id=renewal_id):
                changes = [
                    {"op": "add", "collection": "approvals", "row": {
                        "approval_id": renewal_id, "route_id": "M", "site_id": "MY02", "part_id": "C47",
                        "plant_id": "DE01", "authority": "QA_LEAD", "kind": "approval",
                        "valid_from": "2027-02-01", "valid_to": "2027-03-01", "source_record_id": "SR-Q077"}},
                    {"op": "add", "collection": "approval_documents", "row": {
                        "document_id": "D-" + renewal_id.split("-")[1], "approval_id": renewal_id,
                        "document_type": "qualification_approval", "issued_date": "2027-02-01",
                        "locator": "quality://documents/D-" + renewal_id.split("-")[1],
                        "source_record_id": "SR-D077"}},
                ]
                state = R.derive("T04", changes, label=f"U-R1-renew-{renewal_id}")
                for method, result in R.evaluate_all(state).items():
                    self.assertEqual(result["coverage"], "covered", method)
                    self.assertEqual(result["covering_sites"], "MY02", method)
                    proof = _test_of(_route_eval(result), "R-PROOF")
                    self.assertIn(renewal_id, proof["supporting_row_ids"], method)
                shuffled = copy.deepcopy(state)
                shuffled["approvals"].reverse()
                validate_state(shuffled)
                for method, result in R.evaluate_all(shuffled).items():
                    self.assertEqual(result["coverage"], "covered", f"shuffled {method}")
                    self.assertEqual(_test_of(_route_eval(result), "R-PROOF")["operands"]["selected_approval_id"], renewal_id)

    def test_missing_renewal_document_cannot_borrow_expired_proof(self):
        changes = [
            {"op": "add", "collection": "approvals", "row": {
                "approval_id": "Q-078", "route_id": "M", "site_id": "MY02", "part_id": "C47",
                "plant_id": "DE01", "authority": "QA_LEAD", "kind": "approval",
                "valid_from": "2027-02-01", "valid_to": "2027-03-01", "source_record_id": "SR-Q077"}},
        ]
        state = R.derive("T04", changes, label="U-R1-renew-no-doc")
        for method, result in R.evaluate_all(state).items():
            self.assertNotEqual(result["coverage"], "covered", method)
            self.assertEqual(result["coverage"], "unknown", method)
            proof = _test_of(_route_eval(result), "R-PROOF")
            self.assertEqual(proof["outcome"], "unknown", method)
            self.assertEqual(proof["reason"], "missing_approval_document", method)
            self.assertNotIn("D-077", proof["supporting_row_ids"], method)
            self.assertNotIn("D-077", proof["operands"]["selected_document_ids"], method)

    def test_expired_denial_is_not_a_dispute_but_simultaneous_denial_is(self):
        state = R.derive("T13", [
            {"op": "update", "collection": "approvals", "id_field": "approval_id",
             "id": "Q-901", "set": {"valid_to": "2027-01-30"}},
        ], label="U-R1-denial-expired")
        for method, result in R.evaluate_all(state).items():
            self.assertEqual(result["coverage"], "covered", method)
            proof = _test_of(_route_eval(result), "R-PROOF")
            self.assertEqual((proof["outcome"], proof["reason"]), ("pass", "documented_approval"), method)
            self.assertEqual(proof["operands"]["disputed"], 0)
        original = H.evaluate(H.all_states()["T13"], "a2_sql")
        self.assertEqual(original["coverage"], "unknown")
        self.assertEqual(_test_of(_route_eval(original), "R-PROOF")["reason"], "disputed_approval")

    def test_through_delivery_requires_one_uninterrupted_approval(self):
        # Two adjacent approvals cover decision and delivery separately; neither alone covers both.
        split = R.derive("T22", [
            {"op": "add", "collection": "approvals", "row": {
                "approval_id": "Q-078", "route_id": "M", "site_id": "MY02", "part_id": "C47",
                "plant_id": "DE01", "authority": "QA_LEAD", "kind": "approval",
                "valid_from": "2027-02-01", "valid_to": "2027-03-01", "source_record_id": "SR-Q077"}},
            {"op": "add", "collection": "approval_documents", "row": {
                "document_id": "D-078", "approval_id": "Q-078", "document_type": "qualification_approval",
                "issued_date": "2027-02-01", "locator": "quality://documents/D-078", "source_record_id": "SR-D077"}},
        ], label="U-R1-split-renewal")
        for method, result in R.evaluate_all(split).items():
            self.assertEqual(result["coverage"], "at_risk", method)
            self.assertEqual(result["covering_sites"], "-", method)
        # One approval covering both decision date and promised delivery qualifies.
        long_approval = R.derive("T22", [
            {"op": "add", "collection": "approvals", "row": {
                "approval_id": "Q-079", "route_id": "M", "site_id": "MY02", "part_id": "C47",
                "plant_id": "DE01", "authority": "QA_LEAD", "kind": "approval",
                "valid_from": "2027-01-01", "valid_to": "2027-03-01", "source_record_id": "SR-Q077"}},
            {"op": "add", "collection": "approval_documents", "row": {
                "document_id": "D-079", "approval_id": "Q-079", "document_type": "qualification_approval",
                "issued_date": "2027-02-01", "locator": "quality://documents/D-079", "source_record_id": "SR-D077"}},
        ], label="U-R1-long-renewal")
        for method, result in R.evaluate_all(long_approval).items():
            self.assertEqual(result["coverage"], "covered", method)
            self.assertEqual(result["covering_sites"], "MY02", method)


if __name__ == "__main__":
    unittest.main()
