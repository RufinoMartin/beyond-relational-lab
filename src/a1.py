"""A1 conventional relational implementation: schema, loading and SQL-only decisions."""
import json
import sqlite3
from pathlib import Path

from . import access
from .paths import MAX_DEPTH, MAX_ROWS, assemble_result, normalize_walks
from .querylog import QueryLogger
from .rules import RULE_DEFINITIONS, RULE_ORDER

SQL_DIR = Path(__file__).resolve().parent / "sql"
A1_SCHEMA_SQL = (SQL_DIR / "a1_schema.sql").read_text(encoding="utf-8")
A1_EVAL_SQL = (SQL_DIR / "a1_eval.sql").read_text(encoding="utf-8")

# Conventional label vocabulary used by A1's evidence projection.
A1_PREDICATE_LABELS = {
    "produces": "produces",
    "consumed_at": "consumed at",
    "manufactures": "manufactures",
    "required_at": "required at",
    "assembles": "assembles for",
    "owns": "owns",
    "operates": "operates",
}

WALK_SELECT = """
WITH RECURSIVE
{seed_cte}
material_edge AS (
  SELECT e.edge_id, e.subject_id, e.predicate, e.object_id, e.route_id
  FROM dependency_edge e
  WHERE e.predicate IN ('produces','consumed_at','manufactures','required_at','assembles')
    AND :as_of >= e.valid_from AND :as_of < e.valid_to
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

STRUCTURAL_PATH_SQL = WALK_SELECT.format(
    seed_cte="""
all_material_edge AS (
  SELECT e.edge_id, e.subject_id, e.object_id
  FROM dependency_edge e
  WHERE e.predicate IN ('produces','consumed_at','manufactures','required_at','assembles')
),
structural_incoming AS (SELECT DISTINCT object_id FROM all_material_edge),
roots AS (
  SELECT DISTINCT subject_id FROM all_material_edge
  WHERE subject_id NOT IN (SELECT object_id FROM structural_incoming)
),""",
    seed_select="SELECT subject_id, subject_id, 0, json_array(subject_id), json_array(), 0 FROM roots",
)

IMPACT_PATH_SQL = WALK_SELECT.format(
    seed_cte="""
