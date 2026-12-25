"""Repository hygiene: no case-ID branches, stdlib only, no spec/docs runtime reads."""
import ast
import re
import unittest
from pathlib import Path

import _helpers as H


ALLOWED_IMPORTS = {
    "__future__", "argparse", "collections", "contextlib", "copy", "csv",
    "datetime", "hashlib", "json", "math", "os", "pathlib", "re", "shutil",
    "sqlite3", "sys", "tempfile", "time", "typing", "unittest",
    "src", "experiments", "fixtures", "policy", "rules", "access", "paths",
    "snapshot", "a1", "a2_sql", "a2_python", "semantics", "engine", "querylog",
    "query_log", "workloads", "run", "verify", "_helpers", "helpers",
}
CASE_ID_PATTERN = re.compile(r"(?<![A-Za-z0-9_])T(?:0[1-9]|1[0-9]|2[0-4])(?![A-Za-z0-9_])")
FORBIDDEN_RUNTIME_READS = ("spec/", "docs/", ".local", "dist/")


class HygieneTests(unittest.TestCase):
    def src_files(self):
        return sorted((H.ROOT / "src").rglob("*.py")) + sorted((H.ROOT / "src").rglob("*.sql"))

    def test_no_case_id_literals_in_production_src(self):
        for path in self.src_files():
            text = path.read_text(encoding="utf-8")
            hits = CASE_ID_PATTERN.findall(text)
            self.assertEqual(hits, [], f"case id literal in {path.relative_to(H.ROOT)}: {hits[:5]}")

    def test_no_expected_case_labels_or_scenario_branches_in_src(self):
        for path in (H.ROOT / "src").rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            if path.name != "fixtures.py":
                self.assertNotIn("scenario_id ==", text, path)
                self.assertNotIn("scenario_id==", text, path)
            self.assertNotIn("if case", text, path)

    def test_only_stdlib_and_local_imports(self):
        files = list((H.ROOT / "src").rglob("*.py")) + list((H.ROOT / "experiments").rglob("*.py"))
        for path in files:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    names = [a.name.split(".")[0] for a in node.names]
                elif isinstance(node, ast.ImportFrom):
                    if node.level:
                        continue
                    names = [(node.module or "").split(".")[0]]
                else:
                    continue
                for name in names:
                    self.assertIn(name, ALLOWED_IMPORTS, f"{path.relative_to(H.ROOT)} imports {name}")

    def test_runner_and_models_do_not_read_spec_docs_or_ignored_material(self):
        runtime_files = list((H.ROOT / "src").rglob("*.py")) + [
            H.ROOT / "experiments" / "run.py",
            H.ROOT / "experiments" / "workloads.py",
        ]
        for path in runtime_files:
            text = path.read_text(encoding="utf-8")
            for token in FORBIDDEN_RUNTIME_READS:
                self.assertNotIn(token, text, f"{path.relative_to(H.ROOT)} mentions {token}")

    def test_only_verification_reads_frozen_key(self):
        for path in (H.ROOT / "src").rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("spec/", text, path)
            self.assertNotIn("cases.csv", text, path)
            self.assertNotIn("coverage.csv", text, path)
        run_text = (H.ROOT / "experiments" / "run.py").read_text(encoding="utf-8")
        self.assertNotIn("cases.csv", run_text)
        self.assertNotIn("coverage.csv", run_text)

    def test_data_files_do_not_mention_case_verdict_words_in_notes(self):
        # Stronger than key names: input change notes stay factual.
        for name in ("fixture.json", "scenarios.json", "workloads.json"):
            text = (H.ROOT / "data" / name).read_text(encoding="utf-8").lower()
            self.assertNotIn("at_risk", text)
            self.assertNotIn("\"covered\"", text)
            self.assertNotIn("impact_paths", text)


if __name__ == "__main__":
    unittest.main()
