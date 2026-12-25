"""Repair 02 A: missing-proof diagnostics must name the proof selected by R-PROOF."""
import copy
import unittest

import _helpers as H
import repair01_helpers as R
from src.engine import METHODS, evaluate_case, canonical_core
from src.fixtures import validate_state
from src.snapshot import build_snapshot


def _renewal_changes(renewal_id, with_document):
    approval_source = f"SR-R02-Q-{renewal_id}"
    changes = [
        {"op": "add", "collection": "source_records", "row": {
            "record_id": approval_source, "source_system": "quality", "record_type": "approval",
            "asserted_value": renewal_id, "observed_date": "2027-02-01",
            "locator": f"quality://approvals/{renewal_id}",
            "note": f"{renewal_id} renewal approval: MY02, DE01/C47, QA_LEAD, [2027-02-01, 2027-03-01)"}},
        {"op": "add", "collection": "approvals", "row": {
            "approval_id": renewal_id, "route_id": "M", "site_id": "MY02",
            "part_id": "C47", "plant_id": "DE01", "authority": "QA_LEAD",
            "kind": "approval", "valid_from": "2027-02-01", "valid_to": "2027-03-01",
            "source_record_id": approval_source}},
    ]
    if with_document:
        document_id = f"D-R02-{renewal_id}"
        document_source = f"SR-R02-D-{renewal_id}"
        changes.extend([
            {"op": "add", "collection": "source_records", "row": {
                "record_id": document_source, "source_system": "quality", "record_type": "document",
                "asserted_value": document_id, "observed_date": "2027-02-01",
                "locator": f"quality://documents/{document_id}",
                "note": f"Supporting proof for renewal {renewal_id}"}},
            {"op": "add", "collection": "approval_documents", "row": {
                "document_id": document_id, "approval_id": renewal_id,
                "document_type": "qualification_approval", "issued_date": "2027-02-01",
                "locator": f"quality://documents/{document_id}", "source_record_id": document_source}},
        ])
    return changes


def _proof(result, route_id="M"):
    for ev in result["route_evaluations"]:
        if ev["route_id"] == route_id:
            for test in ev["tests"]:
                if test["rule_id"] == "R-PROOF":
                    return test
    raise AssertionError(f"no R-PROOF test for route {route_id}")


def _missing_doc(snapshot, route_id="M"):
    entries = [
        m for m in snapshot["reasoning"]["missing"]
        if m.get("code") == "missing_document" and m.get("route_id") == route_id
    ]
    return entries


