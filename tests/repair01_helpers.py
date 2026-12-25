"""Helpers for repair-01 regression probes (unlabelled controls, no case-specific logic)."""
import copy
import hashlib
import json
from pathlib import Path

import _helpers as H
from src.engine import METHODS, evaluate_case
from src.fixtures import build_state, load_opening, load_scenario_defs, validate_state


def derive(base, changes, label="U-REPAIR01"):
    """Build an unlabelled control through the public fixture path."""
    opening = load_opening()
    defs = load_scenario_defs()
    custom = {"id": label, "base": base, "change_note": "unlabelled repair regression control", "changes": changes}
    state = build_state(label, opening=opening, scenario_defs=defs + [custom])
    return state


def evaluate_all(state, validate=True, methods=METHODS):
    if validate:
        validate_state(state)
    return {method: evaluate_case(state, method) for method in methods}


def snapshot(state, method="a2_sql"):
    from src.snapshot import build_snapshot
    result = evaluate_case(state, method)
    return build_snapshot(state, result)


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def rehash_run(run_dir):
    """Recompute manifest file digests after a deliberate test mutation in a temp copy."""
    manifest_path = Path(run_dir) / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    files = {}
    for p in sorted(Path(run_dir).rglob("*")):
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
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def copy_run(src, dst):
    import shutil
    dst = Path(dst)
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    return dst
