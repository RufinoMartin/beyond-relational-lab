"""Traversal result normalisation and common result assembly."""

MAX_DEPTH = 16
MAX_ROWS = 5000


def normalize_walks(raw_rows, edge_route_map, route_aliases, order_id, max_depth, max_rows,
                    rows_returned, row_bound_hit, depth_truncated=False):
    """Turn raw walk rows (simple prefixes, cycle rows, boundary rows) into paths and diagnostics."""
    simple = {}
    cycles = {}
    for row in raw_rows:
        nodes = list(row["nodes"])
        edges = list(row["edges"])
        if row.get("is_cycle"):
            repeated = nodes[-1]
            idx = nodes[:-1].index(repeated)
            cycle_nodes = nodes[idx:]
            cycle_edges = edges[idx:]
            key = tuple(cycle_nodes)
            if key not in cycles:
                cycles[key] = {"nodes": cycle_nodes, "edges": cycle_edges}
        else:
            if nodes and nodes[-1] == order_id:
                key = tuple(nodes)
                if key not in simple:
                    route_ids = sorted({edge_route_map[e] for e in edges if edge_route_map.get(e)})
                    route_id = route_ids[0] if len(route_ids) == 1 else None
                    alias = route_aliases.get(route_id, route_id) if route_id else None
                    simple[key] = {
                        "alias": alias,
                        "route_id": route_id,
                        "origin": row["origin"],
                        "nodes": nodes,
                        "edges": edges,
                    }
    structural = sorted(simple.values(), key=lambda p: (p["alias"] or "", p["nodes"]))
    cycle_list = sorted(cycles.values(), key=lambda c: c["nodes"])
    row_hit = bool(row_bound_hit)
    depth_hit = bool(depth_truncated)
    bound_hit = row_hit or depth_hit
    diagnostics = []
    if bound_hit:
        diagnostics.append({
            "code": "traversal_bound_hit",
            "max_rows": max_rows,
            "max_depth": max_depth,
            "row_limit_hit": row_hit,
            "depth_truncated": depth_hit,
        })
    if cycle_list:
        diagnostics.append({"code": "cycle_detected", "witness_count": len(cycle_list), "bounded": True})
    return {
        "structural_paths": structural,
        "cycle_witness": cycle_list,
        "diagnostics": diagnostics,
        "paths_bounds": {
            "max_depth": max_depth,
            "max_rows": max_rows,
            "rows_returned": rows_returned,
            "row_limit_hit": row_hit,
            "depth_truncated": depth_hit,
            "bound_hit": bound_hit,
            "complete": not bound_hit,
        },
    }


def normalize_discover_output(walk_result):
    return {
        "simple_paths": walk_result["structural_paths"],
        "cycle_witness": walk_result["cycle_witness"],
        "diagnostics": walk_result["diagnostics"],
        "bounds": walk_result["paths_bounds"],
    }


def _combine_walks(structural_walk, impact_walk):
    if impact_walk is None:
        return structural_walk["cycle_witness"], structural_walk["diagnostics"], structural_walk["paths_bounds"]
    sb = structural_walk["paths_bounds"]
    ib = impact_walk["paths_bounds"]
    row_hit = bool(sb["row_limit_hit"] or ib["row_limit_hit"])
    depth_hit = bool(sb["depth_truncated"] or ib["depth_truncated"])
    bound_hit = row_hit or depth_hit
    bounds = {
        "max_depth": sb["max_depth"],
        "max_rows": sb["max_rows"],
        "rows_returned": sb["rows_returned"] + ib["rows_returned"],
        "row_limit_hit": row_hit,
        "depth_truncated": depth_hit,
        "bound_hit": bound_hit,
        "complete": not bound_hit,
        "structural_bounds": sb,
        "impact_bounds": ib,
    }
    cycles = {}
    for cycle in list(structural_walk["cycle_witness"]) + list(impact_walk["cycle_witness"]):
        cycles[tuple(cycle["nodes"])] = cycle
    diagnostics = []
    seen = set()
    for diag in list(structural_walk["diagnostics"]) + list(impact_walk["diagnostics"]):
        code = diag.get("code")
        if code in seen and code != "traversal_bound_hit":
            continue
        seen.add(code)
        diagnostics.append(dict(diag))
    if bound_hit and "traversal_bound_hit" not in seen:
        diagnostics.append({
            "code": "traversal_bound_hit",
            "max_rows": sb["max_rows"],
            "max_depth": sb["max_depth"],
            "row_limit_hit": row_hit,
            "depth_truncated": depth_hit,
        })
    return sorted(cycles.values(), key=lambda c: c["nodes"]), diagnostics, bounds


def assemble_result(state, route_eval, walk_result, disruptions, order_id, register_info,
                    impact_walk=None, mapping_outputs=None, unmapped_items=None):
    structural = walk_result["structural_paths"]
    if impact_walk is not None:
        impact_source = impact_walk["structural_paths"]
    else:
        disrupted_sites = {d["site_id"] for d in disruptions}
        impact_source = [p for p in structural if p["origin"] in disrupted_sites]
    impact_by_nodes = {}
    for path in impact_source:
        impact_by_nodes[tuple(path["nodes"])] = path
    impact = sorted(impact_by_nodes.values(), key=lambda p: (p["alias"] or "", p["nodes"]))
    impact_aliases = sorted({p["alias"] for p in impact if p.get("alias")})
    exposed_orders = sorted({p["nodes"][-1] for p in impact})
    route_verdicts = route_eval["route_verdicts"]
    coverage_paths = [
        p for p in structural
        if p.get("route_id") is not None and route_verdicts.get(p["route_id"]) == "pass"
    ]
    covering = list(route_eval["covering_site_ids"])
    cycles, diagnostics, bounds = _combine_walks(walk_result, impact_walk)
    complete = bounds["complete"]
    coverage = route_eval["coverage"]
    if not complete and coverage == "at_risk":
        coverage = "unknown"
    if not complete and not impact:
        exposed = None
        distinct_exposed = None
    else:
        exposed = 1 if impact else 0
        distinct_exposed = len(exposed_orders)
    result = {
        "access": "allow",
        "state_id": state.get("scenario_id"),
        "exposed": exposed,
        "impact_paths": "+".join(impact_aliases) if impact_aliases else "-",
        "distinct_exposed_orders": distinct_exposed,
        "coverage": coverage,
        "covering_sites": "+".join(covering) if covering else "-",
        "covering_site_ids": covering,
        "route_verdicts": route_eval["route_verdicts"],
        "route_evaluations": route_eval["route_evaluations"],
        "structural_paths": structural,
        "impact_paths_detail": impact,
        "coverage_paths": coverage_paths,
        "cycle_witness": cycles,
        "diagnostics": diagnostics,
        "disruptions": disruptions,
        "register": register_info,
        "coverage_inputs": route_eval["coverage_inputs"],
        "paths_bounds": bounds,
        "traversal_complete": complete,
        "mapping_outputs": list(mapping_outputs or []),
        "unmapped_items": list(unmapped_items or []),
    }
    return result
