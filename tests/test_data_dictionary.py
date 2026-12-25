"""Data dictionary and fixture-shape checks that need no implementation logic."""
import json
import re
import unittest
from pathlib import Path

import _helpers as H


EXPECTED_IDS = [f"T{i:02d}" for i in range(1, 25)] + ["X01", "X02", "X03", "X04", "X05"]


class DataDictionaryTests(unittest.TestCase):
    def test_fixture_and_scenarios_parse(self):
        fixture = H.load_fixture()
        scenarios = H.load_scenarios_doc()
        self.assertEqual(fixture["schema_version"], "fixture-v1")
        self.assertEqual(fixture["fixture_version"], "factory-v1")
        self.assertEqual(scenarios["root"], "opening")
        ids = [s["id"] for s in scenarios["scenarios"]]
        self.assertEqual(len(ids), len(set(ids)), "scenario ids must be unique")
        self.assertEqual(sorted(ids), sorted(EXPECTED_IDS))

    def test_scenario_bases_are_resolvable_and_key_controls_are_linked(self):
        scenarios = {s["id"]: s for s in H.load_scenarios_doc()["scenarios"]}
        known = set(scenarios) | {"opening"}
        for sid, s in scenarios.items():
            self.assertIn(s["base"], known, f"{sid} has unknown base {s['base']}")
        # The two adverse controls named in the handoff.
        self.assertEqual(scenarios["T04"]["base"], "T03")
        self.assertEqual(scenarios["T05"]["base"], "T03", "T05 must start at T03, not T04")
        self.assertEqual(scenarios["T21"]["base"], "T03")
        self.assertEqual(scenarios["T22"]["base"], "T21")
        self.assertEqual(scenarios["T09"]["base"], "T03")
        self.assertEqual(scenarios["T10"]["base"], "T09")
        self.assertEqual(scenarios["T20"]["base"], "T01")
        self.assertEqual(scenarios["T12"]["base"], "T02")
        self.assertEqual(scenarios["T15"]["base"], "T14")
        self.assertEqual(scenarios["T18"]["base"], "T03")

    def test_no_expected_verdict_keys_in_input_data(self):
        forbidden = {
            "coverage", "covered", "at_risk", "exposed", "impact_paths",
            "covering_sites", "distinct_exposed_orders", "verdict", "winning",
            "any_pass", "any_unknown",
        }

        def walk(node, path=""):
            if isinstance(node, dict):
                for k, v in node.items():
                    self.assertNotIn(k, forbidden, f"forbidden expected-output key {path}.{k}")
                    walk(v, f"{path}.{k}")
            elif isinstance(node, list):
                for i, v in enumerate(node):
                    walk(v, f"{path}[{i}]")

        walk(H.load_fixture(), "fixture")
        walk(H.load_scenarios_doc(), "scenarios")
        walk(H.load_workloads(), "workloads")

    def test_source_record_references_resolve_in_fixture(self):
        fixture = H.load_fixture()
        known = {r["record_id"] for r in fixture["source_records"]}
        collections = [
            "legal_entities", "sites", "site_aliases", "ownership", "parts",
            "orders", "order_requirements", "routes", "edges", "approvals",
            "approval_documents", "capacity_commitments", "delivery_promises",
            "site_availability", "disruptions", "register_statements",
        ]
        for coll in collections:
            for row in fixture[coll]:
                ref = row.get("source_record_id")
                if ref is not None:
                    self.assertIn(ref, known, f"{coll} row references unknown source record {ref}")

    def test_workload_expected_sequence_is_fixed_before_run(self):
        w = H.load_workloads()
        chain = w["deeper_chain"]
        self.assertEqual(
            chain["expected_nodes_at_2027_01_31"],
            ["W-S1", "W-P1", "W-S2", "W-P2", "W-S3", "W-P3", "W-S4", "W-OUT"],
        )
        self.assertEqual(chain["expected_nodes_at_2027_07_01"], [])
        ids_in_edges = {e["subject_id"] for e in chain["additions"]["edges"]} | {
            e["object_id"] for e in chain["additions"]["edges"]
        }
        self.assertIn(chain["off_path_branch_node"], ids_in_edges)

    def test_all_key_check_labels_are_present_in_cases_file(self):
        rows = H.read_cases()
        self.assertEqual([r["id"] for r in rows], [f"T{i:02d}" for i in range(1, 25)])
        for row in rows:
            self.assertTrue(re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", row["check"]), row["check"])


if __name__ == "__main__":
    unittest.main()
