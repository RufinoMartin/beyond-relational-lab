-- A1 decision views. All executable qualification predicates live in SQL.

CREATE VIEW v_active_register_for_order AS
SELECT rs.register_id, rs.part_id, rs.plant_id, rs.viewer_id, rs.complete, rs.valid_from, rs.valid_to
FROM register_statement rs
CROSS JOIN run_context rc
CROSS JOIN "order" o
CROSS JOIN order_requirement req
WHERE o.order_id = rc.order_id
  AND req.order_id = o.order_id
  AND rs.part_id = req.component_part_id
  AND rs.plant_id = o.plant_id
  AND rs.viewer_id = rc.viewer_id
  AND rc.as_of >= rs.valid_from
  AND rc.as_of < rs.valid_to;

CREATE VIEW v_candidate_route AS
SELECT DISTINCT rt.route_id, rt.alias, rt.component_part_id, rt.candidate_site_id,
       rt.destination_plant_id, rt.order_id, ar.register_id, ar.complete AS register_complete
FROM route rt
JOIN v_active_register_for_order ar
  ON ar.part_id = rt.component_part_id
 AND ar.plant_id = rt.destination_plant_id
JOIN register_candidate rcand
  ON rcand.register_id = ar.register_id
 AND rcand.route_id = rt.route_id
 AND rcand.site_id = rt.candidate_site_id
WHERE rt.order_id = (SELECT order_id FROM run_context);

-- Coherent per-approval evaluation: each approval record is tested as one unit.
CREATE VIEW v_approval_base AS
SELECT c.route_id AS route_id,
       c.candidate_site_id AS candidate_site_id,
       c.component_part_id AS component_part_id,
       c.destination_plant_id AS destination_plant_id,
       a.approval_id AS approval_id,
       a.authority AS authority,
       a.part_id AS part_id,
       a.plant_id AS plant_id,
       a.site_id AS site_id,
       a.valid_from AS valid_from,
       a.valid_to AS valid_to,
       rc.as_of AS as_of,
       dp.promised_date AS promised_date,
       p.require_through_delivery AS require_through_delivery,
       p.window_start_inclusive AS window_start_inclusive,
       p.window_end_exclusive AS window_end_exclusive,
       COALESCE((SELECT json_group_array(doc.document_id ORDER BY doc.document_id)
                 FROM approval_document doc WHERE doc.approval_id = a.approval_id), json('[]')) AS document_ids_json,
       COALESCE((SELECT json_group_array(dn.approval_id ORDER BY dn.approval_id)
                 FROM approval dn
                 WHERE dn.route_id = c.route_id AND dn.kind = 'denial'
                   AND dn.authority = a.authority AND dn.site_id = a.site_id
                   AND dn.part_id = a.part_id AND dn.plant_id = a.plant_id
                   AND (dn.valid_from IS NULL OR dn.valid_to IS NULL OR
                        (dn.valid_from <= CASE WHEN p.require_through_delivery = 1
                                               AND dp.promised_date IS NOT NULL
                                               AND dp.promised_date >= rc.as_of
                                               THEN dp.promised_date ELSE rc.as_of END
                         AND dn.valid_to > rc.as_of))), json('[]')) AS match_denials_json
FROM v_candidate_route c
JOIN approval a ON a.route_id = c.route_id AND a.kind = 'approval'
CROSS JOIN run_context rc
CROSS JOIN policy p
LEFT JOIN delivery_promise dp ON dp.route_id = c.route_id
WHERE p.policy_id = rc.policy_id;

