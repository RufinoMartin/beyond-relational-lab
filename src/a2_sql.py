"""A2 explicit-meaning model executed with SQLite recursive traversal."""
import copy
import json
import sqlite3
from pathlib import Path

from . import access, policy
from .a2_model import build_semantic_dataset
from .paths import MAX_DEPTH, MAX_ROWS, assemble_result, normalize_walks
from .querylog import QueryLogger

SQL_DIR = Path(__file__).resolve().parent / "sql"
A2_SCHEMA_SQL = (SQL_DIR / "a2_schema.sql").read_text(encoding="utf-8")

TABLE_COLUMNS = {
    "identity_kind": ["kind_id", "description"],
    "relation_type": ["predicate", "label", "domain_kind", "range_kind", "material", "direction_text"],
    "role_type": ["role_id", "label", "identity_kind"],
    "term_mapping": ["mapping_id", "stated_value", "target_kind", "target_id", "origin_source", "note"],
    "identity": ["identity_id", "kind_id", "label", "country"],
    "source_record": ["record_id", "source_system", "record_type", "asserted_value", "observed_date", "locator", "note"],
    "role_binding": ["binding_id", "source_record_id", "role_id", "stated_value", "identity_id", "mapping_id"],
    "route": ["route_id", "alias", "component_part_id", "candidate_site_id", "destination_plant_id", "order_id", "source_record_id"],
    "order_fact": ["order_id", "customer_entity_id", "plant_id", "product_part_id", "quantity", "unit", "due_date"],
    "order_requirement": ["order_id", "component_part_id", "quantity", "unit"],
    "relation_fact": ["fact_id", "subject_id", "predicate", "object_id", "route_id", "valid_from", "valid_to", "source_record_id"],
    "approval_assertion": ["approval_id", "route_id", "site_id", "part_id", "plant_id", "authority", "kind", "valid_from", "valid_to", "source_record_id"],
    "document": ["document_id", "approval_id", "document_type", "issued_date", "locator", "source_record_id"],
    "capacity_commitment": ["commitment_id", "route_id", "site_id", "confirmed_units", "unit", "source_record_id"],
    "delivery_promise": ["promise_id", "route_id", "site_id", "promised_date", "source_record_id"],
    "site_availability": ["site_id", "available", "observed_date", "source_record_id"],
    "disruption": ["disruption_id", "site_id", "kind", "valid_from", "valid_to", "description", "source_record_id"],
    "policy_version": ["policy_id", "label", "description"],
    "policy_rule": ["policy_id", "rule_key", "value", "description"],
    "rule_definition": ["rule_id", "condition_key", "description", "operator_text"],
    "register_statement": ["register_id", "part_id", "plant_id", "viewer_id", "complete", "valid_from", "valid_to", "source_record_id"],
    "register_candidate": ["register_id", "route_id", "site_id"],
    "viewer": ["viewer_id", "label"],
    "viewer_access": ["viewer_id", "order_id", "access"],
    "site_feed": ["feed_id", "supplier_stated", "observed_date", "source_record_id"],
}

A2_WALK_TEMPLATE = """
WITH RECURSIVE
{seed_cte}
material_edge AS (
  SELECT rf.fact_id AS edge_id, rf.subject_id, rf.object_id, rf.route_id
  FROM relation_fact rf
  JOIN relation_type rt ON rt.predicate = rf.predicate
  WHERE rt.material = 1
    AND :as_of >= rf.valid_from AND :as_of < rf.valid_to
),
walk(origin, node, depth, nodes_json, edges_json, is_cycle) AS (
  {seed_select}
  UNION ALL
  SELECT w.origin, e.object_id, w.depth + 1,
         json_insert(w.nodes_json, '$[#]', e.object_id),
         json_insert(w.edges_json, '$[#]', e.edge_id),
         CASE WHEN EXISTS (SELECT 1 FROM json_each(w.nodes_json) WHERE value = e.object_id) THEN 1 ELSE 0 END
  FROM walk w
  JOIN material_edge e ON e.subject_id = w.node
  WHERE w.is_cycle = 0 AND w.depth < :max_depth
),
classified AS (
  SELECT origin, node, depth, nodes_json, edges_json, is_cycle,
         CASE WHEN is_cycle = 0 AND depth = :max_depth
                   AND EXISTS (SELECT 1 FROM material_edge e2 WHERE e2.subject_id = walk.node)
              THEN 1 ELSE 0 END AS boundary_truncated
  FROM walk
)
SELECT origin, node, depth, nodes_json, edges_json, is_cycle, boundary_truncated
FROM classified
WHERE is_cycle = 1 OR node = :order_id OR boundary_truncated = 1
ORDER BY origin, depth, nodes_json, edges_json
LIMIT :limit_rows
"""

