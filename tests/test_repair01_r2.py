"""R2 regressions: inconsistent keys and units never pass as valid supply."""
import copy
import unittest

import _helpers as H
import repair01_helpers as R
from src.engine import METHODS, evaluate_case
from src.fixtures import FixtureError, validate_state


MUTATIONS = [
    ("approval_site", "approvals", "approval_id", "Q-077", {"site_id": "TW01"}, "inconsistent_reference"),
    ("capacity_site", "capacity_commitments", "commitment_id", "C-077", {"site_id": "TW01"}, "inconsistent_reference"),
    ("delivery_site", "delivery_promises", "promise_id", "L-077", {"site_id": "TW01"}, "inconsistent_reference"),
    ("register_candidate_site", "register_candidates", "route_id", "M", {"site_id": "TW01"}, "inconsistent_reference"),
    ("capacity_unit", "capacity_commitments", "commitment_id", "C-077", {"unit": "kg"}, "inconsistent_unit"),
]


class R2ConsistencyTests(unittest.TestCase):
    def test_each_inconsistent_key_or_unit_is_rejected_with_typed_error(self):
        for name, coll, id_field, ident, updates, expected_code in MUTATIONS:
            with self.subTest(mutation=name):
                state = R.derive("T03", [
                    {"op": "update", "collection": coll, "id_field": id_field, "id": ident, "set": updates},
                ], label=f"U-R2-{name}")
                with self.assertRaises(FixtureError) as ctx:
                    validate_state(state)
                self.assertEqual(ctx.exception.code, expected_code)
                self.assertTrue(ctx.exception.detail)

    def test_defensive_evaluation_never_relabels_or_covers_through_invalid_evidence(self):
        for name, coll, id_field, ident, updates, _code in MUTATIONS:
            with self.subTest(mutation=name):
                state = R.derive("T03", [
                    {"op": "update", "collection": coll, "id_field": id_field, "id": ident, "set": updates},
                ], label=f"U-R2-eval-{name}")
                for method in METHODS:
                    result = evaluate_case(state, method)
                    self.assertNotEqual(result.get("coverage"), "covered", f"{name} {method}")
                    self.assertEqual(result.get("covering_sites"), "-", f"{name} {method}")

    def test_t03_stays_valid_and_wrong_scope_controls_remain_business_negatives(self):
        states = H.all_states()
        validate_state(states["T03"])
        self.assertEqual(H.evaluate(states["T03"], "a2_sql")["coverage"], "covered")
        for cid in ("T08", "T24"):
            state = states[cid]
            validate_state(state)  # wrong plant / part is not malformed input
            result = H.evaluate(state, "a2_sql")
            self.assertEqual(result["coverage"], "at_risk", cid)
            self.assertEqual(result["covering_sites"], "-", cid)


if __name__ == "__main__":
    unittest.main()