CREATE VIEW v_approval_flags AS
SELECT b.*,
       CASE WHEN b.part_id = b.component_part_id THEN 'pass' ELSE 'fail' END AS part_outcome,
       CASE WHEN b.part_id = b.component_part_id THEN 'part_scope_matches' ELSE 'wrong_part' END AS part_reason,
       CASE WHEN b.plant_id <> b.destination_plant_id THEN 'fail'
            WHEN b.site_id <> b.candidate_site_id THEN 'fail'
            ELSE 'pass' END AS plant_outcome,
       CASE WHEN b.plant_id <> b.destination_plant_id THEN 'wrong_plant'
            WHEN b.site_id <> b.candidate_site_id THEN 'wrong_site'
            ELSE 'destination_scope_matches' END AS plant_reason,
       CASE WHEN json_array_length(b.match_denials_json) > 0 THEN 'unknown'
            WHEN json_array_length(b.document_ids_json) > 0 THEN 'pass'
            ELSE 'unknown' END AS proof_outcome,
       CASE WHEN json_array_length(b.match_denials_json) > 0 THEN 'disputed_approval'
            WHEN json_array_length(b.document_ids_json) > 0 THEN 'documented_approval'
            ELSE 'missing_approval_document' END AS proof_reason,
       CASE
         WHEN b.valid_from IS NULL OR b.valid_to IS NULL THEN 'unknown'
         WHEN NOT (CASE WHEN b.window_start_inclusive = 1 THEN b.as_of >= b.valid_from ELSE b.as_of > b.valid_from END) THEN 'fail'
         WHEN NOT (CASE WHEN b.window_end_exclusive = 1 THEN b.as_of < b.valid_to ELSE b.as_of <= b.valid_to END) THEN 'fail'
         WHEN b.require_through_delivery = 0 THEN 'pass'
         WHEN b.promised_date IS NULL THEN 'unknown'
         WHEN NOT (CASE WHEN b.window_start_inclusive = 1 THEN b.promised_date >= b.valid_from ELSE b.promised_date > b.valid_from END) THEN 'fail'
         WHEN NOT (CASE WHEN b.window_end_exclusive = 1 THEN b.promised_date < b.valid_to ELSE b.promised_date <= b.valid_to END) THEN 'fail'
         ELSE 'pass' END AS dates_outcome,
       CASE
         WHEN b.valid_from IS NULL OR b.valid_to IS NULL THEN 'missing_approval_date'
         WHEN NOT (CASE WHEN b.window_start_inclusive = 1 THEN b.as_of >= b.valid_from ELSE b.as_of > b.valid_from END) THEN 'not_yet_valid'
         WHEN NOT (CASE WHEN b.window_end_exclusive = 1 THEN b.as_of < b.valid_to ELSE b.as_of <= b.valid_to END) THEN
              CASE WHEN b.window_end_exclusive = 1 THEN 'exclusive_end' ELSE 'after_end' END
         WHEN b.require_through_delivery = 0 THEN 'approval_covers_decision_date'
         WHEN b.promised_date IS NULL THEN 'missing_delivery_promise'
         WHEN NOT (CASE WHEN b.window_start_inclusive = 1 THEN b.promised_date >= b.valid_from ELSE b.promised_date > b.valid_from END) THEN 'approval_starts_after_delivery'
         WHEN NOT (CASE WHEN b.window_end_exclusive = 1 THEN b.promised_date < b.valid_to ELSE b.promised_date <= b.valid_to END) THEN 'approval_expires_before_delivery'
         ELSE 'approval_covers_decision_and_delivery' END AS dates_reason
FROM v_approval_base b;

CREATE VIEW v_approval_eval AS
SELECT f.*,
       CASE WHEN json_array_length(f.match_denials_json) > 0 THEN 1 ELSE 0 END AS disputed,
       CASE WHEN f.part_outcome = 'fail' OR f.plant_outcome = 'fail'
                  OR f.proof_outcome = 'fail' OR f.dates_outcome = 'fail' THEN 'fail'
            WHEN f.part_outcome = 'unknown' OR f.plant_outcome = 'unknown'
                  OR f.proof_outcome = 'unknown' OR f.dates_outcome = 'unknown' THEN 'unknown'
            ELSE 'pass' END AS status
FROM v_approval_flags f;