A2_PATH_SQL = A2_WALK_TEMPLATE.format(
    seed_cte="""
all_material_edge AS (
  SELECT rf.fact_id AS edge_id, rf.subject_id, rf.object_id
  FROM relation_fact rf
  JOIN relation_type rt ON rt.predicate = rf.predicate
  WHERE rt.material = 1
),
structural_incoming AS (SELECT DISTINCT object_id FROM all_material_edge),
roots AS (
  SELECT DISTINCT subject_id FROM all_material_edge
  WHERE subject_id NOT IN (SELECT object_id FROM structural_incoming)
),""",
    seed_select="SELECT subject_id, subject_id, 0, json_array(subject_id), json_array(), 0 FROM roots",
)

A2_IMPACT_PATH_SQL = A2_WALK_TEMPLATE.format(
    seed_cte="""
start_nodes AS (
  SELECT DISTINCT site_id FROM disruption
  WHERE :as_of >= valid_from AND :as_of < valid_to
),""",
    seed_select="SELECT site_id, site_id, 0, json_array(site_id), json_array(), 0 FROM start_nodes",
)

A2_GROUP_SQL = """
WITH RECURSIVE
material_edge AS (
  SELECT rf.fact_id AS edge_id, rf.subject_id, rf.object_id, rf.route_id
  FROM relation_fact rf
  JOIN relation_type rt ON rt.predicate = rf.predicate
  WHERE rt.material = 1
    AND :as_of >= rf.valid_from AND :as_of < rf.valid_to
),
start_nodes AS (
  SELECT DISTINCT site_id FROM disruption
  WHERE :as_of >= valid_from AND :as_of < valid_to
),
walk(origin, node, depth, nodes_json, edges_json, is_cycle) AS (
  SELECT site_id, site_id, 0, json_array(site_id), json_array(), 0 FROM start_nodes
  UNION ALL
  SELECT w.origin, e.object_id, w.depth + 1,
         json_insert(w.nodes_json, '$[#]', e.object_id),
         json_insert(w.edges_json, '$[#]', e.edge_id),
         CASE WHEN EXISTS (SELECT 1 FROM json_each(w.nodes_json) WHERE value = e.object_id) THEN 1 ELSE 0 END
  FROM walk w
  JOIN material_edge e ON e.subject_id = w.node
  WHERE w.is_cycle = 0 AND w.depth < :max_depth
),
classified AS (
  SELECT origin, node, depth, nodes_json, edges_json, is_cycle,
         CASE WHEN is_cycle = 0 AND depth = :max_depth
                   AND EXISTS (SELECT 1 FROM material_edge e2 WHERE e2.subject_id = walk.node)
              THEN 1 ELSE 0 END AS boundary_truncated
  FROM walk
),
retained AS (
  SELECT origin, node, depth, nodes_json, edges_json, is_cycle, boundary_truncated
  FROM classified
  WHERE is_cycle = 1 OR node = :order_id OR boundary_truncated = 1
  ORDER BY origin, depth, nodes_json, edges_json
  LIMIT :retain_rows
),
proof_paths AS (
  SELECT DISTINCT node AS order_id, nodes_json AS nodes_json
  FROM retained
  WHERE is_cycle = 0 AND node = :order_id
)
SELECT order_id, COUNT(*) AS path_count, COUNT(DISTINCT order_id) AS distinct_orders
FROM proof_paths
GROUP BY order_id
ORDER BY order_id
LIMIT :limit_rows
"""