class Repair02ATests(unittest.TestCase):
    def _state(self, renewal_id, with_document, reverse=False):
        state = R.derive("T04", _renewal_changes(renewal_id, with_document), label=f"U-R02-A-{renewal_id}-{with_document}-{reverse}")
        if reverse:
            state["approvals"] = list(reversed(state["approvals"]))
            state["approval_documents"] = list(reversed(state["approval_documents"]))
        validate_state(state)
        return state

    def test_renewal_controls_missing_owner_selected_proof_and_reversal(self):
        cases = [
            ("Q-002", False, "unknown", True, None),
            ("Q-078", False, "unknown", True, None),
            ("Q-002", True, "covered", False, "pass"),
            ("Q-078", True, "covered", False, "pass"),
        ]
        for renewal_id, with_doc, expected_coverage, expect_missing, expected_proof_outcome in cases:
            for reverse in (False, True):
                state = self._state(renewal_id, with_doc, reverse=reverse)
                for method in METHODS:
                    with self.subTest(renewal=renewal_id, doc=with_doc, reverse=reverse, method=method):
                        result = evaluate_case(state, method)
                        route_verdict = result["route_verdicts"]["M"]
                        if with_doc:
                            self.assertEqual(result["coverage"], "covered")
                            self.assertEqual(route_verdict, "pass")
                        else:
                            self.assertEqual(result["coverage"], "unknown")
                            self.assertEqual(route_verdict, "unknown")
                        proof = _proof(result)
                        self.assertEqual(proof["operands"]["selected_approval_id"], renewal_id)
                        if with_doc:
                            doc_id = f"D-R02-{renewal_id}"
                            self.assertEqual(proof["outcome"], "pass")
                            self.assertEqual(proof["reason"], "documented_approval")
                            self.assertEqual(set(proof["supporting_row_ids"]), {renewal_id, doc_id})
                        else:
                            self.assertEqual(proof["outcome"], "unknown")
                            self.assertEqual(proof["reason"], "missing_approval_document")
                            self.assertEqual(proof["supporting_row_ids"], [renewal_id])
                        snapshot = build_snapshot(state, result)
                        missing = _missing_doc(snapshot)
                        if expect_missing:
                            self.assertEqual(len(missing), 1)
                            entry = missing[0]
                            self.assertEqual(entry["approval_id"], renewal_id)
                            self.assertEqual(entry["supporting_row_ids"], [renewal_id])
                            self.assertEqual(entry["required"], "supporting_document")
                            self.assertEqual(entry["route_id"], "M")
                            self.assertEqual(entry["rule_id"], "R-PROOF")
                            self.assertNotIn("Q-077", entry["supporting_row_ids"])
                            # Selected evidence agrees between proof operands and missing diagnostic.
                            self.assertEqual(entry["approval_id"], proof["operands"]["selected_approval_id"])
                            self.assertEqual(entry["supporting_row_ids"], proof["supporting_row_ids"])
                        else:
                            self.assertEqual(missing, [])
                        # Snapshot route tests carry the same selected proof evidence.
                        route_m = [e for e in snapshot["reasoning"]["route_tests"] if e["route_id"] == "M"][0]
                        snap_proof = [t for t in route_m["tests"] if t["rule_id"] == "R-PROOF"][0]
                        self.assertEqual(snap_proof["operands"]["selected_approval_id"], renewal_id)

    def test_reversing_input_order_does_not_change_decisions_or_missing_owner(self):
        for renewal_id, with_doc in (("Q-002", False), ("Q-078", False), ("Q-078", True)):
            normal = self._state(renewal_id, with_doc, reverse=False)
            reversed_state = self._state(renewal_id, with_doc, reverse=True)
            for method in METHODS:
                self.assertEqual(
                    canonical_core(evaluate_case(normal, method)),
                    canonical_core(evaluate_case(reversed_state, method)),
                    f"{renewal_id} {with_doc} {method}",
                )
                snap_n = build_snapshot(normal, evaluate_case(normal, method))
                snap_r = build_snapshot(reversed_state, evaluate_case(reversed_state, method))
                miss_n = _missing_doc(snap_n)
                miss_r = _missing_doc(snap_r)
                if with_doc:
                    self.assertEqual((miss_n, miss_r), ([], []))
                else:
                    self.assertEqual([m["approval_id"] for m in miss_n], [renewal_id])
                    self.assertEqual([m["approval_id"] for m in miss_r], [renewal_id])
                    self.assertEqual(miss_n[0]["supporting_row_ids"], [renewal_id])
                    self.assertEqual(miss_r[0]["supporting_row_ids"], [renewal_id])

    def test_t05_missing_owner_unchanged(self):
        state = H.all_states()["T05"]
        for method in METHODS:
            result = evaluate_case(state, method)
            proof = _proof(result)
            self.assertEqual(proof["outcome"], "unknown")
            self.assertEqual(proof["reason"], "missing_approval_document")
            self.assertEqual(proof["operands"]["selected_approval_id"], "Q-077")
            self.assertEqual(proof["supporting_row_ids"], ["Q-077"])
            snapshot = build_snapshot(state, result)
            missing = _missing_doc(snapshot)
            self.assertEqual(len(missing), 1, method)
            self.assertEqual(missing[0]["approval_id"], "Q-077")
            self.assertEqual(missing[0]["supporting_row_ids"], ["Q-077"])

    def test_documented_expired_approval_alone_stays_non_missing_control(self):
        state = R.derive("T04", [], label="U-R02-A-expired-alone")
        validate_state(state)
        for method in METHODS:
            result = evaluate_case(state, method)
            self.assertEqual(result["route_verdicts"]["M"], "fail")
            proof = _proof(result)
            self.assertEqual(proof["operands"]["selected_approval_id"], "Q-077")
            self.assertEqual(proof["outcome"], "pass")  # proof itself is documented; dates expire separately
            snapshot = build_snapshot(state, result)
            self.assertEqual(_missing_doc(snapshot), [])


if __name__ == "__main__":
    unittest.main()
