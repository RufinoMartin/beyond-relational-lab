"""Repair 02 C: verifier must check study observations and workload evidence against trusted reconstruction."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import repair01_helpers as R
from experiments import run as run_module
from experiments import verify as verify_module


def _edit_json(path, mutate):
    path = Path(path)
    doc = json.loads(path.read_text(encoding="utf-8"))
    mutate(doc)
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")


class Repair02CTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.base_a = cls.root / "base-a"
        cls.base_b = cls.root / "base-b"
        run_module.run(str(cls.base_a))
        run_module.run(str(cls.base_b))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _pair(self, name, mutate_both):
        run_a = R.copy_run(self.base_a, self.root / name / "a")
        run_b = R.copy_run(self.base_b, self.root / name / "b")
        mutate_both(run_a)
        mutate_both(run_b)
        R.rehash_run(run_a)
        R.rehash_run(run_b)
        # The mutated pair remains internally digest-consistent and manifest-equal.
        self.assertEqual(
            json.loads((run_a / "manifest.json").read_text(encoding="utf-8")),
            json.loads((run_b / "manifest.json").read_text(encoding="utf-8")),
        )
        receipt_path = self.root / f"{name}-receipt.json"
        report = verify_module.verify_runs(str(run_a), str(run_b))
        with contextlib.redirect_stdout(io.StringIO()):
            code = verify_module.main([str(run_a), str(run_b), "--receipt", str(receipt_path)])
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        return report, code, receipt

    def test_clean_control_passes_with_87_verified(self):
        report = verify_module.verify_runs(str(self.base_a), str(self.base_b))
        self.assertTrue(report["ok"])
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["summary"]["status_counts"], {"verified": 87, "failed": 0, "unverified": 0})
        receipt_path = self.root / "clean-receipt.json"
        with contextlib.redirect_stdout(io.StringIO()):
            code = verify_module.main([str(self.base_a), str(self.base_b), "--receipt", str(receipt_path)])
        self.assertEqual(code, 0)
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        self.assertTrue(receipt["verified"])
        self.assertEqual(receipt["status_counts"], {"verified": 87, "failed": 0, "unverified": 0})
        self.assertEqual(receipt["error_count"], 0)
        self.assertEqual(receipt["errors"], [])

    def _assert_artifact_rejected(self, report, code, receipt, detail_substrings):
        self.assertFalse(report["ok"])
        self.assertNotEqual(code, 0)
        self.assertFalse(receipt["verified"])
        self.assertTrue(report["errors"], "artifact mutation must produce explicit errors")
        joined = " ".join(str(e.get("detail", "")) for e in report["errors"])
        for substring in detail_substrings:
            self.assertIn(substring, joined)
        # Individual case/method rows are unchanged, so their honest scope stays verified.
        self.assertEqual(receipt["status_counts"], {"verified": 87, "failed": 0, "unverified": 0})
        self.assertEqual(report["summary"]["status_counts"], {"verified": 87, "failed": 0, "unverified": 0})

    def test_policy_observation_count_mutation_rejected(self):
        def mutate(run):
            _edit_json(
                run / "comparison" / "a_comparison.json",
                lambda d: d["change_exercise"]["observations"]["policy_toggle_all_states"].__setitem__(
                    "decision_changed_count", 0
                ),
            )
        report, code, receipt = self._pair("c1-policy-count", mutate)
        self._assert_artifact_rejected(report, code, receipt, ["a_comparison.json", "decision_changed_count"])
        self.assertTrue(any(e["code"] in ("comparison_invalid", "comparison_mismatch") for e in report["errors"]))

    def test_workload_query_entries_wiped_rejected(self):
        def mutate(run):
            _edit_json(run / "queries" / "workloads.json", lambda d: d.__setitem__("entries", []))
        report, code, receipt = self._pair("c2-workload-queries", mutate)
        self._assert_artifact_rejected(report, code, receipt, ["queries/workloads.json"])
        self.assertTrue(any(e["code"] in ("workload_invalid", "workload_query_mismatch") for e in report["errors"]))

    def test_both_artifact_mutations_rejected(self):
        def mutate(run):
            _edit_json(
                run / "comparison" / "a_comparison.json",
                lambda d: d["change_exercise"]["observations"]["policy_toggle_all_states"].__setitem__(
                    "decision_changed_count", 0
                ),
            )
            _edit_json(run / "queries" / "workloads.json", lambda d: d.__setitem__("entries", []))
        report, code, receipt = self._pair("c3-both", mutate)
        self._assert_artifact_rejected(report, code, receipt, ["a_comparison.json", "queries/workloads.json"])
        codes = {e["code"] for e in report["errors"]}
        self.assertTrue(any(c in codes for c in ("comparison_invalid", "comparison_mismatch")))
        self.assertTrue(any(c in codes for c in ("workload_invalid", "workload_query_mismatch")))

    def test_reported_workload_value_change_with_equal_flag_true_rejected(self):
        def mutate(run):
            def change(doc):
                for check in doc["checks"]:
                    if check["check"] == "direct_lookup_t03":
                        check["sql"]["confirmed_units"] = 999
                        # Leave equal/all_equal true: only trusted comparison can catch this.
                        self.assertTrue(check["equal"])
                        break
                else:
                    raise AssertionError("direct_lookup_t03 check missing")
                self.assertTrue(doc["all_equal"])
            _edit_json(run / "comparison" / "b_workload.json", change)
        report, code, receipt = self._pair("c4-workload-value", mutate)
        self._assert_artifact_rejected(report, code, receipt, ["b_workload.json", "confirmed_units"])
        self.assertTrue(any(e["code"] in ("workload_invalid", "comparison_mismatch") for e in report["errors"]))


if __name__ == "__main__":
    unittest.main()
