"""A2 explicit-meaning model executed with an in-memory Python adjacency index."""
import copy
import json

from . import access, policy, semantics
from .a2_model import build_semantic_dataset
from .paths import MAX_DEPTH, MAX_ROWS, assemble_result, normalize_walks
from .querylog import QueryLogger


class A2PythonEngine:
    method = "a2_python"

    def __init__(self, state, logger=None):
        self.state = copy.deepcopy(state)
        self.logger = logger if logger is not None else QueryLogger()
        self.context = copy.deepcopy(self.state["context"])
        self.dataset = build_semantic_dataset(self.state)

        self.relation_types = {r["predicate"]: r for r in self.dataset["relation_type"]}
        self.material_predicates = {
            p for p, r in self.relation_types.items() if int(r["material"]) == 1
        }
        self.relation_facts = [dict(r) for r in self.dataset["relation_fact"]]
        self.routes = {r["route_id"]: dict(r) for r in self.dataset["route"]}
        self.route_aliases = {rid: r["alias"] for rid, r in self.routes.items()}
        self.order_facts = {r["order_id"]: dict(r) for r in self.dataset["order_fact"]}
        self.requirements_by_order = {}
        for r in self.dataset["order_requirement"]:
            self.requirements_by_order.setdefault(r["order_id"], {})[r["component_part_id"]] = dict(r)
        self.register_statements = [dict(r) for r in self.dataset["register_statement"]]
        self.register_candidates = [dict(r) for r in self.dataset["register_candidate"]]
        self.availability = {r["site_id"]: dict(r) for r in self.dataset["site_availability"]}
        self.approvals_by_route = {}
        for r in self.dataset["approval_assertion"]:
            self.approvals_by_route.setdefault(r["route_id"], []).append(dict(r))
        self.documents_by_approval = {}
        for r in self.dataset["document"]:
            self.documents_by_approval.setdefault(r["approval_id"], []).append(dict(r))
        self.capacity_by_route = {r["route_id"]: dict(r) for r in self.dataset["capacity_commitment"]}
        self.delivery_by_route = {r["route_id"]: dict(r) for r in self.dataset["delivery_promise"]}
        self.disruptions = [dict(r) for r in self.dataset["disruption"]]
        self.viewer_access = {
            (r["viewer_id"], r["order_id"]): r["access"] for r in self.dataset["viewer_access"]
        }
        self.policy_versions = {r["policy_id"]: dict(r) for r in self.dataset["policy_version"]}
        self.policy_rules = {}
        for r in self.dataset["policy_rule"]:
            self.policy_rules.setdefault(r["policy_id"], {})[r["rule_key"]] = int(r["value"])

    def set_context(self, **kwargs):
        allowed = {"as_of", "policy_id", "viewer_id", "order_id", "focus_record"}
        for key, value in kwargs.items():
            if key not in allowed:
                raise ValueError(f"unknown context field {key}")
            self.context[key] = value
            self.state["context"][key] = value

    def set_capacity(self, commitment_id, units):
        if isinstance(units, bool) or not isinstance(units, int) or units < 0:
            raise ValueError("capacity must be a non-negative integer")
        found = False
        for row in self.capacity_by_route.values():
            if row["commitment_id"] == commitment_id:
                row["confirmed_units"] = units
                found = True
        if not found:
            raise KeyError(f"unknown capacity commitment {commitment_id}")
        for row in self.dataset["capacity_commitment"]:
            if row["commitment_id"] == commitment_id:
                row["confirmed_units"] = units
        for row in self.state["capacity_commitments"]:
            if row["commitment_id"] == commitment_id:
                row["confirmed_units"] = units

    def lookup_capacity(self, route_id):
        row = self.capacity_by_route.get(route_id)
        if row is None:
            return None
        return {
            "commitment_id": row["commitment_id"],
            "route_id": row["route_id"],
            "site_id": row["site_id"],
            "confirmed_units": row["confirmed_units"],
            "unit": row["unit"],
        }

    def _active_edges(self, as_of):
        edges = []
        for fact in self.relation_facts:
            if fact["predicate"] not in self.material_predicates:
                continue
            if as_of >= fact["valid_from"] and as_of < fact["valid_to"]:
                edges.append(fact)
        return edges

    @staticmethod
    def _json_list(values):
        return json.dumps(values, separators=(",", ":"), ensure_ascii=False)

    def _walk(self, order_id, as_of, roots, max_depth, max_rows):
        active = self._active_edges(as_of)
        adjacency = {}
        for fact in active:
            adjacency.setdefault(fact["subject_id"], []).append(fact)
        for subject_id in adjacency:
            adjacency[subject_id].sort(key=lambda f: (f["object_id"], f["fact_id"]))
        collected = []

        def walk(origin, node, depth, nodes, edges):
            if depth >= max_depth:
                return
            for fact in adjacency.get(node, []):
                nxt = fact["object_id"]
                is_cycle = nxt in nodes
                new_nodes = nodes + [nxt]
                new_edges = edges + [fact["fact_id"]]
                new_depth = depth + 1
                boundary = (not is_cycle) and new_depth == max_depth and bool(adjacency.get(nxt))
                if is_cycle or nxt == order_id or boundary:
                    collected.append({
                        "origin": origin,
                        "node": nxt,
                        "depth": new_depth,
                        "nodes": new_nodes,
                        "edges": new_edges,
                        "is_cycle": is_cycle,
                        "boundary_truncated": boundary,
                    })
                if not is_cycle and new_depth < max_depth:
                    walk(origin, nxt, new_depth, new_nodes, new_edges)

        for root in sorted(set(roots)):
            walk(root, root, 0, [root], [])

        collected.sort(key=lambda r: (
            r["origin"], r["depth"],
            self._json_list(r["nodes"]), self._json_list(r["edges"]),
        ))
        limited = collected[: max_rows + 1]
        rows_returned = len(limited)
        row_limit_hit = rows_returned > max_rows
        depth_truncated = any(r.get("boundary_truncated") for r in limited)
        raw_rows = limited[:max_rows]

        edge_route_map = {f["fact_id"]: f["route_id"] for f in self.relation_facts}
        walk_result = normalize_walks(
            raw_rows, edge_route_map, self.route_aliases, order_id,
            max_depth, max_rows, rows_returned, row_limit_hit, depth_truncated,
        )
        return {
            "simple_paths": walk_result["structural_paths"],
            "cycle_witness": walk_result["cycle_witness"],
            "diagnostics": walk_result["diagnostics"],
            "bounds": walk_result["paths_bounds"],
            "raw_rows_returned": rows_returned,
        }

    def discover_paths(self, order_id, as_of, max_depth=MAX_DEPTH, max_rows=MAX_ROWS, query_tag=None):
        all_material = [f for f in self.relation_facts if f["predicate"] in self.material_predicates]
        all_subjects = {f["subject_id"] for f in all_material}
        all_objects = {f["object_id"] for f in all_material}
        roots = sorted(all_subjects - all_objects)
        return self._walk(order_id, as_of, roots, max_depth, max_rows)

    def discover_impact_paths(self, order_id, as_of, max_depth=MAX_DEPTH, max_rows=MAX_ROWS, query_tag=None):
        roots = sorted({d["site_id"] for d in self.disruptions
                        if as_of >= d["valid_from"] and as_of < d["valid_to"]})
        return self._walk(order_id, as_of, roots, max_depth, max_rows)

    def _active_disruptions(self, as_of):
        rows = [
            dict(d) for d in self.disruptions
            if as_of >= d["valid_from"] and as_of < d["valid_to"]
        ]
        rows.sort(key=lambda d: d["disruption_id"])
        return rows

    def group_exposed_orders(self, order_id=None, as_of=None, max_depth=MAX_DEPTH, max_rows=MAX_ROWS):
        order_id = order_id if order_id is not None else self.context["order_id"]
        as_of = as_of if as_of is not None else self.context["as_of"]
        out = self.discover_impact_paths(order_id, as_of, max_depth=max_depth, max_rows=max_rows)
        groups = {}
        for path in out["simple_paths"]:
            terminal = path["nodes"][-1]
            groups[terminal] = groups.get(terminal, 0) + 1
        rows = [
            {"order_id": oid, "path_count": count, "distinct_orders": 1}
            for oid, count in sorted(groups.items())
        ]
        return {
            "grain": "order_id",
            "rows": rows,
            "total_distinct_orders": len({r["order_id"] for r in rows}),
            "bounds": out["bounds"],
            "diagnostics": out["diagnostics"],
        }

    def _bundle(self, order_id, as_of):
        ctx = self.context
        order = self.order_facts.get(order_id)
        requirements = self.requirements_by_order.get(order_id, {})
        req_parts = set(requirements)
        plant = order["plant_id"] if order else None
        scoped_reg = sorted(
            (
                r for r in self.register_statements
                if r["viewer_id"] == ctx["viewer_id"]
                and as_of >= r["valid_from"] and as_of < r["valid_to"]
                and r["part_id"] in req_parts
                and r["plant_id"] == plant
            ),
            key=lambda r: r["register_id"],
        )
        present = bool(scoped_reg)
        complete = present and all(int(r["complete"]) == 1 for r in scoped_reg)
        register_id = scoped_reg[0]["register_id"] if scoped_reg else None
        scoped_ids = {r["register_id"] for r in scoped_reg}
        candidate_route_ids = sorted({
            rc["route_id"] for rc in self.register_candidates
            if rc["register_id"] in scoped_ids
            and rc["site_id"] == self.routes.get(rc["route_id"], {}).get("candidate_site_id")
        })
        register = {
            "present": present,
            "complete": complete,
            "register_id": register_id,
            "candidate_route_ids": candidate_route_ids,
        }
        policy_id = ctx["policy_id"]
        pv = self.policy_versions.get(policy_id, {})
        rules = dict(self.policy_rules.get(policy_id, {}))
        policy_obj = {
            "policy_id": policy_id,
            "label": pv.get("label"),
            "description": pv.get("description"),
            "window_start_inclusive": int(rules.get("window_start_inclusive", 0)),
            "window_end_exclusive": int(rules.get("window_end_exclusive", 0)),
            "require_through_delivery": int(rules.get("require_through_delivery", 0)),
            "rules": rules,
        }
        routes = [dict(self.routes[rid]) for rid in sorted(self.routes)]
        return {
            "policy": policy_obj,
            "order": order,
            "requirements_by_part": requirements,
            "routes": routes,
            "register": register,
            "availability": self.availability,
            "approvals_by_route": self.approvals_by_route,
            "documents_by_approval": self.documents_by_approval,
            "capacity_by_route": self.capacity_by_route,
            "delivery_by_route": self.delivery_by_route,
        }, register

    def evaluate(self, order_id=None, as_of=None, policy_id=None, viewer_id=None):
        overrides = {}
        for key, val in (("order_id", order_id), ("as_of", as_of), ("policy_id", policy_id), ("viewer_id", viewer_id)):
            if val is not None:
                overrides[key] = val
        if overrides:
            self.set_context(**overrides)
        ctx = self.context
        if self.viewer_access.get((ctx["viewer_id"], ctx["order_id"])) != "allow":
            return access.denied_projection()
        out = self.discover_paths(ctx["order_id"], ctx["as_of"])
        walk_result = {
            "structural_paths": out["simple_paths"],
            "cycle_witness": out["cycle_witness"],
            "diagnostics": out["diagnostics"],
            "paths_bounds": out["bounds"],
        }
        impact = self.discover_impact_paths(ctx["order_id"], ctx["as_of"])
        impact_walk = {
            "structural_paths": impact["simple_paths"],
            "cycle_witness": impact["cycle_witness"],
            "diagnostics": impact["diagnostics"],
            "paths_bounds": impact["bounds"],
        }
        bundle, register = self._bundle(ctx["order_id"], ctx["as_of"])
        route_eval = policy.evaluate_bundle(bundle, ctx["as_of"])
        disruptions = self._active_disruptions(ctx["as_of"])
        mapping_outputs = []
        unmapped_items = []
        mappings = semantics.term_mappings_for_state(self.state)
        for feed in sorted(self.dataset["site_feed"], key=lambda f: f["feed_id"]):
            mapping = next((m for m in mappings if m["stated_value"] == feed["supplier_stated"]
                            and m["target_kind"] == "site"), None)
            resolved = mapping["target_id"] if mapping else None
            mapping_outputs.append({
                "feed_id": feed["feed_id"],
                "stated_value": feed["supplier_stated"],
                "resolved_site_id": resolved,
                "mapping_id": mapping["mapping_id"] if mapping else None,
            })
            if resolved is None:
                unmapped_items.append({"kind": "site_feed", "id": feed["feed_id"], "stated_value": feed["supplier_stated"]})
        unmapped_items.sort(key=lambda x: (x["kind"], x["id"]))
        return assemble_result(
            self.state, route_eval, walk_result, disruptions, ctx["order_id"], register,
            impact_walk=impact_walk, mapping_outputs=mapping_outputs, unmapped_items=unmapped_items,
        )

    def close(self):
        return None


def evaluate_case(state, logger=None):
    return A2PythonEngine(state, logger=logger).evaluate()
