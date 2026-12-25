"""Independent verification of two fresh replay runs against the frozen key and structural invariants."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

from src.engine import METHODS, canonical_core

ROOT = Path(__file__).resolve().parent.parent
REQUIRED_WORKLOADS = {
    "deeper_chain_open", "deeper_chain_broken", "direct_lookup_t03", "direct_lookup_t07",
    "group_aggregation_t09", "group_aggregation_t10", "convergence_cycle_t10",
    "update_t03_to_t04", "capacity_update_t03_t07_t03", "noop_control",
}
ALLOWED_RESULT_KEYS = {
    "access", "state_id", "exposed", "impact_paths", "distinct_exposed_orders", "coverage",
    "covering_sites", "covering_site_ids", "route_verdicts", "route_evaluations",
    "structural_paths", "impact_paths_detail", "coverage_paths", "cycle_witness", "diagnostics",
    "disruptions", "register", "coverage_inputs", "paths_bounds", "query_refs",
}
SNAPSHOT_KEYS = {
    "state_id", "fixture_version", "policy", "context", "measures", "rows", "meaning",
    "connected_facts", "reasoning", "changes_from_prior",
}


def personal_tokens(root):
    """Detect profile leaks from the checkout path without storing a real account name."""
    tokens = ["c:\\users", "/c/users", "/users/", "/home/"]
    parts = root.as_posix().lower().split("/")
    for parent, account in zip(parts, parts[1:]):
        if parent in ("users", "home") and account:
            tokens.append(f"/{parent}/{account}/")
            if len(account) >= 5:
                tokens.append(account)
            break
    return tuple(tokens)


PERSONAL_TOKENS = personal_tokens(ROOT)


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _read_json(path):
    with Path(path).open(encoding="utf-8") as fh:
        return json.load(fh)


def _coverage(any_pass, any_unknown, register_complete):
    if any_pass:
        return "covered"
    if any_unknown or not register_complete:
        return "unknown"
    return "at_risk"


def _route_check(result):
    """Recompute verdicts, coverage inputs and coverage from route tests; return diagnostics."""
    problems = []
    evs = result.get("route_evaluations", [])
    verdicts = {}
    pass_sites = []
    any_pass = False
    any_unknown = False
    for ev in evs:
        outcomes = [t.get("outcome") for t in ev.get("tests", [])]
        if len(outcomes) != 7:
            problems.append(f"route {ev.get('route_id')} has {len(outcomes)} tests")
        expected = "fail" if "fail" in outcomes else ("unknown" if "unknown" in outcomes else "pass")
        if ev.get("verdict") != expected:
            problems.append(f"route {ev.get('route_id')} verdict {ev.get('verdict')} != {expected}")
        verdicts[ev.get("route_id")] = expected
        if expected == "pass":
            any_pass = True
            pass_sites.append(ev.get("site_id"))
        if expected == "unknown":
            any_unknown = True
    if result.get("route_verdicts") != verdicts:
        problems.append("route_verdicts inconsistent with route_evaluations")
    inputs = result.get("coverage_inputs", {})
    reg_complete = bool(result.get("register", {}).get("present")) and bool(result.get("register", {}).get("complete"))
    expected_inputs = {
        "any_pass": any_pass,
        "any_unknown": any_unknown,
        "register_complete": reg_complete,
    }
    if inputs != expected_inputs:
        problems.append(f"coverage_inputs {inputs} != {expected_inputs}")
    expected_coverage = _coverage(any_pass, any_unknown, reg_complete)
    if result.get("coverage") != expected_coverage:
        problems.append(f"coverage {result.get('coverage')} != {expected_coverage}")
    pass_sites = sorted(set(pass_sites))
    if result.get("covering_site_ids") != pass_sites:
        problems.append("covering_site_ids mismatch")
    expected_sites = "+".join(pass_sites) if pass_sites else "-"
    if result.get("covering_sites") != expected_sites:
        problems.append("covering_sites mismatch")
    impact = result.get("impact_paths_detail", [])
    aliases = sorted({p["alias"] for p in impact if p.get("alias")})
    expected_paths = "+".join(aliases) if aliases else "-"
    if result.get("impact_paths") != expected_paths:
        problems.append(f"impact_paths {result.get('impact_paths')} != {expected_paths}")
    if result.get("exposed") != (1 if impact else 0):
        problems.append("exposed mismatch")
    orders = sorted({p["nodes"][-1] for p in impact})
    if result.get("distinct_exposed_orders") != len(orders):
        problems.append("distinct_exposed_orders mismatch")
    structural_keys = {(tuple(p["nodes"]), tuple(p["edges"])) for p in result.get("structural_paths", [])}
    for p in impact:
        if (tuple(p["nodes"]), tuple(p["edges"])) not in structural_keys:
            problems.append("impact path not present in structural paths")
    for p in result.get("coverage_paths", []):
        if verdicts.get(p.get("route_id")) != "pass":
            problems.append("coverage path route is not passing")
    return problems


def _query_ids(run_dir, queries_doc):
    return {entry["query_id"] for entry in queries_doc.get("entries", [])}


def _check_locators(refs, method, query_ids):
    problems = []
    prefix = f"queries/{method}.json#"
    for ref in refs:
        if not isinstance(ref, str) or not ref.startswith(prefix) or ref[len(prefix):] not in query_ids:
            problems.append(f"unresolved query locator {ref}")
    return problems


_TRUSTED_CACHE = {}


def _trusted_reconstruction(data_dir):
    """Rebuild trusted expectations from current data with trusted code; never executes replay SQL."""
    data_dir = Path(data_dir)
    key = tuple(_sha(data_dir / name) for name in ("fixture.json", "scenarios.json", "workloads.json"))
    if key in _TRUSTED_CACHE:
        return _TRUSTED_CACHE[key]
    from src.engine import evaluate_case
    from src.fixtures import build_all_states
    from src.querylog import QueryLogger
    from src.snapshot import build_snapshot

    states = build_all_states()
    trusted = {
        "states": states,
        "results": {m: {} for m in METHODS},
        "snapshots": {m: {} for m in METHODS},
        "queries": {m: {} for m in METHODS},
        "query_refs": {m: {} for m in METHODS},
    }
    for method in METHODS:
        for sid in sorted(states):
            logger = QueryLogger()
            result = evaluate_case(states[sid], method, logger=logger)
            trusted["results"][method][sid] = result
            if result.get("access") == "denied":
                trusted["snapshots"][method][sid] = {"access": "denied"}
                trusted["query_refs"][method][sid] = None
            else:
                trusted["snapshots"][method][sid] = build_snapshot(states[sid], result)
                trusted["query_refs"][method][sid] = [
                    f"queries/{method}.json#{e['query_id']}"
                    for e in logger.entries if e["query_id"].startswith(sid + ":")
                ]
            trusted["queries"][method][sid] = logger.entries
    _TRUSTED_CACHE[key] = trusted
    return trusted


def _query_evidence_difference(run_entries, expected_entries):
    run_ids = [e.get("query_id") for e in run_entries]
    exp_ids = [e.get("query_id") for e in expected_entries]
    if run_ids != exp_ids:
        missing = sorted(set(exp_ids) - set(run_ids))
        extra = sorted(set(run_ids) - set(exp_ids))
        if missing or extra:
            return f"query ids differ; missing={missing[:4]}, extra={extra[:4]}"
        return "query evidence order differs"
    for got, exp in zip(run_entries, expected_entries):
        if got != exp:
            fields = sorted(k for k in set(got) | set(exp) if got.get(k) != exp.get(k))
            return f"query {exp.get('query_id')} differs in fields {fields}"
    return "query evidence differs"


_STUDY_CACHE = {}


def _trusted_study(data_dir, trusted):
    """Rebuild deterministic study observations and workload evidence with trusted code, never replay SQL."""
    data_dir = Path(data_dir)
    key = tuple(_sha(data_dir / name) for name in ("fixture.json", "scenarios.json", "workloads.json"))
    if key in _STUDY_CACHE:
        return _STUDY_CACHE[key]
    from src.fixtures import load_scenario_defs, load_workloads
    from src.querylog import QueryLogger
    from experiments import run as run_module
    from experiments.workloads import run_workloads

    states = trusted["states"]
    results_by_method = {
        method: {
            "results": [
                {"case_id": sid, "method": method, "result": trusted["results"][method][sid]}
                for sid in sorted(states)
            ]
        }
        for method in METHODS
    }
    a_expected = run_module._build_a_comparison(states, results_by_method, load_scenario_defs())
    workload_logger = QueryLogger()
    b_expected = run_workloads(states=states, workloads_doc=load_workloads(), logger=workload_logger)
    workload_queries = {
        "schema_version": "queries-v1",
        "method": "workload_sql",
        "note": "Executed SQL statements for B workload comparisons.",
        "entries": workload_logger.entries,
    }
    study = {
        "a_comparison": a_expected,
        "b_workload": b_expected,
        "workload_queries": workload_queries,
    }
    _STUDY_CACHE[key] = study
    return study


def _json_diff_paths(got, expected, prefix="", limit=8):
    """Return short leaf paths where a replay artifact differs from trusted reconstruction."""
    problems = []

    def short(value):
        text = repr(value)
        return text if len(text) <= 120 else text[:117] + "..."

    def walk(a, b, path):
        if len(problems) >= limit:
            return
        if isinstance(a, dict) and isinstance(b, dict):
            for key in sorted(set(a) | set(b)):
                if len(problems) >= limit:
                    return
                child = f"{path}.{key}" if path else key
                if key not in a:
                    problems.append(f"{child}: missing (expected {short(b[key])})")
                elif key not in b:
                    problems.append(f"{child}: unexpected {short(a[key])}")
                else:
                    walk(a[key], b[key], child)
            return
        if isinstance(a, list) and isinstance(b, list):
            if len(a) != len(b):
                problems.append(f"{path or '<root>'}: length observed {len(a)} expected {len(b)}")
                return
            for index, (x, y) in enumerate(zip(a, b)):
                if len(problems) >= limit:
                    return
                walk(x, y, f"{path}[{index}]")
            return
        if a != b:
            problems.append(f"{path or '<root>'}: observed {short(a)} expected {short(b)}")

    walk(got, expected, prefix)
    return problems


def _receipt_document(report, run_a, run_b):
    counts = {"verified": 0, "unverified": 0, "failed": 0}
    for cid, statuses in report.get("case_status", {}).items():
        for method, status in statuses.items():
            counts[status] = counts.get(status, 0) + 1

    def manifest_sha(run):
        path = Path(run) / "manifest.json"
        return _sha(path) if path.is_file() else None

    return {
        "schema_version": "verification-receipt-v1",
        "verified": bool(report.get("ok")),
        "scope_note": (
            "Receipt is written outside the immutable run directories. It records verifier status for this "
            "local reconstruction against the supplied runs and frozen key; it is not a tamper-proof signature."
        ),
        "runs": {
            "run_a": {"manifest_sha256": manifest_sha(run_a)},
            "run_b": {"manifest_sha256": manifest_sha(run_b)},
        },
        "status_counts": counts,
        "cases": report.get("case_status", {}),
        "summary": report.get("summary", {}),
        "error_count": len(report.get("errors", [])),
        "errors": report.get("errors", []),
    }


def verify_runs(run_a, run_b, spec_dir=None, data_dir=None):
    run_a = Path(run_a)
    run_b = Path(run_b)
    spec_dir = Path(spec_dir) if spec_dir is not None else ROOT / "spec"
    data_dir = Path(data_dir) if data_dir is not None else ROOT / "data"
    errors = []

    def err(code, detail, where=None):
        errors.append({"code": code, "detail": str(detail), "where": where})

    manifests = {}
    for label, run in (("run_a", run_a), ("run_b", run_b)):
        path = run / "manifest.json"
        if not path.exists():
            err("missing_manifest", f"manifest.json not found", label)
            continue
        try:
            manifests[label] = _read_json(path)
        except Exception as exc:  # malformed JSON
            err("malformed_manifest", str(exc), label)
    if len(manifests) != 2:
        return {"ok": False, "errors": errors, "summary": {"error_count": len(errors)}}

    manifest_a = manifests["run_a"]
    manifest_b = manifests["run_b"]
    for label, run, manifest in (("run_a", run_a, manifest_a), ("run_b", run_b, manifest_b)):
        if manifest.get("schema_version") != "run-v1":
            err("manifest_invalid", "schema_version is not run-v1", label)
        if set(manifest.get("methods", [])) != set(METHODS) or len(manifest.get("methods", [])) != len(METHODS):
            err("manifest_invalid", "methods list mismatch", label)
        cases = manifest.get("supported_cases")
        if not isinstance(cases, list) or not cases or len(cases) != len(set(cases)):
            err("manifest_invalid", "supported_cases missing/empty/duplicated", label)
            cases = cases or []
        files_map = manifest.get("files")
        if not isinstance(files_map, dict) or not files_map:
            err("manifest_invalid", "files map missing", label)
            files_map = {}
        for rel, digest in sorted(files_map.items()):
            path = run / rel
            if not path.is_file():
                err("missing_file", f"listed file does not exist: {rel}", label)
            elif _sha(path) != digest:
                err("digest_mismatch", f"sha256 differs for {rel}", label)
        allowed = set(files_map) | {"manifest.json", "environment.json", "volatile.json"}
        for path in sorted(run.rglob("*")):
            if path.is_file():
                rel = path.relative_to(run).as_posix()
                if rel not in allowed:
                    err("unexpected_file", f"file not listed in manifest: {rel}", label)

        inputs = manifest.get("inputs", {})
        current_fixture = _read_json(data_dir / "fixture.json")
        if manifest.get("fixture_version") != current_fixture.get("fixture_version"):
            err("stale_fixture", "manifest fixture_version differs from current inputs", label)
        for name in ("fixture.json", "scenarios.json", "workloads.json"):
            expected_digest = inputs.get(name)
            ipath = run / "inputs" / name
            if expected_digest is None or not ipath.is_file():
                err("missing_input", f"input copy missing: {name}", label)
                continue
            actual_digest = _sha(ipath)
            if actual_digest != expected_digest:
                err("input_digest_mismatch", f"input digest mismatch: {name}", label)
            if files_map.get(f"inputs/{name}") != expected_digest:
                err("input_digest_mismatch", f"files map disagrees for inputs/{name}", label)
            current_path = data_dir / name
            if not current_path.is_file() or _sha(current_path) != expected_digest:
                err("stale_input", f"run input differs from current data/{name}", label)

        result_digests = manifest.get("result_digests", {})
        for method in METHODS:
            rpath = run / "results" / f"{method}.json"
            if not rpath.is_file():
                err("missing_result_file", f"results/{method}.json missing", label)
            elif result_digests.get(method) != _sha(rpath):
                err("result_digest_mismatch", f"result digest mismatch for {method}", label)

        env_path = run / "environment.json"
        if not env_path.is_file():
            err("missing_file", "environment.json missing", label)
        else:
            env = _read_json(env_path)
            if not {"python_version", "python_implementation", "sqlite_version"}.issubset(env):
                err("environment_invalid", "environment.json missing version fields", label)
            if any(k in env for k in ("platform", "user", "home", "hostname")):
                err("environment_invalid", "environment.json contains machine identifiers", label)

        # No personal paths in any text file of the run package.
        for path in sorted(run.rglob("*")):
            if not path.is_file():
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="ignore").lower()
            except Exception:
                continue
            for token in PERSONAL_TOKENS:
                if token in text:
                    err("personal_path_leak", f"contains personal path token in {path.relative_to(run).as_posix()}", label)

    if manifest_a != manifest_b:
        differing = sorted(k for k in set(manifest_a) | set(manifest_b) if manifest_a.get(k) != manifest_b.get(k))
        err("manifest_mismatch", f"deterministic manifests differ in keys: {differing}")
    files_a = manifest_a.get("files", {})
    files_b = manifest_b.get("files", {})
    if set(files_a) != set(files_b):
        err("replay_mismatch", "deterministic file lists differ between runs")
    else:
        for rel in sorted(files_a):
            if files_a[rel] != files_b.get(rel):
                err("replay_mismatch", f"deterministic content differs: {rel}")
            elif (run_a / rel).is_file() and (run_b / rel).is_file() and not ((run_a / rel).read_bytes() == (run_b / rel).read_bytes()):
                err("replay_mismatch", f"bytes differ despite equal digest: {rel}")

    supported_cases = list(manifest_a.get("supported_cases", []))
    if manifest_b.get("supported_cases") != supported_cases:
        err("manifest_mismatch", "supported_cases differ between runs")

    # ---- results ----
    results_by_method = {}
    query_ids_by_method = {}
    for method in METHODS:
        rpath = run_a / "results" / f"{method}.json"
        qpath = run_a / "queries" / f"{method}.json"
        if not rpath.is_file() or not qpath.is_file():
            err("missing_result_file", f"missing results or queries for {method}")
            results_by_method[method] = {}
            query_ids_by_method[method] = set()
            continue
        try:
            doc = _read_json(rpath)
            qdoc = _read_json(qpath)
        except Exception as exc:
            err("malformed_result", f"{method}: {exc}")
            results_by_method[method] = {}
            query_ids_by_method[method] = set()
            continue
        if doc.get("method") != method:
            err("malformed_result", f"result file method field mismatch: {method}")
        qids = _query_ids(run_a, qdoc)
        query_ids_by_method[method] = qids
        per_case = {}
        for entry in doc.get("results", []):
            cid = entry.get("case_id")
            if cid in per_case:
                err("duplicate_case", f"duplicate case {cid} in {method}")
            if entry.get("method") != method:
                err("malformed_result", f"entry method mismatch {cid} {method}")
            if cid not in supported_cases:
                err("unexpected_case", f"case {cid} not in supported_cases ({method})")
            if not isinstance(entry.get("result"), dict):
                err("malformed_result", f"result missing for {cid} ({method})")
                continue
            per_case[cid] = entry["result"]
            if entry.get("errors"):
                err("result_errors", f"non-empty errors for {cid} ({method}): {entry['errors']}")
        for cid in supported_cases:
            if cid not in per_case:
                err("missing_case", f"case {cid} missing from {method}")
        results_by_method[method] = per_case

    # ---- key comparison and result invariants ----
    cases_path = spec_dir / "cases.csv"
    with cases_path.open(encoding="utf-8", newline="") as fh:
        key_rows = list(csv.DictReader(fh))
    key_ids = [row["id"] for row in key_rows]
    for cid in key_ids:
        if cid not in supported_cases:
            err("missing_case", f"supported_cases lacks key case {cid}")
    for method in METHODS:
        per_case = results_by_method.get(method, {})
        for row in key_rows:
            cid = row["id"]
            if cid not in per_case:
                continue
            res = per_case[cid]
            where = f"{method}:{cid}"
            if row["access"] == "denied":
                if res != {"access": "denied"}:
                    err("denied_leak", f"denied case result is not exactly the refusal projection: {sorted(res)}", where)
                continue
            if res.get("access") == "denied":
                err("key_mismatch", f"unexpected refusal for allowed case", where)
                continue
            missing_keys = ALLOWED_RESULT_KEYS - set(res)
            if missing_keys:
                err("malformed_result", f"missing keys {sorted(missing_keys)}", where)
                continue
            if res.get("access") != "allow":
                err("malformed_result", "access must be allow", where)
            checks = {
                "exposed": int(row["exposed"]),
                "impact_paths": row["impact_paths"],
                "distinct_exposed_orders": int(row["distinct_exposed_orders"]),
                "coverage": row["coverage"],
                "covering_sites": row["covering_sites"],
            }
            for field, expected in checks.items():
                if res.get(field) != expected:
                    err("key_mismatch", f"{field}: observed {res.get(field)!r} expected {expected!r}", where)
            for problem in _route_check(res):
                err("semantic_mismatch", problem, where)
            refs = res.get("query_refs", [])
            if not isinstance(refs, list):
                err("malformed_result", "query_refs must be a list", where)
                refs = []
            if method in ("a1_sql", "a2_sql") and not refs:
                err("broken_query_locator", "allowed SQL result has no query locators", where)
            for problem in _check_locators(refs, method, query_ids_by_method.get(method, set())):
                err("broken_query_locator", problem, where)

    # ---- trusted local reconstruction and actual query evidence ----
    trusted = _trusted_reconstruction(data_dir)
    for method in METHODS:
        qpath = run_a / "queries" / f"{method}.json"
        run_entries = []
        if qpath.is_file():
            try:
                run_entries = _read_json(qpath).get("entries", [])
            except Exception:
                run_entries = []
        expected_entries = []
        for sid in sorted(trusted["states"]):
            expected_entries.extend(trusted["queries"][method].get(sid, []))
        if run_entries != expected_entries:
            err("query_evidence_mismatch", _query_evidence_difference(run_entries, expected_entries), method)
    for method in METHODS:
        per_case = results_by_method.get(method, {})
        for cid in supported_cases:
            if cid not in per_case or cid not in trusted["states"]:
                continue
            res = per_case[cid]
            exp = trusted["results"][method][cid]
            where = f"{method}:{cid}"
            if exp.get("access") == "denied":
                if res != {"access": "denied"}:
                    err("denied_leak", "denied trusted reconstruction but result is not the exact refusal projection", where)
                continue
            if res.get("access") == "denied":
                err("key_mismatch", "unexpected refusal vs trusted reconstruction", where)
                continue
            run_core = dict(res)
            run_refs = run_core.pop("query_refs", None)
            if run_core != exp:
                fields = sorted(k for k in set(run_core) | set(exp) if run_core.get(k) != exp.get(k))
                err("semantic_mismatch", f"result differs from trusted reconstruction in fields {fields}", where)
            expected_refs = trusted["query_refs"][method].get(cid)
            if run_refs != expected_refs:
                err("broken_query_locator", "result query_refs differ from case- and method-correct trusted locators", where)

    # ---- cross-method parity ----
    for cid in supported_cases:
        avail = [m for m in METHODS if cid in results_by_method.get(m, {})]
        if len(avail) == len(METHODS):
            cores = {m: canonical_core(results_by_method[m][cid]) for m in METHODS}
            if not (cores["a1_sql"] == cores["a2_sql"] == cores["a2_python"]):
                err("method_parity_mismatch", f"canonical results differ across methods", cid)

    # ---- snapshots ----
    spec_access = {row["id"]: row["access"] for row in key_rows}
    for cid in supported_cases:
        spath = run_a / "snapshots" / f"{cid}.json"
        if not spath.is_file():
            err("missing_snapshot", f"snapshots/{cid}.json missing", cid)
            continue
        try:
            snap = _read_json(spath)
        except Exception as exc:
            err("malformed_snapshot", f"{cid}: {exc}")
            continue
        denied = spec_access.get(cid) == "denied"
        if cid not in spec_access:
            denied = results_by_method.get("a2_sql", {}).get(cid, {}).get("access") == "denied"
        if denied:
            if snap != {"access": "denied"}:
                err("denied_leak", f"denied snapshot is not exactly the refusal projection", cid)
        elif snap.get("access") == "denied":
            err("denied_leak", "allowed snapshot unexpectedly refused", cid)
        else:
            missing_keys = SNAPSHOT_KEYS - set(snap)
            if missing_keys:
                err("malformed_snapshot", f"missing keys {sorted(missing_keys)}", cid)
                continue
            if snap.get("state_id") != cid:
                err("semantic_mismatch", "snapshot state_id mismatch", cid)
            measures = snap.get("measures", {})
            cf = snap.get("connected_facts", {})
            reasoning = snap.get("reasoning", {})
            ctx = snap.get("context", {})
            res = results_by_method.get("a2_sql", {}).get(cid)
            if res is None or res.get("access") == "denied":
                err("semantic_mismatch", "allowed snapshot without matching allowed result", cid)
                continue
            if measures.get("grain") != "distinct order":
                err("semantic_mismatch", "measures grain is not distinct order", cid)
            if measures.get("distinct_exposed_orders") != len(measures.get("order_ids", [])):
                err("semantic_mismatch", "measures distinct count != order_ids length", cid)
            terminal_orders = sorted({p["nodes"][-1] for p in cf.get("impact_paths", [])})
            if measures.get("order_ids") != terminal_orders:
                err("semantic_mismatch", "order_ids differ from impact path terminals", cid)
            if measures.get("path_count") != len(cf.get("impact_paths", [])):
                err("semantic_mismatch", "path_count differs from impact path count", cid)
            if measures.get("required_units") != ctx.get("component", {}).get("quantity"):
                err("semantic_mismatch", "required_units differs from context component quantity", cid)
            if measures.get("distinct_exposed_orders") != res.get("distinct_exposed_orders"):
                err("semantic_mismatch", "snapshot measures differ from canonical result", cid)
            if cf.get("impact_paths") != res.get("impact_paths_detail"):
                err("semantic_mismatch", "snapshot impact paths differ from result", cid)
            if cf.get("structural_paths") != res.get("structural_paths"):
                err("semantic_mismatch", "snapshot structural paths differ from result", cid)
            if cf.get("coverage_paths") != res.get("coverage_paths"):
                err("semantic_mismatch", "snapshot coverage paths differ from result", cid)
            if cf.get("cycle_witness") != res.get("cycle_witness"):
                err("semantic_mismatch", "snapshot cycle witness differs from result", cid)
            if reasoning.get("route_tests") != res.get("route_evaluations"):
                err("semantic_mismatch", "snapshot reasoning route tests differ from result", cid)
            # Recompute coverage from reasoning.route_tests
            recomputed_verdicts = {}
            any_pass = False
            any_unknown = False
            pass_sites = []
            for ev in reasoning.get("route_tests", []):
                outcomes = [t.get("outcome") for t in ev.get("tests", [])]
                verdict = "fail" if "fail" in outcomes else ("unknown" if "unknown" in outcomes else "pass")
                recomputed_verdicts[ev.get("route_id")] = verdict
                any_pass = any_pass or verdict == "pass"
                any_unknown = any_unknown or verdict == "unknown"
                if verdict == "pass":
                    pass_sites.append(ev.get("site_id"))
                if ev.get("verdict") != verdict:
                    err("semantic_mismatch", f"snapshot route verdict inconsistent for {ev.get('route_id')}", cid)
            inputs = reasoning.get("coverage_rule", {}).get("inputs", {})
            reg_complete = bool(ctx.get("completeness", {}).get("present")) and bool(ctx.get("completeness", {}).get("complete"))
            expected_inputs = {"any_pass": any_pass, "any_unknown": any_unknown, "register_complete": reg_complete}
            if inputs != expected_inputs:
                err("semantic_mismatch", f"snapshot coverage inputs {inputs} != {expected_inputs}", cid)
            expected_cov = _coverage(any_pass, any_unknown, reg_complete)
            if reasoning.get("coverage_rule", {}).get("outcome") != expected_cov:
                err("semantic_mismatch", "snapshot coverage rule outcome inconsistent", cid)
            if res.get("coverage") != expected_cov:
                err("semantic_mismatch", "result coverage inconsistent with snapshot reasoning", cid)
            if res.get("covering_sites") != ("+".join(sorted(set(pass_sites))) if pass_sites else "-"):
                err("semantic_mismatch", "covering sites inconsistent with reasoning", cid)
            # Connected fact references
            node_ids = {n["id"] for n in cf.get("nodes", [])}
            edge_ids = {e["edge_id"] for e in cf.get("edges", [])}
            for e in cf.get("edges", []):
                if e.get("subject_id") not in node_ids or e.get("object_id") not in node_ids:
                    err("semantic_mismatch", f"edge {e.get('edge_id')} references unknown node", cid)
            for group in ("structural_paths", "impact_paths", "coverage_paths"):
                for path in cf.get(group, []):
                    if path.get("nodes", [None])[0] != path.get("origin") or path.get("nodes", [None])[-1] != "O-1042":
                        err("semantic_mismatch", f"{group} path endpoints invalid", cid)
                    if not set(path.get("edges", [])).issubset(edge_ids):
                        err("semantic_mismatch", f"{group} path references unknown edge", cid)
                    if not set(path.get("nodes", [])).issubset(node_ids):
                        err("semantic_mismatch", f"{group} path references unknown node", cid)
            for witness in cf.get("cycle_witness", []):
                if not set(witness.get("edges", [])).issubset(edge_ids):
                    err("semantic_mismatch", "cycle witness references unknown edge", cid)
            base = snap.get("changes_from_prior", {}).get("base")
            if base not in set(supported_cases) | {"opening", None}:
                err("semantic_mismatch", f"unknown base state {base}", cid)
            snap_refs = snap.get("query_refs", [])
            if not isinstance(snap_refs, list):
                err("malformed_snapshot", "query_refs must be a list", cid)
                snap_refs = []
            for problem in _check_locators(snap_refs, "a2_sql", query_ids_by_method.get("a2_sql", set())):
                err("broken_query_locator", f"snapshot {cid}: {problem}")
            exp_snap = trusted["snapshots"]["a2_sql"].get(cid)
            if exp_snap is None:
                err("semantic_mismatch", "no trusted snapshot reconstruction for allowed case", cid)
            else:
                snap_core = {k: v for k, v in snap.items() if k != "query_refs"}
                if snap_core != exp_snap:
                    fields = sorted(k for k in set(snap_core) | set(exp_snap) if snap_core.get(k) != exp_snap.get(k))
                    err("semantic_mismatch", f"snapshot differs from trusted reconstruction in fields {fields}", cid)
                if snap.get("query_refs") != trusted["query_refs"]["a2_sql"].get(cid):
                    err("broken_query_locator", "snapshot query_refs differ from case-correct trusted locators", cid)
        # per-method snapshot files
        for method in METHODS:
            mpath = run_a / "snapshots_by_method" / method / f"{cid}.json"
            if not mpath.is_file():
                err("missing_snapshot", f"snapshots_by_method/{method}/{cid}.json missing", cid)
                continue
            try:
                msnap = _read_json(mpath)
            except Exception as exc:
                err("malformed_snapshot", f"{method}/{cid}: {exc}")
                continue
            if denied:
                if msnap != {"access": "denied"}:
                    err("denied_leak", f"denied per-method snapshot is not exactly the refusal projection ({method})", cid)
            elif msnap.get("access") == "denied":
                err("denied_leak", f"allowed per-method snapshot refused ({method})", cid)
            elif not SNAPSHOT_KEYS.issubset(msnap):
                err("malformed_snapshot", f"missing keys in per-method snapshot ({method})", cid)
            else:
                exp_msnap = trusted["snapshots"][method].get(cid)
                if exp_msnap is None:
                    err("semantic_mismatch", f"no trusted snapshot reconstruction for ({method})", cid)
                else:
                    msnap_core = {k: v for k, v in msnap.items() if k != "query_refs"}
                    if msnap_core != exp_msnap:
                        fields = sorted(k for k in set(msnap_core) | set(exp_msnap) if msnap_core.get(k) != exp_msnap.get(k))
                        err("semantic_mismatch", f"per-method snapshot ({method}) differs from trusted reconstruction in fields {fields}", cid)
                    if msnap.get("query_refs") != trusted["query_refs"][method].get(cid):
                        err("broken_query_locator", f"per-method snapshot ({method}) query_refs differ from case-correct trusted locators", cid)

    # ---- comparison artifacts ----
    def load_artifact(rel, code):
        path = run_a / rel
        if not path.is_file():
            err(code, f"missing {rel}")
            return None
        try:
            return _read_json(path)
        except Exception as exc:
            err(code, f"malformed {rel}: {exc}")
            return None

    a_doc = load_artifact("comparison/a_comparison.json", "comparison_invalid")
    if a_doc is not None:
        ok = (
            a_doc.get("schema_version") == "a-comparison-v1"
            and a_doc.get("agreement", {}).get("cases_compared") == len(supported_cases)
            and a_doc.get("agreement", {}).get("differences") == []
            and isinstance(a_doc.get("counting_units"), dict)
            and isinstance(a_doc.get("change_exercise"), dict)
            and a_doc.get("change_exercise", {}).get("time") == "unmeasured"
            and isinstance(a_doc.get("shared_code"), list) and a_doc.get("shared_code")
            and isinstance(a_doc.get("star_schema_counterexample"), str)
            and all(c.get("passed") for c in a_doc.get("false_implication_checks", []))
            and len(a_doc.get("false_implication_checks", [])) >= 10
        )
        if not ok:
            err("comparison_invalid", "a_comparison.json fails contract checks")
        expected_a = _trusted_study(data_dir, trusted)["a_comparison"]
        if a_doc != expected_a:
            differences = _json_diff_paths(a_doc, expected_a)
            err(
                "comparison_invalid",
                "a_comparison.json differs from trusted reconstruction at " + "; ".join(differences),
                "comparison/a_comparison.json",
            )

    b_doc = load_artifact("comparison/b_workload.json", "workload_invalid")
    if b_doc is not None:
        checks = b_doc.get("checks", [])
        names = {c.get("check") for c in checks}
        if not b_doc.get("all_equal") or not checks or not all(c.get("equal") for c in checks):
            err("workload_invalid", "b_workload.json has a failed or empty check list")
        missing = REQUIRED_WORKLOADS - names
        if missing:
            err("missing_workload_check", f"missing workload checks {sorted(missing)}")
        if b_doc.get("parameters", {}).get("elapsed_time") != "unmeasured":
            err("workload_invalid", "B workload elapsed_time must be unmeasured")
        expected_b = _trusted_study(data_dir, trusted)["b_workload"]
        if b_doc != expected_b:
            differences = _json_diff_paths(b_doc, expected_b)
            err(
                "workload_invalid",
                "b_workload.json differs from trusted reconstruction at " + "; ".join(differences),
                "comparison/b_workload.json",
            )

    bq = load_artifact("queries/workloads.json", "workload_invalid")
    if bq is not None:
        if not isinstance(bq.get("entries"), list):
            err("workload_invalid", "queries/workloads.json entries must be a list")
        expected_bq = _trusted_study(data_dir, trusted)["workload_queries"]
        if bq != expected_bq:
            differences = _json_diff_paths(bq, expected_bq)
            err(
                "workload_invalid",
                "queries/workloads.json differs from trusted reconstruction at " + "; ".join(differences),
                "queries/workloads.json",
            )

    parity = load_artifact("comparison/method_parity.json", "parity_artifact_invalid")
    if parity is not None:
        if parity.get("agree") is not True or parity.get("differences") != [] or parity.get("cases_compared") != len(supported_cases):
            err("method_parity_mismatch", "method_parity.json reports differences")

    cov_artifact = load_artifact("comparison/coverage_table.json", "coverage_table_invalid")
    if cov_artifact is not None:
        with (spec_dir / "coverage.csv").open(encoding="utf-8", newline="") as fh:
            expected_cov = {
                (int(r["any_pass"]), int(r["any_unknown"]), int(r["complete"])): r["coverage"]
                for r in csv.DictReader(fh)
            }
        for engine in ("a1_sql", "a2_python"):
            rows = cov_artifact.get(engine, [])
            got = {(int(r["any_pass"]), int(r["any_unknown"]), int(r["complete"])): r["coverage"] for r in rows}
            if got != expected_cov:
                err("coverage_table_mismatch", f"{engine} coverage table differs from frozen table")

    transitions = load_artifact("transitions.json", "transition_invalid")
    if transitions is not None:
        known = set(supported_cases)
        if set(transitions.get("states", {})) != known:
            err("transition_invalid", "transitions states differ from supported_cases")
        for t in transitions.get("transitions", []) + transitions.get("invalid_transitions", []):
            if t.get("from") not in known or t.get("to") not in known:
                err("transition_invalid", f"transition references unknown state: {t.get('from')}->{t.get('to')}")
                break

    catalogue = load_artifact("fixtures/catalogue.json", "catalogue_invalid")
    if catalogue is not None:
        ids = {s.get("state_id") for s in catalogue.get("scenarios", [])}
        if ids != set(supported_cases):
            err("catalogue_invalid", "catalogue scenarios differ from supported_cases")
        if not catalogue.get("source_records") or not catalogue.get("relationship_direction"):
            err("catalogue_invalid", "catalogue missing source records or relationship direction")

    query_entries = 0
    for method in METHODS:
        qpath = run_a / "queries" / f"{method}.json"
        if qpath.is_file():
            query_entries += len(_read_json(qpath).get("entries", []))

    case_status = {}
    for cid in supported_cases:
        case_status[cid] = {}
        for method in METHODS:
            if cid not in results_by_method.get(method, {}) or cid not in trusted["states"]:
                case_status[cid][method] = "unverified"
                continue
            failed = False
            for item in errors:
                where = item.get("where")
                code = item.get("code")
                detail = str(item.get("detail", ""))
                if where == f"{method}:{cid}":
                    failed = True
                    break
                if where == method and code == "query_evidence_mismatch":
                    failed = True
                    break
                if where == cid and code in (
                    "method_parity_mismatch", "semantic_mismatch", "malformed_snapshot",
                    "denied_leak", "broken_query_locator", "missing_snapshot",
                ):
                    if (code == "method_parity_mismatch" or method == "a2_sql"
                            or f"({method})" in detail or f"/{method}/" in detail or "per-method" in detail):
                        failed = True
                        break
            case_status[cid][method] = "failed" if failed else "verified"
    status_counts = {"verified": 0, "unverified": 0, "failed": 0}
    for statuses in case_status.values():
        for status in statuses.values():
            status_counts[status] = status_counts.get(status, 0) + 1

    summary = {
        "methods": list(METHODS),
        "cases": len(supported_cases),
        "key_cases_checked": len(key_ids),
        "query_entries": query_entries,
        "snapshots": len(list((run_a / "snapshots").glob("*.json"))) if (run_a / "snapshots").is_dir() else 0,
        "workload_checks": len(b_doc.get("checks", [])) if isinstance(b_doc, dict) else 0,
        "error_count": len(errors),
        "status_counts": status_counts,
    }
    return {
        "ok": not errors,
        "errors": errors,
        "summary": summary,
        "case_status": case_status,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Verify two reproducible pilot runs and their deterministic parity.")
    parser.add_argument("run_a")
    parser.add_argument("run_b")
    parser.add_argument("--receipt", help="write a digest-bound verification receipt outside the immutable runs")
    args = parser.parse_args(argv)
    report = verify_runs(args.run_a, args.run_b)
    if args.receipt:
        receipt_path = Path(args.receipt)
        run_dirs = [Path(args.run_a).resolve(), Path(args.run_b).resolve()]
        try:
            resolved_receipt = receipt_path.resolve()
        except OSError:
            resolved_receipt = receipt_path
        inside = any(resolved_receipt == run or run in resolved_receipt.parents for run in run_dirs)
        if inside:
            print("VERIFY ERROR: receipt must be written outside the immutable run directories")
            return 2
        receipt_path.parent.mkdir(parents=True, exist_ok=True)
        receipt = _receipt_document(report, args.run_a, args.run_b)
        receipt_path.write_text(
            json.dumps(receipt, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    if report["ok"]:
        s = report["summary"]
        print(
            "VERIFY OK: "
            f"{s['cases']} cases x {len(s['methods'])} methods, {s['key_cases_checked']} frozen key cases, "
            f"{s['query_entries']} executed query records, {s['snapshots']} snapshots, "
            f"{s['workload_checks']} workload checks, 0 errors"
        )
        return 0
    print(f"VERIFY FAILED: {len(report['errors'])} error(s)")
    for item in report["errors"][:10]:
        location = f" [{item['where']}]" if item.get("where") else ""
        print(f"- {item['code']}{location}: {item['detail']}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
