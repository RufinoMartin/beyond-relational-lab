"""Run generation, deterministic replay, verification and corruption rejection."""
import contextlib
import copy
import hashlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import _helpers as H
from experiments import run as run_module
from experiments import verify as verify_module


def sha256_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rehash_run(run_dir: Path):
    """Recompute manifest digests after a test tamper, so semantic checks must catch it."""
    manifest_path = run_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    files = {}
    for p in sorted(run_dir.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(run_dir).as_posix()
        if rel in ("manifest.json", "environment.json", "volatile.json"):
            continue
        files[rel] = sha256_file(p)
    manifest["files"] = files
    manifest["inputs"] = {
        name: files[f"inputs/{name}"]
        for name in ("fixture.json", "scenarios.json", "workloads.json")
        if f"inputs/{name}" in files
    }
    for method in manifest["methods"]:
        rel = f"results/{method}.json"
        if rel in files:
            manifest.setdefault("result_digests", {})[method] = files[rel]
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")


class ExperimentRunTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.run_a = cls.root / "run-a"
        cls.run_b = cls.root / "run-b"
        cls.summary_a = run_module.run(str(cls.run_a))
        cls.summary_b = run_module.run(str(cls.run_b))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def fresh_copy(self, name):
        dst = self.root / name
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(self.run_a, dst)
        return dst

    def test_run_outputs_exist_and_manifest_lists_every_deterministic_file(self):
        manifest = json.loads((self.run_a / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["schema_version"], "run-v1")
        self.assertEqual(manifest["methods"], ["a1_sql", "a2_sql", "a2_python"])
        self.assertEqual(len(manifest["supported_cases"]), 29)
        for rel in ("inputs/fixture.json", "inputs/scenarios.json", "inputs/workloads.json",
                    "fixtures/catalogue.json", "transitions.json",
                    "comparison/a_comparison.json", "comparison/b_workload.json",
                    "comparison/method_parity.json", "comparison/coverage_table.json",
                    "results/a1_sql.json", "results/a2_sql.json", "results/a2_python.json",
                    "queries/a1_sql.json", "queries/a2_sql.json", "queries/a2_python.json",
                    "queries/workloads.json"):
            self.assertIn(rel, manifest["files"], rel)
            self.assertTrue((self.run_a / rel).exists(), rel)
        for cid in manifest["supported_cases"]:
            self.assertTrue((self.run_a / "snapshots" / f"{cid}.json").exists(), cid)
            for method in manifest["methods"]:
                self.assertTrue((self.run_a / "snapshots_by_method" / method / f"{cid}.json").exists(), (method, cid))
        env = json.loads((self.run_a / "environment.json").read_text(encoding="utf-8"))
        self.assertEqual(set(env), {"python_version", "python_implementation", "sqlite_version"})
        self.assertTrue(env["python_version"].startswith("3.14"))
        self.assertTrue(env["sqlite_version"].startswith("3.53"))

    def test_two_runs_have_identical_deterministic_content(self):
        ma = json.loads((self.run_a / "manifest.json").read_text(encoding="utf-8"))
        mb = json.loads((self.run_b / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(ma, mb)
        for rel, digest in ma["files"].items():
            self.assertEqual(digest, sha256_file(self.run_b / rel), rel)

    def test_verify_passes_two_fresh_runs(self):
        report = verify_module.verify_runs(str(self.run_a), str(self.run_b))
        self.assertEqual(report["errors"], [], report["errors"][:3])
        self.assertTrue(report["ok"])

    def test_verify_cli_exit_codes(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code_ok = verify_module.main([str(self.run_a), str(self.run_b)])
        self.assertEqual(code_ok, 0)
        corrupt = self.fresh_copy("corrupt-cli")
        (corrupt / "results" / "a1_sql.json").write_text("{}", encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            code_bad = verify_module.main([str(corrupt), str(self.run_b)])
        self.assertNotEqual(code_bad, 0)

    def test_corrupted_bytes_fail_digest_verification(self):
        corrupt = self.fresh_copy("corrupt-bytes")
        p = corrupt / "results" / "a2_sql.json"
        p.write_text(p.read_text(encoding="utf-8") + " ", encoding="utf-8")
        report = verify_module.verify_runs(str(corrupt), str(self.run_b))
        self.assertFalse(report["ok"])
        self.assertIn("digest_mismatch", {e["code"] for e in report["errors"]})

    def test_missing_case_fails_even_with_recomputed_digest(self):
        corrupt = self.fresh_copy("missing-case")
        p = corrupt / "results" / "a1_sql.json"
        doc = json.loads(p.read_text(encoding="utf-8"))
        doc["results"] = [r for r in doc["results"] if r["case_id"] != "T04"]
        p.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        rehash_run(corrupt)
        report = verify_module.verify_runs(str(corrupt), str(self.run_b))
        self.assertFalse(report["ok"])
        self.assertIn("missing_case", {e["code"] for e in report["errors"]})

    def test_wrong_verdict_fails_even_with_recomputed_digest(self):
        corrupt = self.fresh_copy("wrong-verdict")
        p = corrupt / "results" / "a2_sql.json"
        doc = json.loads(p.read_text(encoding="utf-8"))
        for r in doc["results"]:
            if r["case_id"] == "T04":
                r["result"]["coverage"] = "covered"
        p.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        rehash_run(corrupt)
        report = verify_module.verify_runs(str(corrupt), str(self.run_b))
        self.assertFalse(report["ok"])
        self.assertTrue({"key_mismatch", "method_parity_mismatch", "semantic_mismatch"} & {e["code"] for e in report["errors"]})

    def test_semantic_inconsistency_fails_even_with_recomputed_digest(self):
        corrupt = self.fresh_copy("semantic-corrupt")
        p = corrupt / "snapshots" / "T09.json"
        snap = json.loads(p.read_text(encoding="utf-8"))
        snap["measures"]["path_count"] = 1
        p.write_text(json.dumps(snap, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        rehash_run(corrupt)
        report = verify_module.verify_runs(str(corrupt), str(self.run_b))
        self.assertFalse(report["ok"])
        self.assertIn("semantic_mismatch", {e["code"] for e in report["errors"]})

    def test_stale_inputs_fail(self):
        corrupt = self.fresh_copy("stale")
        p = corrupt / "inputs" / "fixture.json"
        doc = json.loads(p.read_text(encoding="utf-8"))
        doc["note"] = "tampered input"
        p.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        rehash_run(corrupt)
        report = verify_module.verify_runs(str(corrupt), str(self.run_b))
        self.assertFalse(report["ok"])
        self.assertIn("stale_input", {e["code"] for e in report["errors"]})

    def test_a_comparison_artifact_reports_parity_and_counts(self):
        doc = json.loads((self.run_a / "comparison" / "a_comparison.json").read_text(encoding="utf-8"))
        self.assertEqual(doc["schema_version"], "a-comparison-v1")
        self.assertEqual(doc["agreement"]["cases_compared"], 29)
        self.assertEqual(doc["agreement"]["differences"], [])
        self.assertIn("counting_units", doc)
        self.assertIn("change_exercise", doc)
        self.assertEqual(doc["change_exercise"]["time"], "unmeasured")
        self.assertIn("shared_code", doc)
        for check in doc["false_implication_checks"]:
            self.assertTrue(check["passed"], check)
        self.assertIn("star_schema_counterexample", doc)

    def test_method_results_and_snapshots_agree_cross_method(self):
        from src.engine import canonical_core
        from src.snapshot import build_snapshot
        states = H.all_states()
        for cid in states:
            results = {m: H.evaluate(states[cid], m) for m in ("a1_sql", "a2_sql", "a2_python")}
            self.assertEqual(canonical_core(results["a1_sql"]), canonical_core(results["a2_sql"]), cid)
            self.assertEqual(canonical_core(results["a2_sql"]), canonical_core(results["a2_python"]), cid)
            snaps = {m: build_snapshot(states[cid], results[m]) for m in results}
            if results["a1_sql"].get("access") == "denied":
                for snap in snaps.values():
                    self.assertEqual(snap, {"access": "denied"})
            else:
                core = lambda s: {k: s[k] for k in ("context", "measures", "rows", "connected_facts")}
                self.assertEqual(core(snaps["a1_sql"]), core(snaps["a2_sql"]), cid)
                self.assertEqual(core(snaps["a2_sql"]), core(snaps["a2_python"]), cid)

    def test_run_outputs_contain_no_personal_paths_or_case_branches(self):
        for p in self.run_a.rglob("*"):
            if p.is_file():
                text = p.read_text(encoding="utf-8", errors="ignore").lower()
                self.assertNotIn("c:\\users", text, p)
                self.assertNotIn("/c/users", text, p)
                for token in verify_module.personal_tokens(H.ROOT):
                    self.assertNotIn(token, text, p)

    def test_profile_markers_come_from_checkout_not_a_fixed_identity(self):
        self.assertIn('exampleuser', verify_module.personal_tokens(Path('Users/ExampleUser/project')))
        self.assertIn('exampleuser', verify_module.personal_tokens(Path('/home/ExampleUser/project')))
        self.assertNotIn('project', verify_module.personal_tokens(Path('/opt/project')))
        self.assertNotIn('ai', verify_module.personal_tokens(Path('/home/ai/project')))
        self.assertIn('/home/ai/', verify_module.personal_tokens(Path('/home/ai/project')))


if __name__ == "__main__":
    unittest.main()