start_nodes AS (
  SELECT DISTINCT site_id FROM disruption
  WHERE :as_of >= valid_from AND :as_of < valid_to
),""",
    seed_select="SELECT site_id, site_id, 0, json_array(site_id), json_array(), 0 FROM start_nodes",
)


def _insert(conn, table, columns, rows):
    if not rows:
        return
    sql_table = '"order"' if table == "order" else table
    placeholders = ",".join("?" for _ in columns)
    sql = f"INSERT INTO {sql_table} ({','.join(columns)}) VALUES ({placeholders})"
    payload = []
    for row in rows:
        payload.append(tuple(row.get(c) for c in columns))
    conn.executemany(sql, payload)


def build_db(state):
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(A1_SCHEMA_SQL)
    ctx = state["context"]
    conn.execute(
        "INSERT INTO run_context (as_of, policy_id, viewer_id, order_id) VALUES (?,?,?,?)",
        (ctx["as_of"], ctx["policy_id"], ctx["viewer_id"], ctx["order_id"]),
    )
    _insert(conn, "legal_entity", ["entity_id", "name", "country"], state["legal_entities"])
    _insert(conn, "site", ["site_id", "name", "country", "operator_entity_id", "source_record_id"], state["sites"])
    _insert(conn, "site_alias", ["alias_code", "site_id", "source_system", "note", "source_record_id"], state["site_aliases"])
    _insert(conn, "ownership", ["parent_entity_id", "child_entity_id", "relation", "valid_from", "valid_to", "source_record_id"], state["ownership"])
    _insert(conn, "part", ["part_id", "name", "unit", "source_record_id"], state["parts"])
    _insert(conn, "order", ["order_id", "customer_entity_id", "plant_id", "product_part_id", "quantity", "due_date", "source_record_id"], state["orders"])
    _insert(conn, "order_requirement", ["order_id", "component_part_id", "quantity", "unit", "source_record_id"], state["order_requirements"])
    _insert(conn, "route", ["route_id", "alias", "component_part_id", "candidate_site_id", "destination_plant_id", "order_id", "source_record_id"], state["routes"])
    _insert(conn, "dependency_edge", ["edge_id", "subject_id", "predicate", "object_id", "route_id", "valid_from", "valid_to", "source_record_id"], state["edges"])
    _insert(conn, "approval", ["approval_id", "route_id", "site_id", "part_id", "plant_id", "authority", "kind", "valid_from", "valid_to", "source_record_id"], state["approvals"])
    _insert(conn, "approval_document", ["document_id", "approval_id", "document_type", "issued_date", "locator", "source_record_id"], state["approval_documents"])
    _insert(conn, "capacity_commitment", ["commitment_id", "route_id", "site_id", "confirmed_units", "unit", "source_record_id"], state["capacity_commitments"])
    _insert(conn, "delivery_promise", ["promise_id", "route_id", "site_id", "promised_date", "source_record_id"], state["delivery_promises"])
    _insert(conn, "site_availability", ["site_id", "available", "observed_date", "source_record_id"], state["site_availability"])
    _insert(conn, "disruption", ["disruption_id", "site_id", "kind", "valid_from", "valid_to", "description", "source_record_id"], state["disruptions"])
    _insert(conn, "policy", ["policy_id", "label", "description", "window_start_inclusive", "window_end_exclusive", "require_through_delivery"], state["policies"])
    _insert(conn, "register_statement", ["register_id", "part_id", "plant_id", "viewer_id", "complete", "valid_from", "valid_to", "source_record_id"], state["register_statements"])
    _insert(conn, "register_candidate", ["register_id", "route_id", "site_id"], state["register_candidates"])
    _insert(conn, "viewer", ["viewer_id", "label"], state["viewers"])
    _insert(conn, "viewer_access", ["viewer_id", "order_id", "access"], state["viewer_access"])
    _insert(conn, "source_record", ["record_id", "source_system", "record_type", "asserted_value", "observed_date", "locator", "note"], state["source_records"])
    _insert(conn, "site_feed", ["feed_id", "supplier_stated", "observed_date", "source_record_id"], state["site_feeds"])
    conn.executescript(A1_EVAL_SQL)
    return conn


def coverage_rule_rows():
    conn = sqlite3.connect(":memory:")
    try:
        conn.executescript(A1_SCHEMA_SQL)
        conn.executescript(A1_EVAL_SQL)
        rows = conn.execute(
            "SELECT any_pass, any_unknown, complete, coverage FROM v_coverage_rule "
            "ORDER BY any_pass, any_unknown, complete"
        ).fetchall()
    finally:
        conn.close()
    return [{"any_pass": r[0], "any_unknown": r[1], "complete": r[2], "coverage": r[3]} for r in rows]


def _conditions_from_sql(conn, logger, sid):
    rows, _ = logger.run(
        conn,
        f"{sid}:route_conditions",
        "all per-route qualification predicates and reasons computed in SQL",
        "SELECT route_id, rule_id, condition, outcome, reason, operands_json, supporting_ids_json "
        "FROM v_route_condition ORDER BY route_id, rule_id",
    )
    grouped = {}
    for route_id, rule_id, condition, outcome, reason, operands_json, supporting_json in rows:
        operands = json.loads(operands_json)
        supporting = json.loads(supporting_json)
        if rule_id == "R-PROOF":
            selected = operands.get("selected_approval_id")
            if selected:
                if reason == "disputed_approval":
                    supporting = [selected] + operands.get("selected_document_ids", []) + operands.get("matching_denial_ids", [])
                elif reason == "documented_approval":
                    supporting = [selected] + operands.get("selected_document_ids", [])
                else:
                    supporting = [selected]
            elif reason == "denied":
                supporting = operands.get("denial_ids", [])
            else:
                supporting = []
            supporting = sorted(set(supporting))
        else:
            supporting = sorted(set(supporting))
        meta = RULE_DEFINITIONS[rule_id]
        grouped.setdefault(route_id, {})[rule_id] = {
            "rule_id": rule_id,
            "condition": condition,
            "operator": meta["operator"],
            "unit": meta["unit"],
            "outcome": outcome,
            "reason": reason,
            "operands": operands,
            "supporting_row_ids": supporting,
        }
    return grouped


def _approval_candidates_from_sql(conn, logger, sid):
    rows, _ = logger.run(
        conn,
        f"{sid}:approval_candidates",
        "coherent per-approval candidate qualification with disqualifiers and winning flag",
        "SELECT route_id, approval_id, authority, document_ids_json, status, disputed, winning, "
        "part_outcome, part_reason, plant_outcome, plant_reason, proof_outcome, proof_reason, "
        "dates_outcome, dates_reason FROM v_approval_candidate_public ORDER BY route_id, approval_id",
    )
    by_route = {}
    for row in rows:
        (route_id, approval_id, authority, doc_json, status, disputed, winning,
         part_o, part_r, plant_o, plant_r, proof_o, proof_r, dates_o, dates_r) = row
        disqualifiers = []
        for rid, outcome, reason in (
            ("R-PART", part_o, part_r), ("R-PLANT", plant_o, plant_r),
            ("R-PROOF", proof_o, proof_r), ("R-DATES", dates_o, dates_r),
        ):
            if outcome != "pass":
                disqualifiers.append({"rule_id": rid, "outcome": outcome, "reason": reason})
        by_route.setdefault(route_id, []).append({
            "approval_id": approval_id,
            "authority": authority,
            "document_ids": json.loads(doc_json),
            "status": status,
            "disputed": bool(disputed),
            "winning": bool(winning),
            "disqualifiers": disqualifiers,
        })
    return by_route


def _walk_from_sql(conn, logger, sid, query_name, purpose, sql, params, edge_route_map, route_aliases, order_id):
    rows, _ = logger.run(conn, f"{sid}:{query_name}", purpose, sql, params)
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
    row_limit_hit = rows_returned > MAX_ROWS
    depth_truncated = any(r.get("boundary_truncated") for r in raw_rows)
    if row_limit_hit:
        raw_rows = raw_rows[:MAX_ROWS]
    return normalize_walks(
        raw_rows, edge_route_map, route_aliases, order_id,
        MAX_DEPTH, MAX_ROWS, rows_returned, row_limit_hit, depth_truncated,
    )


def evaluate_case(state, logger=None):
    logger = logger if logger is not None else QueryLogger()
    ctx = state["context"]
    if not access.is_authorized(state, ctx["order_id"]):
        return access.denied_projection()
    sid = state.get("scenario_id") or "case"
    conn = build_db(state)
    try:
        verdict_rows, _ = logger.run(
            conn,
            f"{sid}:route_verdicts",
            "route verdicts from SQL condition aggregation",
            "SELECT route_id, alias, candidate_site_id, verdict FROM v_route_verdict ORDER BY route_id",
        )
        conditions = _conditions_from_sql(conn, logger, sid)
        candidates = _approval_candidates_from_sql(conn, logger, sid)
        route_evaluations = []
        route_verdicts = {}
        covering = []
        for route_id, alias, site_id, verdict in verdict_rows:
            tests = [conditions[route_id][rid] for rid in RULE_ORDER]
            route_evaluations.append({
                "route_id": route_id,
                "alias": alias,
                "site_id": site_id,
                "verdict": verdict,
                "winning": verdict == "pass",
                "tests": tests,
                "approval_candidates": candidates.get(route_id, []),
            })
            route_verdicts[route_id] = verdict
            if verdict == "pass":
                covering.append(site_id)
        covering = sorted(set(covering))

        reg_rows, _ = logger.run(
            conn,
            f"{sid}:active_register",
            "active register statements for the run viewer, order part and plant",
            "SELECT register_id, complete FROM v_active_register_for_order ORDER BY register_id",
        )
        present = bool(reg_rows)
        complete = bool(reg_rows) and all(int(r[1]) == 1 for r in reg_rows)
        register_info = {
            "present": present,
            "complete": complete,
            "register_id": reg_rows[0][0] if reg_rows else None,
            "candidate_route_ids": [],
        }
        cand_rows, _ = logger.run(
            conn,
            f"{sid}:candidate_routes",
            "candidate routes in the active register scope",
            "SELECT route_id FROM v_candidate_route ORDER BY route_id",
        )
        register_info["candidate_route_ids"] = [r[0] for r in cand_rows]

        cov_rows, _ = logger.run(
            conn,
            f"{sid}:coverage",
            "coverage partition from SQL verdicts and register completeness",
            "WITH active AS (SELECT complete FROM v_active_register_for_order), "
            "agg AS (SELECT COALESCE(MAX(CASE WHEN verdict='pass' THEN 1 ELSE 0 END),0) AS any_pass, "
            "COALESCE(MAX(CASE WHEN verdict='unknown' THEN 1 ELSE 0 END),0) AS any_unknown, "
            "COALESCE((SELECT MIN(complete) FROM active),0) AS complete FROM v_route_verdict) "
            "SELECT a.any_pass, a.any_unknown, a.complete, cr.coverage FROM agg a "
            "JOIN v_coverage_rule cr ON cr.any_pass=a.any_pass AND cr.any_unknown=a.any_unknown AND cr.complete=a.complete",
        )
        any_pass, any_unknown, register_complete, coverage = cov_rows[0]
        route_eval = {
            "route_evaluations": route_evaluations,
            "route_verdicts": route_verdicts,
            "covering_site_ids": covering,
            "coverage_inputs": {
                "any_pass": bool(any_pass),
                "any_unknown": bool(any_unknown),
                "register_complete": bool(register_complete),
            },
            "coverage": coverage,
        }

        disruption_rows, _ = logger.run(
            conn,
            f"{sid}:disruptions",
            "disruptions active at the assessment date",
            "SELECT disruption_id, site_id, kind, valid_from, valid_to, description, source_record_id "
            "FROM disruption WHERE ? >= valid_from AND ? < valid_to ORDER BY disruption_id",
            (ctx["as_of"], ctx["as_of"]),
        )
        disruptions = [
            {
                "disruption_id": r[0], "site_id": r[1], "kind": r[2], "valid_from": r[3],
                "valid_to": r[4], "description": r[5], "source_record_id": r[6],
            }
            for r in disruption_rows
        ]
        route_alias_rows, _ = logger.run(
            conn,
            f"{sid}:route_aliases",
            "route alias map",
            "SELECT route_id, alias FROM route ORDER BY route_id",
        )
        route_aliases = {r[0]: r[1] for r in route_alias_rows}
        edge_route_rows, _ = logger.run(
            conn,
            f"{sid}:edge_routes",
            "edge route membership map",
            "SELECT edge_id, route_id FROM dependency_edge ORDER BY edge_id",
        )
        edge_route_map = {r[0]: r[1] for r in edge_route_rows}

        path_params = {
            "as_of": ctx["as_of"],
            "order_id": ctx["order_id"],
            "max_depth": MAX_DEPTH,
            "limit_rows": MAX_ROWS + 1,
        }
        structural_walk = _walk_from_sql(
            conn, logger, sid, "paths",
            "recursive structural simple-path and bounded cycle discovery",
            STRUCTURAL_PATH_SQL, path_params, edge_route_map, route_aliases, ctx["order_id"],
        )
        impact_walk = _walk_from_sql(
            conn, logger, sid, "impact_paths",
            "recursive reachability from active disrupted sites to the order",
            IMPACT_PATH_SQL, path_params, edge_route_map, route_aliases, ctx["order_id"],
        )

        feed_rows, _ = logger.run(
            conn,
            f"{sid}:site_feed_resolution",
            "site feed supplier resolution through the site alias crosswalk",
            "SELECT feed_id, supplier_stated, resolved_site_id, matched_alias_code "
            "FROM v_site_feed_resolved ORDER BY feed_id",
        )
        mapping_outputs = []
        unmapped_items = []
        for feed_id, stated, resolved_site, alias_code in feed_rows:
            mapping_outputs.append({
                "feed_id": feed_id,
                "stated_value": stated,
                "resolved_site_id": resolved_site,
                "mapping_id": f"MAP-{alias_code}-{resolved_site}" if resolved_site and alias_code else None,
            })
            if resolved_site is None:
                unmapped_items.append({"kind": "site_feed", "id": feed_id, "stated_value": stated})
        unmapped_items.sort(key=lambda x: (x["kind"], x["id"]))

        return assemble_result(
            state, route_eval, structural_walk, disruptions, ctx["order_id"], register_info,
            impact_walk=impact_walk, mapping_outputs=mapping_outputs, unmapped_items=unmapped_items,
        )
    finally:
        conn.close()


def a1_meaning(state):
    """Conventional meaning vocabulary for the evidence projection."""
    predicates = []
    for pred, label in A1_PREDICATE_LABELS.items():
        predicates.append({
            "predicate": pred,
            "label": label,
            "domain_kind": None,
            "range_kind": None,
            "material": pred in ("produces", "consumed_at", "manufactures", "required_at", "assembles"),
            "direction_text": "subject -> object",
        })
    return {
        "source": "conventional relational tables (tables, FKs, CHECK predicates, site_alias)",
        "predicates": predicates,
    }