CREATE VIEW v_approval_choice_raw AS
SELECT c.route_id AS route_id,
       (SELECT MIN(e.approval_id) FROM v_approval_eval e WHERE e.route_id = c.route_id AND e.status = 'pass') AS pass_id,
       (SELECT MIN(e.approval_id) FROM v_approval_eval e WHERE e.route_id = c.route_id AND e.status = 'unknown') AS unknown_id,
       (SELECT MIN(e.approval_id) FROM v_approval_eval e WHERE e.route_id = c.route_id) AS any_id
FROM v_candidate_route c;

CREATE VIEW v_approval_choice AS
SELECT route_id,
       COALESCE(pass_id, unknown_id, any_id) AS selected_approval_id,
       CASE WHEN pass_id IS NOT NULL THEN 'pass'
            WHEN unknown_id IS NOT NULL THEN 'unknown'
            WHEN any_id IS NOT NULL THEN 'fail'
            ELSE 'none' END AS approval_status
FROM v_approval_choice_raw;

CREATE VIEW v_approval_candidate_public AS
SELECT e.route_id, e.approval_id, e.authority, e.document_ids_json, e.status, e.disputed,
       CASE WHEN e.status = 'pass' AND e.approval_id = ch.selected_approval_id THEN 1 ELSE 0 END AS winning,
       e.part_outcome, e.part_reason, e.plant_outcome, e.plant_reason,
       e.proof_outcome, e.proof_reason, e.dates_outcome, e.dates_reason
FROM v_approval_eval e
JOIN v_approval_choice ch ON ch.route_id = e.route_id;

CREATE VIEW v_route_condition AS
SELECT c.route_id AS route_id,
       'R-AVAIL' AS rule_id,
       'availability' AS condition,
       CASE WHEN sa.site_id IS NULL THEN 'unknown'
            WHEN sa.available = 1 THEN 'pass' ELSE 'fail' END AS outcome,
       CASE WHEN sa.site_id IS NULL THEN 'missing_availability'
            WHEN sa.available = 1 THEN 'available' ELSE 'site_unavailable' END AS reason,
       json_object('site_id', c.candidate_site_id, 'available', sa.available) AS operands_json,
       CASE WHEN sa.site_id IS NULL THEN json('[]') ELSE json_array('AVAIL:' || c.candidate_site_id) END AS supporting_ids_json
FROM v_candidate_route c
LEFT JOIN site_availability sa ON sa.site_id = c.candidate_site_id

UNION ALL

SELECT c.route_id,
       'R-PART',
       'approval_part',
       CASE WHEN e.approval_id IS NULL THEN 'unknown' ELSE e.part_outcome END,
       CASE WHEN e.approval_id IS NULL THEN 'missing_approval_record' ELSE e.part_reason END,
       json_object('required_part_id', c.component_part_id, 'approval_part_id', e.part_id),
       CASE WHEN e.approval_id IS NULL THEN
              COALESCE((SELECT json_group_array(aa.approval_id ORDER BY aa.approval_id) FROM approval aa WHERE aa.route_id = c.route_id), json('[]'))
            ELSE json_array(e.approval_id) END
FROM v_candidate_route c
LEFT JOIN v_approval_choice ch ON ch.route_id = c.route_id
LEFT JOIN v_approval_eval e ON e.route_id = c.route_id AND e.approval_id = ch.selected_approval_id

UNION ALL

SELECT c.route_id,
       'R-PLANT',
       'approval_destination',
       CASE WHEN e.approval_id IS NULL THEN 'unknown' ELSE e.plant_outcome END,
       CASE WHEN e.approval_id IS NULL THEN 'missing_approval_record' ELSE e.plant_reason END,
       json_object('required_plant_id', c.destination_plant_id, 'approval_plant_id', e.plant_id,
                   'required_site_id', c.candidate_site_id, 'approval_site_id', e.site_id),
       CASE WHEN e.approval_id IS NULL THEN
              COALESCE((SELECT json_group_array(aa.approval_id ORDER BY aa.approval_id) FROM approval aa WHERE aa.route_id = c.route_id), json('[]'))
            ELSE json_array(e.approval_id) END
