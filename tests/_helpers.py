"""Shared test helpers. Tests may read the frozen case key; production code may not."""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def read_cases():
    with (ROOT / "spec" / "cases.csv").open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def read_coverage_table():
    with (ROOT / "spec" / "coverage.csv").open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def load_fixture():
    with (ROOT / "data" / "fixture.json").open(encoding="utf-8") as fh:
        return json.load(fh)


def load_scenarios_doc():
    with (ROOT / "data" / "scenarios.json").open(encoding="utf-8") as fh:
        return json.load(fh)


def load_workloads():
    with (ROOT / "data" / "workloads.json").open(encoding="utf-8") as fh:
        return json.load(fh)


def all_states():
    from src.fixtures import build_all_states
    return build_all_states()


def key_cases():
    return [row["id"] for row in read_cases()]


def evaluate(state, method, logger=None):
    from src.engine import evaluate_case
    return evaluate_case(state, method, logger)


def canonical(result):
    from src.engine import canonical_core
    return canonical_core(result)


def find_row(state, collection, **match):
    rows = [r for r in state[collection] if all(r.get(k) == v for k, v in match.items())]
    if len(rows) != 1:
        raise AssertionError(f"expected one row in {collection} matching {match}, got {len(rows)}")
    return rows[0]
