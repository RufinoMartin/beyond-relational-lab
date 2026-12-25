"""R4 regressions: replay explanations follow the selected state, not stale source notes."""
import unittest

import _helpers as H
import repair01_helpers as R


def _row(snap, row_id):
    matches = [r for r in snap["rows"] if r["row_id"] == row_id]
    if len(matches) != 1:
        raise AssertionError(f"expected one row {row_id}, got {len(matches)}")
    return matches[0]


class R4EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.states = H.all_states()
        cls.snaps = {cid: R.snapshot(state) for cid, state in cls.states.items()}

    def test_capacity_explanation_matches_effective_units(self):
        snap = self.snaps["T07"]
        row = _row(snap, "C-077")
        self.assertEqual(row["fields"]["confirmed_units"], 99)
        self.assertEqual(snap["measures"]["route_units"]["M"], 99)
        self.assertIn("99", row["limitations"])
        self.assertNotIn("100", row["limitations"])
        self.assertTrue(row.get("override_trail"))
        self.assertTrue(any(c.get("op") == "update" and c.get("set", {}).get("confirmed_units") == 99
                            for c in row["override_trail"]))
        source = _row(snap, "SR-CAP-C077")
        self.assertTrue(source.get("superseded_by_scenario_changes"))

    def test_approval_scope_and_missing_dates_follow_effective_fields(self):
        r8 = _row(self.snaps["T08"], "Q-077")
        self.assertEqual(r8["fields"]["plant_id"], "FR01")
        self.assertIn("FR01", r8["limitations"])
        self.assertNotIn("DE01", r8["limitations"])
        r16 = _row(self.snaps["T16"], "Q-077")
        self.assertIsNone(r16["fields"]["valid_to"])
        self.assertIn("missing", r16["limitations"].lower())
        self.assertNotIn("2027-02-01", r16["limitations"])
        r24 = _row(self.snaps["T24"], "Q-077")
        self.assertEqual(r24["fields"]["part_id"], "C48")
        self.assertIn("C48", r24["limitations"])
        self.assertNotIn("C47", r24["limitations"])

    def test_delivery_explanations_match_promised_dates(self):
        r17 = _row(self.snaps["T17"], "L-077")
        self.assertEqual(r17["fields"]["promised_date"], "2027-02-06")
        self.assertIn("2027-02-06", r17["limitations"])
        self.assertNotIn("2027-02-03", r17["limitations"])
        r23 = _row(self.snaps["T23"], "L-077")
        self.assertEqual(r23["fields"]["promised_date"], "2027-02-05")
        self.assertIn("2027-02-05", r23["limitations"])
        self.assertNotIn("2027-02-03", r23["limitations"])

    def test_register_explanations_use_effective_roster_and_completeness(self):
        r6 = _row(self.snaps["T06"], "REG-C47-DE01")
        self.assertEqual(r6["fields"]["complete"], 0)
        self.assertIn("incomplete", r6["limitations"].lower())
        self.assertNotIn("complete candidate", r6["limitations"].lower())
        r3 = _row(self.snaps["T03"], "REG-C47-DE01")
        self.assertIn("MY02", r3["limitations"])
        self.assertIn("TW01", r3["limitations"])
        self.assertIn("complete", r3["limitations"].lower())
        # Explicit complete empty roster and missing register controls.
        rx1 = _row(self.snaps["X01"], "REG-C47-DE01")
        self.assertIn("0", rx1["limitations"])
        self.assertNotIn("TW01", rx1["limitations"])
        self.assertFalse(any(r["row_id"] == "REG-C47-DE01" for r in self.snaps["X02"]["rows"]))

    def test_assessment_counterfactual_and_change_trail_are_explicit(self):
        t19 = self.snaps["T19"]
        self.assertEqual(t19["context"]["as_of"], "2027-01-01")
        text = (t19["changes_from_prior"].get("change_note", "") + " " +
                t19["context"].get("assessment_basis", "")).lower()
        self.assertIn("counterfactual", text)
        self.assertIn("fixed", text)
        trail = self.snaps["T07"]["changes_from_prior"].get("effective_change_trail", [])
        self.assertTrue(any(item.get("state_id") == "T07" and item.get("changes") for item in trail))
        self.assertIn("override_trail", self.snaps["T07"]["changes_from_prior"])

    def test_all_fact_rows_keep_effective_explanation_separate_from_original_note(self):
        for cid, snap in self.snaps.items():
            if snap.get("access") == "denied":
                continue
            with self.subTest(case=cid):
                for row in snap["rows"]:
                    if row["kind"] == "source_record":
                        self.assertIn("original", row["limitations"].lower())
                        self.assertIn("observation", row["limitations"].lower())
                    else:
                        self.assertTrue(row["limitations"], f"{cid} {row['row_id']}")
                        self.assertIsInstance(row.get("original_observation"), dict)
                        self.assertIn("note", row["original_observation"])
                    self.assertIn("override_trail", row)


if __name__ == "__main__":
    unittest.main()