class A2SqlEngine:
    method = "a2_sql"

    def __init__(self, state, logger=None):
        self.state = copy.deepcopy(state)
        self.logger = logger if logger is not None else QueryLogger()
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(A2_SCHEMA_SQL)
        self.dataset = build_semantic_dataset(self.state)
        self._insert_dataset()
        self._write_run_context()

    def _insert_dataset(self):
        insert_order = [
            "identity_kind", "relation_type", "role_type", "source_record", "identity",
            "term_mapping", "role_binding", "route", "order_fact", "order_requirement",
            "relation_fact", "approval_assertion", "document", "capacity_commitment",
            "delivery_promise", "site_availability", "disruption", "policy_version",
            "policy_rule", "rule_definition", "register_statement", "register_candidate",
            "viewer", "viewer_access", "site_feed",
        ]
        for table in insert_order:
            columns = TABLE_COLUMNS[table]
            rows = self.dataset.get(table, [])
            if not rows:
                continue
            sql = f"INSERT INTO {table} ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})"
            self.conn.executemany(sql, [tuple(row.get(c) for c in columns) for row in rows])
        self.conn.commit()

    def _write_run_context(self):
        ctx = self.state["context"]
        self.conn.execute("DELETE FROM run_context")
        self.conn.execute(
            "INSERT INTO run_context (as_of, policy_id, viewer_id, order_id) VALUES (?,?,?,?)",
            (ctx["as_of"], ctx["policy_id"], ctx["viewer_id"], ctx["order_id"]),
        )
        self.conn.commit()

    def set_context(self, **kwargs):
        allowed = {"as_of", "policy_id", "viewer_id", "order_id", "focus_record"}
        for key, value in kwargs.items():
            if key not in allowed:
                raise ValueError(f"unknown context field {key}")
            self.state["context"][key] = value
        ctx = self.state["context"]
        self.conn.execute(
            "UPDATE run_context SET as_of=?, policy_id=?, viewer_id=?, order_id=?",
            (ctx["as_of"], ctx["policy_id"], ctx["viewer_id"], ctx["order_id"]),
        )
        self.conn.commit()

    def set_capacity(self, commitment_id, units):
        if isinstance(units, bool) or not isinstance(units, int) or units < 0:
            raise ValueError("capacity must be a non-negative integer")
        cur = self.conn.execute(
            "UPDATE capacity_commitment SET confirmed_units = ? WHERE commitment_id = ?",
            (units, commitment_id),
        )
        if cur.rowcount != 1:
            raise KeyError(f"unknown capacity commitment {commitment_id}")
        self.conn.commit()
        for row in self.state["capacity_commitments"]:
            if row["commitment_id"] == commitment_id:
                row["confirmed_units"] = units
        for row in self.dataset["capacity_commitment"]:
            if row["commitment_id"] == commitment_id:
                row["confirmed_units"] = units

    def lookup_capacity(self, route_id):
        rows, cols = self.logger.run(
            self.conn,
            f"workload:lookup_capacity:{route_id}",
            "direct capacity lookup by route",
            "SELECT commitment_id, route_id, site_id, confirmed_units, unit "
            "FROM capacity_commitment WHERE route_id = ?",
            (route_id,),
        )
        if not rows:
            return None
        return dict(zip(cols, rows[0]))

    def _run_walk_sql(self, sql, prefix, query_name, purpose, order_id, as_of, max_depth, max_rows):
        params = {
            "as_of": as_of,
            "order_id": order_id,
            "max_depth": max_depth,
            "limit_rows": max_rows + 1,
        }
        rows, _ = self.logger.run(self.conn, f"{prefix}:{query_name}", purpose, sql, params)
        raw_rows = []
        for origin, node, depth, nodes_json, edges_json, is_cycle, boundary_truncated in rows:
            raw_rows.append({
                "origin": origin,
                "node": node,
                "depth": depth,
                "nodes": json.loads(nodes_json),
                "edges": json.loads(edges_json),
                "is_cycle": bool(is_cycle),
                "boundary_truncated": bool(boundary_truncated),
            })
        rows_returned = len(raw_rows)
        row_limit_hit = rows_returned > max_rows
        depth_truncated = any(r.get("boundary_truncated") for r in raw_rows)
        if row_limit_hit:
            raw_rows = raw_rows[:max_rows]
        edge_rows, _ = self.logger.run(
            self.conn,
            f"{prefix}:{query_name}:edge_routes",
            "route membership map for discovered edges",
            "SELECT fact_id, route_id FROM relation_fact ORDER BY fact_id",
        )
        edge_route_map = {r[0]: r[1] for r in edge_rows}
        alias_rows, _ = self.logger.run(
            self.conn,
            f"{prefix}:{query_name}:route_aliases",
            "route alias map",
            "SELECT route_id, alias FROM route ORDER BY route_id",
        )
        route_aliases = {r[0]: r[1] for r in alias_rows}
        walk = normalize_walks(
            raw_rows, edge_route_map, route_aliases, order_id,
            max_depth, max_rows, rows_returned, row_limit_hit, depth_truncated,
        )
        out = {
            "simple_paths": walk["structural_paths"],
            "cycle_witness": walk["cycle_witness"],
            "diagnostics": walk["diagnostics"],
            "bounds": walk["paths_bounds"],
            "raw_rows_returned": rows_returned,
        }
        return out

    def discover_paths(self, order_id, as_of, max_depth=MAX_DEPTH, max_rows=MAX_ROWS, query_tag=None):
        prefix = query_tag or self.state.get("scenario_id") or "workload"
        return self._run_walk_sql(
            A2_PATH_SQL, prefix, "paths",
            "recursive structural simple-path and bounded cycle discovery over material relations",
            order_id, as_of, max_depth, max_rows,
        )

    def discover_impact_paths(self, order_id, as_of, max_depth=MAX_DEPTH, max_rows=MAX_ROWS, query_tag=None):
        prefix = query_tag or self.state.get("scenario_id") or "workload"
        return self._run_walk_sql(
            A2_IMPACT_PATH_SQL, prefix, "impact_paths",
            "recursive reachability from active disrupted sites to the order",
            order_id, as_of, max_depth, max_rows,
        )

    def group_exposed_orders(self, order_id=None, as_of=None, max_depth=MAX_DEPTH, max_rows=MAX_ROWS):
        ctx = self.state["context"]
        order_id = order_id if order_id is not None else ctx["order_id"]
        as_of = as_of if as_of is not None else ctx["as_of"]
        impact = self.discover_impact_paths(
            order_id, as_of, max_depth=max_depth, max_rows=max_rows,
            query_tag=f"workload:group_source:{order_id}:{as_of}",
        )
        rows, _ = self.logger.run(
            self.conn,
            f"workload:group_exposed:{order_id}:{as_of}",
            "group impact paths by order id (group key order_id, distinct order grain)",
            A2_GROUP_SQL,
            {"as_of": as_of, "order_id": order_id, "max_depth": max_depth,
             "limit_rows": max_rows, "retain_rows": max_rows},
        )
        out_rows = [
            {"order_id": r[0], "path_count": r[1], "distinct_orders": r[2]}
            for r in rows
        ]
        return {
            "grain": "order_id",
            "rows": out_rows,
            "total_distinct_orders": len({r["order_id"] for r in out_rows}),
            "bounds": impact["bounds"],
            "diagnostics": impact["diagnostics"],
        }

    def _fetch_bundle(self, order_id, as_of, sid):
        def q(name, purpose, sql, params=()):
            rows, cols = self.logger.run(self.conn, f"{sid}:{name}", purpose, sql, params)
            return [dict(zip(cols, r)) for r in rows]

        order_rows = q(
            "order", "order facts",
            "SELECT order_id, customer_entity_id, plant_id, product_part_id, quantity, unit, due_date "
            "FROM order_fact WHERE order_id = ?", (order_id,),
        )
        order = order_rows[0] if order_rows else None
        req_rows = q(
            "requirements", "order component requirements",
            "SELECT order_id, component_part_id, quantity, unit FROM order_requirement "
            "WHERE order_id = ? ORDER BY component_part_id", (order_id,),
        )
        requirements_by_part = {r["component_part_id"]: r for r in req_rows}
        routes = q(
            "routes", "route definitions",
            "SELECT route_id, alias, component_part_id, candidate_site_id, destination_plant_id, order_id "
            "FROM route ORDER BY route_id",
        )
        ctx = self.state["context"]
        reg_all = q(
            "register_statements", "register statements active for viewer and assessment date",
            "SELECT register_id, part_id, plant_id, viewer_id, complete, valid_from, valid_to "
            "FROM register_statement WHERE viewer_id = ? AND ? >= valid_from AND ? < valid_to "
            "ORDER BY register_id",
            (ctx["viewer_id"], as_of, as_of),
        )
        req_parts = set(requirements_by_part)
        plant = order["plant_id"] if order else None
        scoped_reg = [r for r in reg_all if r["part_id"] in req_parts and r["plant_id"] == plant]
        present = bool(scoped_reg)
        complete = present and all(int(r["complete"]) == 1 for r in scoped_reg)
        register_id = scoped_reg[0]["register_id"] if scoped_reg else None
        candidate_route_ids = []
        if present:
            scoped_ids = [r["register_id"] for r in scoped_reg]
            placeholders = ",".join("?" for _ in scoped_ids)
            cand_rows = q(
                "register_candidates", "candidate routes in the active register scope with consistent site key",
                f"SELECT DISTINCT rc.route_id FROM register_candidate rc "
                f"JOIN route rt ON rt.route_id = rc.route_id "
                f"WHERE rc.register_id IN ({placeholders}) AND rc.site_id = rt.candidate_site_id "
                "ORDER BY rc.route_id",
                tuple(scoped_ids),
            )
            candidate_route_ids = [r["route_id"] for r in cand_rows]
        register = {
            "present": present,
            "complete": complete,
            "register_id": register_id,
            "candidate_route_ids": candidate_route_ids,
        }

        availability = {
            r["site_id"]: r for r in q(
                "availability", "site availability facts",
                "SELECT site_id, available, observed_date, source_record_id FROM site_availability ORDER BY site_id",
            )
        }
        approvals_by_route = {}
        for r in q(
            "approvals", "approval and denial assertions",
            "SELECT approval_id, route_id, site_id, part_id, plant_id, authority, kind, valid_from, valid_to, "
            "source_record_id FROM approval_assertion ORDER BY approval_id",
        ):
            approvals_by_route.setdefault(r["route_id"], []).append(r)
        documents_by_approval = {}
        for r in q(
            "documents", "approval supporting documents",
            "SELECT document_id, approval_id, document_type, issued_date, locator, source_record_id "
            "FROM document ORDER BY document_id",
        ):
            documents_by_approval.setdefault(r["approval_id"], []).append(r)
        capacity_by_route = {
            r["route_id"]: r for r in q(
                "capacity", "capacity commitments",
                "SELECT commitment_id, route_id, site_id, confirmed_units, unit, source_record_id "
                "FROM capacity_commitment ORDER BY route_id",
            )
        }
        delivery_by_route = {
            r["route_id"]: r for r in q(
                "delivery", "delivery promises",
                "SELECT promise_id, route_id, site_id, promised_date, source_record_id "
                "FROM delivery_promise ORDER BY route_id",
            )
        }
        policy_id = ctx["policy_id"]
        pv_rows = q(
            "policy_version", "policy version",
            "SELECT policy_id, label, description FROM policy_version WHERE policy_id = ?", (policy_id,),
        )
        rule_rows = q(
            "policy_rules", "policy rule parameters",
            "SELECT rule_key, value, description FROM policy_rule WHERE policy_id = ? ORDER BY rule_key",
            (policy_id,),
        )
        policy_obj = {
            "policy_id": policy_id,
            "label": pv_rows[0]["label"] if pv_rows else None,
            "description": pv_rows[0]["description"] if pv_rows else None,
            "window_start_inclusive": 0,
            "window_end_exclusive": 0,
            "require_through_delivery": 0,
            "rules": {},
        }
        for r in rule_rows:
            policy_obj["rules"][r["rule_key"]] = r["value"]
            if r["rule_key"] in policy_obj:
                policy_obj[r["rule_key"]] = r["value"]
        disruptions = q(
            "disruptions", "disruptions active at the assessment date",
            "SELECT disruption_id, site_id, kind, valid_from, valid_to, description, source_record_id "
            "FROM disruption WHERE ? >= valid_from AND ? < valid_to ORDER BY disruption_id",
            (as_of, as_of),
        )
        bundle = {
            "policy": policy_obj,
            "order": order,
            "requirements_by_part": requirements_by_part,
            "routes": routes,
            "register": register,
            "availability": availability,
            "approvals_by_route": approvals_by_route,
            "documents_by_approval": documents_by_approval,
            "capacity_by_route": capacity_by_route,
            "delivery_by_route": delivery_by_route,
        }
        return bundle, disruptions, register

    def evaluate(self, order_id=None, as_of=None, policy_id=None, viewer_id=None):
        overrides = {}
        for key, val in (("order_id", order_id), ("as_of", as_of), ("policy_id", policy_id), ("viewer_id", viewer_id)):
            if val is not None:
                overrides[key] = val
        if overrides:
            self.set_context(**overrides)
        ctx = self.state["context"]
        sid = self.state.get("scenario_id") or "case"
        access_rows, _ = self.logger.run(
            self.conn,
            f"{sid}:access",
            "access boundary check before any business query",
            "SELECT access FROM viewer_access WHERE viewer_id = ? AND order_id = ?",
            (ctx["viewer_id"], order_id if order_id is not None else ctx["order_id"]),
        )
        if not access_rows or access_rows[0][0] != "allow":
            return access.denied_projection()

        out = self.discover_paths(ctx["order_id"], ctx["as_of"], query_tag=sid)
        walk_result = {
            "structural_paths": out["simple_paths"],
            "cycle_witness": out["cycle_witness"],
            "diagnostics": out["diagnostics"],
            "paths_bounds": out["bounds"],
        }
        impact = self.discover_impact_paths(ctx["order_id"], ctx["as_of"], query_tag=sid)
        impact_walk = {
            "structural_paths": impact["simple_paths"],
            "cycle_witness": impact["cycle_witness"],
            "diagnostics": impact["diagnostics"],
            "paths_bounds": impact["bounds"],
        }
        bundle, disruptions, register = self._fetch_bundle(ctx["order_id"], ctx["as_of"], sid)
        route_eval = policy.evaluate_bundle(bundle, ctx["as_of"])
        feed_rows, _ = self.logger.run(
            self.conn,
            f"{sid}:site_feed_resolution",
            "site feed supplier resolution through term_mapping",
            "SELECT f.feed_id, f.supplier_stated, tm.target_id, tm.mapping_id "
            "FROM site_feed f LEFT JOIN term_mapping tm "
            "  ON tm.stated_value = f.supplier_stated AND tm.target_kind = 'site' "
            "ORDER BY f.feed_id",
        )
        mapping_outputs = []
        unmapped_items = []
        for feed_id, stated, target_id, mapping_id in feed_rows:
            mapping_outputs.append({
                "feed_id": feed_id,
                "stated_value": stated,
                "resolved_site_id": target_id,
                "mapping_id": mapping_id,
            })
            if target_id is None:
                unmapped_items.append({"kind": "site_feed", "id": feed_id, "stated_value": stated})
        unmapped_items.sort(key=lambda x: (x["kind"], x["id"]))
        return assemble_result(
            self.state, route_eval, walk_result, disruptions, ctx["order_id"], register,
            impact_walk=impact_walk, mapping_outputs=mapping_outputs, unmapped_items=unmapped_items,
        )

    def close(self):
        try:
            self.conn.close()
        except Exception:
            pass

    def __del__(self):
        self.close()


def evaluate_case(state, logger=None):
    engine = A2SqlEngine(state, logger=logger)
    try:
        return engine.evaluate()
    finally:
        engine.close()