FROM v_candidate_route c
LEFT JOIN v_approval_choice ch ON ch.route_id = c.route_id
LEFT JOIN v_approval_eval e ON e.route_id = c.route_id AND e.approval_id = ch.selected_approval_id

UNION ALL

SELECT c.route_id,
       'R-PROOF',
       'approval_proof',
       CASE WHEN e.approval_id IS NOT NULL THEN e.proof_outcome
            WHEN EXISTS (SELECT 1 FROM approval aa WHERE aa.route_id = c.route_id AND aa.kind = 'denial') THEN 'fail'
            ELSE 'unknown' END,
       CASE WHEN e.approval_id IS NOT NULL THEN e.proof_reason
            WHEN EXISTS (SELECT 1 FROM approval aa WHERE aa.route_id = c.route_id AND aa.kind = 'denial') THEN 'denied'
            ELSE 'missing_approval_record' END,
       json_object(
         'approval_ids', COALESCE(json((SELECT json_group_array(aa.approval_id ORDER BY aa.approval_id) FROM approval aa WHERE aa.route_id = c.route_id AND aa.kind = 'approval')), json('[]')),
         'document_ids', COALESCE(json((SELECT json_group_array(doc.document_id ORDER BY doc.document_id) FROM approval_document doc JOIN approval aa ON aa.approval_id = doc.approval_id WHERE aa.route_id = c.route_id)), json('[]')),
         'denial_ids', COALESCE(json((SELECT json_group_array(aa.approval_id ORDER BY aa.approval_id) FROM approval aa WHERE aa.route_id = c.route_id AND aa.kind = 'denial')), json('[]')),
         'disputed', CASE WHEN e.approval_id IS NULL THEN 0 ELSE e.disputed END,
         'matching_denial_ids', CASE WHEN e.approval_id IS NULL THEN json('[]') ELSE json(e.match_denials_json) END,
         'selected_approval_id', e.approval_id,
         'selected_document_ids', CASE WHEN e.approval_id IS NULL THEN json('[]') ELSE json(e.document_ids_json) END
       ),
       json('[]')
FROM v_candidate_route c
LEFT JOIN v_approval_choice ch ON ch.route_id = c.route_id
LEFT JOIN v_approval_eval e ON e.route_id = c.route_id AND e.approval_id = ch.selected_approval_id

UNION ALL

SELECT c.route_id,
       'R-DATES',
       'approval_dates',
       CASE WHEN e.approval_id IS NULL THEN 'unknown' ELSE e.dates_outcome END,
       CASE WHEN e.approval_id IS NULL THEN 'missing_approval_record' ELSE e.dates_reason END,
       json_object('approval_id', e.approval_id,
                   'valid_from', e.valid_from,
                   'valid_to', e.valid_to,
                   'as_of', rc.as_of,
                   'promised_date', dp.promised_date,
                   'require_through_delivery', p.require_through_delivery,
                   'window_start_inclusive', p.window_start_inclusive,
                   'window_end_exclusive', p.window_end_exclusive),
       CASE WHEN dp.promise_id IS NULL THEN
                 CASE WHEN e.approval_id IS NULL THEN json('[]') ELSE json_array(e.approval_id) END
            ELSE CASE WHEN e.approval_id IS NULL THEN json_array(dp.promise_id)
                      ELSE json_array(e.approval_id, dp.promise_id) END END
FROM v_candidate_route c
CROSS JOIN run_context rc
CROSS JOIN policy p
LEFT JOIN v_approval_choice ch ON ch.route_id = c.route_id
LEFT JOIN v_approval_eval e ON e.route_id = c.route_id AND e.approval_id = ch.selected_approval_id
LEFT JOIN delivery_promise dp ON dp.route_id = c.route_id
WHERE p.policy_id = rc.policy_id

