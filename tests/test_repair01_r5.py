"""R5 regressions: equal replays with wrong evidence must fail verification."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import repair01_helpers as R
from experiments import run as run_module
from experiments import verify as verify_module


def _edit_json(path, fn):
    doc = json.loads(path.read_text(encoding="utf-8"))
    fn(doc)
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")


class R5VerifyEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.run_a = cls.root / "base-a"
        cls.run_b = cls.root / "base-b"
        run_module.run(str(cls.run_a))
        run_module.run(str(cls.run_b))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def mutated_pair(self, name, mutator):
        a = R.copy_run(self.run_a, self.root / f"{name}-a")
        b = R.copy_run(self.run_b, self.root / f"{name}-b")
        mutator(a)
        mutator(b)
        R.rehash_run(a)
        R.rehash_run(b)
        return a, b

    def assert_rejected(self, name, mutator):
        a, b = self.mutated_pair(name, mutator)
        report = verify_module.verify_runs(str(a), str(b))
        self.assertFalse(report["ok"], name)
        self.assertTrue(report["errors"], name)
        return report

    def test_unmutated_pair_passes(self):
        report = verify_module.verify_runs(str(self.run_a), str(self.run_b))
        self.assertEqual(report["errors"], [])

    def test_snapshot_measure_mutation_rejected_in_both_copies(self):
        def mutate(run):
            _edit_json(run / "snapshots" / "T07.json",
                       lambda d: d["measures"]["route_units"].__setitem__("M", 101))
        report = self.assert_rejected("route-units", mutate)
        self.assertTrue(any("T07" in (e.get("where") or "") or "T07" in e["detail"] or "route_units" in e["detail"]
                            for e in report["errors"]), report["errors"][:3])

    def test_query_evidence_rows_mutation_rejected(self):
        def mutate(run):
            def edit(doc):
                matches = [e for e in doc["entries"] if e["query_id"] == "T07:capacity"]
                self.assertEqual(len(matches), 1)
                matches[0]["rows"] = []
            _edit_json(run / "queries" / "a2_sql.json", edit)
        self.assert_rejected("query-rows", mutate)

    def test_both_snapshot_and_query_mutations_rejected(self):
        def mutate(run):
            _edit_json(run / "snapshots" / "T07.json",
                       lambda d: d["measures"]["route_units"].__setitem__("M", 101))
            def edit(doc):
                for e in doc["entries"]:
                    if e["query_id"] == "T07:capacity":
                        e["rows"] = []
            _edit_json(run / "queries" / "a2_sql.json", edit)
        self.assert_rejected("both", mutate)

    def test_cross_case_query_locator_rejected(self):
        def mutate(run):
            _edit_json(run / "snapshots" / "T07.json",
                       lambda d: d.__setitem__("query_refs", ["queries/a2_sql.json#T03:capacity"]))
        self.assert_rejected("locator-case", mutate)

    def test_snapshot_coverage_mutation_remains_rejected(self):
        def mutate(run):
            _edit_json(run / "snapshots" / "T07.json",
                       lambda d: d["reasoning"]["coverage_rule"].__setitem__("outcome", "covered"))
        self.assert_rejected("coverage", mutate)

    def test_per_method_snapshot_mutation_rejected(self):
        def mutate(run):
            _edit_json(run / "snapshots_by_method" / "a1_sql" / "T07.json",
                       lambda d: d["measures"]["route_units"].__setitem__("M", 101))
        self.assert_rejected("per-method", mutate)

    def test_verification_receipt_is_outside_runs_and_wrappers_stay_pending(self):
        receipt = self.root / "receipt-r5.json"
        manifest_before = R.sha256_file(self.run_a / "manifest.json")
        code = verify_module.main([str(self.run_a), str(self.run_b), "--receipt", str(receipt)])
        self.assertEqual(code, 0)
        self.assertTrue(receipt.exists())
        doc = json.loads(receipt.read_text(encoding="utf-8"))
        self.assertEqual(doc["schema_version"], "verification-receipt-v1")
        self.assertTrue(doc["verified"])
        self.assertEqual(doc["runs"]["run_a"]["manifest_sha256"], manifest_before)
        self.assertEqual(doc["status_counts"].get("failed", 0), 0)
        self.assertEqual(doc["status_counts"].get("unverified", 0), 0)
        self.assertGreater(doc["status_counts"].get("verified", 0), 0)
        self.assertEqual(doc["cases"]["T07"]["a2_sql"], "verified")
        self.assertEqual(doc["cases"]["T15"]["a2_sql"], "verified")
        # The immutable run wrappers keep pending_key_check and the run was not modified.
        self.assertEqual(R.sha256_file(self.run_a / "manifest.json"), manifest_before)
        results = json.loads((self.run_a / "results" / "a2_sql.json").read_text(encoding="utf-8"))
        self.assertTrue(all(e["verification_status"] == "pending_key_check" for e in results["results"]))
        self.assertFalse(any("receipt" in p.name for p in self.run_a.rglob("*")))

    def test_failing_pair_receipt_marks_failed_and_verified_false(self):
        def mutate(run):
            _edit_json(run / "snapshots" / "T07.json",
                       lambda d: d["measures"]["route_units"].__setitem__("M", 101))
        a, b = self.mutated_pair("receipt-fail", mutate)
        receipt = self.root / "receipt-fail.json"
        with contextlib.redirect_stdout(io.StringIO()):
            code = verify_module.main([str(a), str(b), "--receipt", str(receipt)])
        self.assertNotEqual(code, 0)
        doc = json.loads(receipt.read_text(encoding="utf-8"))
        self.assertFalse(doc["verified"])
        self.assertGreater(doc["status_counts"].get("failed", 0), 0)
        self.assertEqual(doc["cases"]["T07"]["a2_sql"], "failed")


if __name__ == "__main__":
    unittest.main()
