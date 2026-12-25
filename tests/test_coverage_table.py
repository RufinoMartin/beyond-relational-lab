"""Coverage partition tests against the frozen truth table (all 8 rows)."""
import unittest

import _helpers as H
from src.policy import decide_coverage


class CoverageTableTests(unittest.TestCase):
    def test_python_coverage_rule_matches_frozen_table(self):
        rows = H.read_coverage_table()
        self.assertEqual(len(rows), 8)
        for row in rows:
            got = decide_coverage(bool(int(row["any_pass"])), bool(int(row["any_unknown"])), bool(int(row["complete"])))
            self.assertEqual(got, row["coverage"], row)

    def test_sql_coverage_rule_matches_frozen_table(self):
        from src.a1 import coverage_rule_rows
        got_rows = coverage_rule_rows()
        self.assertEqual(len(got_rows), 8)
        got = {
            (int(r["any_pass"]), int(r["any_unknown"]), int(r["complete"])): r["coverage"]
            for r in got_rows
        }
        for row in H.read_coverage_table():
            key = (int(row["any_pass"]), int(row["any_unknown"]), int(row["complete"]))
            self.assertEqual(got[key], row["coverage"], row)


if __name__ == "__main__":
    unittest.main()