UNION ALL

SELECT c.route_id,
       'R-CAPACITY',
       'capacity',
       CASE WHEN req.quantity IS NULL THEN 'unknown'
            WHEN cc.commitment_id IS NULL THEN 'unknown'
            WHEN cc.site_id <> c.candidate_site_id THEN 'fail'
            WHEN cc.unit <> req.unit THEN 'fail'
            WHEN cc.confirmed_units < req.quantity THEN 'fail'
            ELSE 'pass' END,
       CASE WHEN req.quantity IS NULL THEN 'missing_requirement'
            WHEN cc.commitment_id IS NULL THEN 'missing_capacity_commitment'
            WHEN cc.site_id <> c.candidate_site_id THEN 'wrong_site'
            WHEN cc.unit <> req.unit THEN 'unit_mismatch'
            WHEN cc.confirmed_units < req.quantity THEN 'insufficient_capacity'
            ELSE 'capacity_sufficient' END,
       json_object('required_units', req.quantity,
                   'confirmed_units', cc.confirmed_units,
                   'unit', COALESCE(req.unit, cc.unit)),
       CASE WHEN cc.commitment_id IS NULL THEN json('[]') ELSE json_array(cc.commitment_id) END
FROM v_candidate_route c
LEFT JOIN order_requirement req
  ON req.order_id = c.order_id AND req.component_part_id = c.component_part_id
LEFT JOIN capacity_commitment cc ON cc.route_id = c.route_id

UNION ALL

SELECT c.route_id,
       'R-DELIVERY',
       'delivery',
       CASE WHEN d.promised_date IS NULL THEN 'unknown'
            WHEN d.site_id <> c.candidate_site_id THEN 'fail'
            WHEN o.due_date IS NULL THEN 'unknown'
            WHEN d.promised_date > o.due_date THEN 'fail'
            ELSE 'pass' END,
       CASE WHEN d.promised_date IS NULL THEN 'missing_delivery_promise'
            WHEN d.site_id <> c.candidate_site_id THEN 'wrong_site'
            WHEN o.due_date IS NULL THEN 'missing_due_date'
            WHEN d.promised_date > o.due_date THEN 'late_delivery'
            ELSE 'delivery_on_time' END,
       json_object('promised_date', d.promised_date, 'due_date', o.due_date),
       CASE WHEN d.promise_id IS NULL THEN json('[]') ELSE json_array(d.promise_id) END
FROM v_candidate_route c
LEFT JOIN delivery_promise d ON d.route_id = c.route_id
LEFT JOIN "order" o ON o.order_id = c.order_id;

CREATE VIEW v_route_verdict AS
SELECT c.route_id, c.alias, c.candidate_site_id, c.destination_plant_id,
       c.register_id, c.register_complete,
       CASE WHEN SUM(CASE WHEN cond.outcome = 'fail' THEN 1 ELSE 0 END) > 0 THEN 'fail'
            WHEN SUM(CASE WHEN cond.outcome = 'unknown' THEN 1 ELSE 0 END) > 0 THEN 'unknown'
            ELSE 'pass' END AS verdict
FROM v_candidate_route c
JOIN v_route_condition cond ON cond.route_id = c.route_id
GROUP BY c.route_id, c.alias, c.candidate_site_id, c.destination_plant_id,
         c.register_id, c.register_complete;

CREATE VIEW v_coverage_rule AS
WITH combos(any_pass, any_unknown, complete) AS (
  VALUES (0,0,0),(0,0,1),(0,1,0),(0,1,1),(1,0,0),(1,0,1),(1,1,0),(1,1,1)
)
SELECT any_pass, any_unknown, complete,
       CASE WHEN any_pass = 1 THEN 'covered'
            WHEN any_unknown = 1 OR complete = 0 THEN 'unknown'
            ELSE 'at_risk' END AS coverage
FROM combos;
