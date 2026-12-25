"""R6 regressions: mapping parity and computed change evidence."""
import copy
import json
import tempfile
import unittest
from pathlib import Path

import _helpers as H
import repair01_helpers as R
from experiments import run as run_module
from src.a2_sql import A2SqlEngine


def _mapping_changes(code):
    return [
        {"op": "update", "collection": "site_aliases", "id_field": "alias_code",
         "id": "S201", "set": {"alias_code": code}},
        {"op": "update", "collection": "site_feeds", "id_field": "feed_id",
         "id": "F-201", "set": {"supplier_stated": code}},
        {"op": "update", "collection": "source_records", "id_field": "record_id",
         "id": "SR-S201", "set": {"asserted_value": code}},
        {"op": "update", "collection": "source_records", "id_field": "record_id",
         "id": "SR-ALIAS-S201", "set": {"asserted_value": code}},
        {"op": "update", "collection": "source_records", "id_field": "record_id",
         "id": "SR-FEED-F201", "set": {"asserted_value": code}},
    ]


class R6MappingParityTests(unittest.TestCase):
    def test_renamed_crosswalk_resolves_equivalently_in_all_methods(self):
        state = R.derive("T21", _mapping_changes("S209"), label="U-R6-renamed-crosswalk")
        results = R.evaluate_all(state)
        for method, result in results.items():
            self.assertEqual(result["coverage"], "covered", method)
            outputs = result["mapping_outputs"]
            self.assertEqual(len(outputs), 1, method)
            self.assertEqual(outputs[0]["feed_id"], "F-201")
            self.assertEqual(outputs[0]["stated_value"], "S209")
            self.assertEqual(outputs[0]["resolved_site_id"], "TW01", method)
            self.assertEqual(result["unmapped_items"], [], method)
        snaps = {method: R.snapshot(state, method) for method in results}
        for method, snap in snaps.items():
            cw = [c for c in snap["meaning"]["crosswalks"] if c["stated_value"] == "S209"]
            self.assertEqual(len(cw), 1, method)
            self.assertEqual(cw[0]["target_id"], "TW01")
            self.assertEqual(snap["meaning"]["mapping_outputs"][0]["resolved_site_id"], "TW01", method)
            self.assertEqual(snap["meaning"]["unmapped_items"], [], method)
        # The A1 SQL view resolves the renamed alias from the state facts, not a hardcoded code.
        from src import a1
        db = a1.build_db(state)
        try:
            row = db.execute("SELECT feed_id, supplier_stated, resolved_site_id FROM v_site_feed_resolved").fetchone()
            self.assertEqual(tuple(row), ("F-201", "S209", "TW01"))
        finally:
            db.close()

    def test_genuinely_unmapped_feed_is_explicitly_unresolved(self):
        changes = [
            {"op": "update", "collection": "site_feeds", "id_field": "feed_id",
             "id": "F-201", "set": {"supplier_stated": "S999"}},
            {"op": "update", "collection": "source_records", "id_field": "record_id",
             "id": "SR-FEED-F201", "set": {"asserted_value": "S999"}},
        ]
        state = R.derive("T21", changes, label="U-R6-unmapped-feed")
        results = R.evaluate_all(state)
        for method, result in results.items():
            self.assertEqual(len(result["mapping_outputs"]), 1, method)
            self.assertIsNone(result["mapping_outputs"][0]["resolved_site_id"], method)
            self.assertEqual(result["unmapped_items"],
                             [{"kind": "site_feed", "id": "F-201", "stated_value": "S999"}], method)
            # A feed does not change the order route; S201 remains valid elsewhere.
            self.assertEqual(result["coverage"], "covered", method)
        snap = R.snapshot(state)
        self.assertEqual(snap["meaning"]["unmapped_items"],
                         [{"kind": "site_feed", "id": "F-201", "stated_value": "S999"}])
        roles = [r for r in snap["meaning"]["roles"] if r["role_id"] == "site_feed_supplier"]
        self.assertEqual(len(roles), 1)
        self.assertIsNone(roles[0]["resolved_id"])
        # Original S201 crosswalk still resolves on its own state.
        t21 = H.evaluate(H.all_states()["T21"], "a2_sql")
        self.assertEqual(t21["mapping_outputs"][0]["resolved_site_id"], "TW01")
        self.assertEqual(t21["unmapped_items"], [])


class R6ChangeEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.run_dir = Path(cls.tmp.name) / "r6-run"
        run_module.run(str(cls.run_dir))
        cls.a_doc = json.loads((cls.run_dir / "comparison" / "a_comparison.json").read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_change_evidence_is_computed_and_scoped(self):
        change = self.a_doc["change_exercise"]
        self.assertEqual(change["time"], "unmeasured")
        self.assertIn("observations", change)
        self.assertIn("manual_inventory", change)
        self.assertNotIn("non_target_cases_changed", json.dumps(change))
        obs = change["observations"]
        policy = obs["policy_toggle_all_states"]
        self.assertIn("changed_cases", policy)
        self.assertEqual(policy["changed_count"], len(policy["changed_cases"]))
        self.assertGreater(policy["changed_count"], 0)
        feed = obs["site_feed_toggle_t03_to_t21"]
        self.assertEqual(feed["from"], "T03")
        self.assertEqual(feed["to"], "T21")
        self.assertEqual(feed["changed_fields"], sorted(feed["changed_fields"]))
        self.assertIn("mapping_outputs", feed["changed_fields"])
        # Code-size scopes are separate; no single mixed A2 size is presented as comparable.
        inv = change["manual_inventory"]
        for key in ("a1_sql_lines", "a2_shared_semantics_policy_lines", "a2_sql_path_lines", "a2_python_traversal_lines"):
            self.assertIn(key, inv)
        self.assertNotIn("a2_sql_lines", inv)

    def test_deliberate_non_target_change_cannot_report_zero(self):
        base = {sid: {"coverage": "covered"} for sid in ("T01", "T02")}
        changed = copy.deepcopy(base)
        changed["T02"]["coverage"] = "at_risk"
        delta = run_module.result_delta(base, changed)
        self.assertEqual(delta["changed_cases"], ["T02"])
        self.assertEqual(delta["changed_count"], 1)
        self.assertNotEqual(delta["changed_count"], 0)


if __name__ == "__main__":
    unittest.main()
