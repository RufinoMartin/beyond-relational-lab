# Reproducing the factory pilot (Work Package 01)

**Status:** local, offline pilot implementation of the approved factory case. This document records tested commands, the data dictionary, the run-package layout, observed results, negative controls, counterexamples and limits. It is not a release note and does not start the website phase.

## Tested environment

- Python **3.14.9** (`CPython`), standard library only; no installs.
- SQLite **3.53.1** via `sqlite3`.
- Windows 11 host, Git Bash; commands run from the repository root.
- The run package records the interpreter and SQLite versions in `environment.json` and excludes machine identifiers, user paths and credentials.

## Commands (tested)

```sh
python3 -B -m unittest discover -s tests -v
python3 -B -m experiments.run --out dist/pilot/repair-02a
python3 -B -m experiments.run --out dist/pilot/repair-02b
python3 -B -m experiments.verify dist/pilot/repair-02a dist/pilot/repair-02b
python3 -B -m experiments.verify dist/pilot/repair-02a dist/pilot/repair-02b --receipt dist/pilot/repair-02-receipt.json
```

Observed outcomes for the stopped repair candidate (paths must be fresh for each run; the original run-a/run-b evidence is preserved separately):

| Command | Exit | Observed result |
| --- | --- | --- |
| unittest discover | 0 | **139 tests** (93 baseline + 33 R1–R6 + 13 Repair 02 regressions), 0 failures, 0 errors, 0 skips |
| experiments.run (repair-02a) | 0 | 29 states × 3 methods, 132 deterministic files |
| experiments.run (repair-02b) | 0 | byte/deterministic content identical to repair-02a |
| experiments.verify repair-02a repair-02b | 0 | 24 frozen key cases, 892 executed query records, 29 snapshots, 11 workload checks, 0 errors |
| verify with --receipt | 0 | receipt outside runs: 87 verified, 0 failed, 0 unverified; 0 errors |

The runner refuses a non-empty output directory, so fresh paths are required; neither run deletes or reads a previous run. `environment.json` and `volatile.json` (observed elapsed seconds) are explicitly volatile and excluded from deterministic comparison. The optional `--receipt` file is digest-bound metadata written outside the immutable run directories; it reports per-case-method verified/failed/unverified status for later consumers and is not a tamper-proof signature. Result wrappers inside runs remain `pending_key_check`.

To demonstrate a rejected replay, copy a run, alter one result or snapshot byte, and run `experiments.verify <copy> dist/pilot/repair-02b`; it exits 1 with the first failing reason. If the copy's manifest digest is recomputed after a semantic edit, verification still fails on key, trusted-reconstruction, query-evidence, snapshot or study/workload-artifact checks (see “Negative controls”).

## Inputs and data dictionary

All facts are original synthetic fixtures under `data/`. No file stores expected verdicts or case branches.

### `data/fixture.json` — opening snapshot

`schema_version` `fixture-v1`, `fixture_version` `factory-v1`. Top-level defaults: `as_of=2027-01-31`, `policy_id=decision`, `viewer_id=authorised_planner`, `order_id=O-1042`, `focus_record=null`.

| Collection | Key | Fields used |
| --- | --- | --- |
| `legal_entities` | `entity_id` | name, country, source record |
| `sites` | `site_id` | name, country, operator_entity_id |
| `site_aliases` | `alias_code` | site_id, source_system (S201 → TW01 crosswalk) |
| `ownership` | parent+child | relation, valid_from, valid_to (G008 parent of V104; non-material) |
| `parts` | `part_id` | name, unit |
| `orders` | `order_id` | customer entity, plant, product part, quantity, due_date |
| `order_requirements` | order+component | quantity, unit (O-1042 needs 100 C47) |
| `routes` | `route_id` | alias, component_part, candidate_site, destination_plant, order |
| `edges` | `edge_id` | subject_id, predicate, object_id, route_id, valid_from/valid_to |
| `approvals` | `approval_id` | route/site/part/plant scope, authority, kind (`approval`/`denial`), valid_from/valid_to (nullable), source record |
| `approval_documents` | `document_id` | approval_id, type, issued_date, locator |
| `capacity_commitments` | `commitment_id` | route/site, confirmed_units, unit |
| `delivery_promises` | `promise_id` | route/site, promised_date |
| `site_availability` | `site_id` | available (0/1), observed_date |
| `disruptions` | `disruption_id` | site_id, kind, valid_from/valid_to, description |
| `register_statements` | `register_id` | part/plant/viewer, complete (0/1), valid interval |
| `register_candidates` | register+route | route_id, site_id |
| `site_feeds` | `feed_id` | supplier_stated, observed_date (added by the site-feed scenario) |
| `policies` | `policy_id` | window_start_inclusive, window_end_exclusive, require_through_delivery |
| `viewers`, `viewer_access` | viewer (+order) | label; access `allow`/`denied` per viewer and order |
| `source_records` | `record_id` | source_system, record_type, asserted_value, observed_date, locator, note |

Dates are ISO calendar dates (`YYYY-MM-DD`), compared lexicographically; validity intervals are `[valid_from, valid_to)`. Edge predicates in the shared fixture are `produces` (site→part), `consumed_at` (part→site), `manufactures` (site→part), `required_at` (part→site), `assembles` (site→order); A2 additionally materialises `owns` and `operates` as non-material relations from ownership/site data.

### `data/scenarios.json` — scenario changes

Root is `opening`. Each scenario copies its `base` recursively and applies ordered `changes`:

- `set_context` (`as_of`, `policy_id`, `viewer_id`, `order_id`, `focus_record`)
- `add` / `update` / `remove` by primary id
- `remove_where` by matching fields

There are 24 key-labelled scenarios (`T01`–`T24`) and five unlabelled controls (`X01`–`X05`): explicit complete empty roster, missing register statement, empty incomplete roster, restricted viewer on outage facts, missing availability. `T04` (as-of 2027-02-01) and `T05` (removed approval proof) both branch from `T03`, so the missing-proof control cannot inherit the expired date. Case labels are external to every evaluator; production code contains no case-ID branches.

### `data/workloads.json` — B workload controls

Fixed parameters `max_depth=16`, `max_rows=5000`. The deeper chain has fixed expected node sequences at `2027-01-31` (`W-S1 → W-P1 → W-S2 → W-P2 → W-S3 → W-P3 → W-S4 → W-OUT`) and at `2027-07-01` (`[]`, because edge `EW-02` is date-bounded), plus dead-end off-path branch `W-PX`. No randomness or seed is used.

### Rules, predicates and reasons

Rule IDs: `R-AVAIL`, `R-PART`, `R-PLANT`, `R-PROOF`, `R-DATES`, `R-CAPACITY`, `R-DELIVERY`, plus `R-COVERAGE`.

- Route verdict: `fail` if any mandatory condition fails; otherwise `unknown` if any condition is unresolved; otherwise `pass`. All seven conditions are always reported.
- Coverage: any proven route → `covered`; otherwise unresolved route or incomplete/missing register → `unknown`; otherwise `at_risk`. `spec/coverage.csv` all eight rows are tested against both the A1 SQL view and the A2 coverage function.
- Approval dates: both required dates must be present; `start <= as_of < end`; under `through_delivery` additionally `start <= promised_delivery < end`. A missing end date is not unbounded. Disputed approval (approval and denial with same authority and scope) is `unknown/disputed_approval`, not a definitive denial.
- Paths: material edges only; roots are source nodes of the full material graph; walk uses edges active at `as_of`; path-local visited set (simple paths, no depth-cap substitution); canonical bounded cycle witnesses; result paths are sorted by alias while node order inside each path is preserved.

## Implementation map and reuse boundary

| Area | File | Role |
| --- | --- | --- |
| Shared loader | `src/fixtures.py` | load fixtures, scenario inheritance, strict validation, workload state |
| Shared metadata | `src/rules.py`, `src/semantics.py` | rule IDs/operators; explicit identity kinds, roles, term mappings, relation types |
| Shared access | `src/access.py` | visibility-first refusal projection `{"access":"denied"}` |
| Shared traversal helpers | `src/paths.py` | normalise walks, canonical cycles, assemble result |
| Shared policy | `src/policy.py` | A2 route qualification/coverage evaluator (also used by A2 Python) |
| A1 | `src/sql/a1_schema.sql`, `src/sql/a1_eval.sql`, `src/a1.py` | conventional normalised schema; qualification predicates, coverage truth table and recursive path discovery in SQL |
| A2 SQL | `src/sql/a2_schema.sql`, `src/a2_model.py`, `src/a2_sql.py` | explicit semantic tables/catalog; SQL recursive path discovery; SQL fact fetch into shared policy evaluator |
| A2 Python | `src/a2_python.py` | same semantic dataset; in-memory adjacency DFS for path discovery; no SQLite usage |
| Evidence | `src/snapshot.py` | UI-ready projection (context, rows, measures, meaning, connected facts, reasoning) |
| Dispatch/parity | `src/engine.py` | three method entry points and canonical parity projection |
| Experiments | `experiments/run.py`, `experiments/workloads.py`, `experiments/verify.py` | run generator, B workload comparisons, verifier |

**Reuse boundary:** three execution paths — `a1_sql`, `a2_sql`, `a2_python`. Shared loading, serialisation, access projection, result assembly, snapshot layout and tests are common. A1 and A2 have genuinely distinct mappings and decision implementations (A1 SQL views/predicates vs A2 semantic tables + shared Python policy evaluator). A2 SQL and A2 Python share the policy evaluator and semantic catalog but **not** path discovery: SQL uses a recursive CTE; Python walks an adjacency index itself. Java/OWL/graph engines are not used.

**Blind spots of sharing:** both models share the fixture loader and validation, and both A2 paths share the policy evaluator; a shared bug there would not be caught by cross-method parity. A1's independent SQL predicates provide the main opposing implementation for route tests. The snapshot projection is shared, so projection-shape bugs affect all methods together; tests and verify target semantic fields independently.

### Run package (`dist/pilot/run-a`, `dist/pilot/run-b`)

| Path | Contents |
| --- | --- |
| `manifest.json` | schema `run-v1`: methods, supported states, input/result digests, relative file map, fixed parameters and policy versions; no timestamps, output paths or volatile values |
| `environment.json` | python_version, python_implementation, sqlite_version (volatile, excluded from comparison) |
| `volatile.json` | observed elapsed seconds (volatile, excluded from comparison) |
| `inputs/` | verbatim copies of `data/fixture.json`, `scenarios.json`, `workloads.json` with digests verified against current `data/` |
| `fixtures/catalogue.json` | source rows, identity catalogue, crosswalks, relationship direction, scenario changes, evidence refs; no expected verdicts |
| `results/<method>.json` | per-case raw result for `a1_sql`, `a2_sql`, `a2_python`; denied result is exactly `{"access":"denied"}`; allowed results carry `query_refs` |
| `queries/<method>.json` | executed SQL text, bound parameters, columns and returned rows (`a2_python` has no SQL entries) |
| `queries/workloads.json` | executed SQL for B workload comparisons |
| `snapshots/<state>.json` | canonical UI-ready snapshot per state (from `a2_sql`), denied snapshots exactly `{"access":"denied"}` |
| `snapshots_by_method/<method>/<state>.json` | per-method snapshots for parity inspection |
| `comparison/a_comparison.json` | A comparison: agreement, inventory, vocabulary locations, change exercise, false implications, counterexample |
| `comparison/b_workload.json` | B checks: deeper chain, direct lookup, group aggregation, convergence/cycle, update/requery, no-op |
| `comparison/method_parity.json` | cross-method canonical equality summary |
| `comparison/coverage_table.json` | all eight coverage truth-table rows from A1 SQL and A2 Python |
| `transitions.json` | state metadata, valid transitions, explicit invalid `T04 → T05`, no-op control |

Snapshot contract keys: `state_id`, `fixture_version`, `policy`, `context`, `measures`, `rows`, `meaning`, `connected_facts`, `reasoning`, `changes_from_prior`, plus `query_refs` on allowed snapshots. `connected_facts` separates `structural_paths`, `impact_paths`, `coverage_paths`, `cycle_witness` and includes typed non-material `owns`/`operates` edges. `rows` gives each row an effective `limitations` explanation built from effective facts, a separate dated `original_observation` with the original note, and an `override_trail`; source rows also carry `superseded_by_scenario_changes`. `measures` includes `traversal_complete`; `context` includes a fixed-evidence `assessment_basis` (the assessment date is a counterfactual validity test, not a knowledge claim); `reasoning` keeps `route_tests`, coverage rule, asserted/derived/disputed/invalid/missing lists, `path_bounds` and limitations; `meaning` carries explicit classes, resolved roles, crosswalks, predicates, policy, `mapping_outputs` and `unmapped_items`; `changes_from_prior` carries the effective change trail. A missing document is a `missing` diagnostic (`code=missing_document`) naming the approval actually selected by the evaluated R-PROOF proof, with supporting IDs consistent with that proof; it is never a fabricated row. Traversal bound hits withhold definitive negatives (`exposed`/`distinct_exposed_orders` null unless positive proof exists) and surface bound details in results and snapshots.

## Observed results (all three methods agree on all 29 states)

| Case | Exposed | Impact paths | Distinct exposed orders | Coverage | Covering sites | Route verdicts |
| --- | --- | --- | --- | --- | --- | --- |
| T01 | 0 | - | 0 | covered | TW01 | P pass |
| T02 | 1 | P | 1 | at_risk | - | P fail |
| T03 | 1 | P | 1 | covered | MY02 | M pass, P fail |
| T04 | 1 | P | 1 | at_risk | - | M fail, P fail |
| T05 | 1 | P | 1 | unknown | - | M unknown, P fail |
| T06 | 1 | P | 1 | unknown | - | P fail |
| T07 | 1 | P | 1 | at_risk | - | M fail, P fail |
| T08 | 1 | P | 1 | at_risk | - | M fail, P fail |
| T09 | 1 | P+P2 | 1 | covered | MY02 | M pass, P fail, P2 fail |
| T10 | 1 | P+P2 | 1 | covered | MY02 | M pass, P fail, P2 fail; cycle witness X17→TW01→X17 |
| T11 | 1 | P | 1 | covered | MY02 | M pass, P fail |
| T12 | 1 | P | 1 | at_risk | - | P fail |
| T13 | 1 | P | 1 | unknown | - | M unknown, P fail |
| T14 | 1 | P | 1 | covered | MY02 | M pass, P fail |
| T15 | denied | - | - | - | - | projection exactly `{"access":"denied"}` |
| T16 | 1 | P | 1 | unknown | - | M unknown, P fail |
| T17 | 1 | P | 1 | at_risk | - | M fail, P fail |
| T18 | 1 | P | 1 | covered | MY02 | M pass, P fail |
| T19 | 1 | P | 1 | covered | MY02 | M pass, P fail |
| T20 | 1 | P | 1 | covered | TW01 | P pass |
| T21 | 1 | P | 1 | covered | MY02 | M pass, P fail |
| T22 | 1 | P | 1 | at_risk | - | M fail, P fail |
| T23 | 1 | P | 1 | covered | MY02 | M pass, P fail |
| T24 | 1 | P | 1 | at_risk | - | M fail, P fail |
| X01 empty complete roster | 1 | P | 1 | at_risk | - | (no candidates) |
| X02 missing register | 1 | P | 1 | unknown | - | (no candidates) |
| X03 empty incomplete roster | 1 | P | 1 | unknown | - | (no candidates) |
| X04 restricted viewer on T02 facts | denied | - | - | - | - | identical refusal projection |
| X05 missing availability | 1 | P | 1 | unknown | - | M unknown, P fail |

Exact ordered nodes/edges: P = `JP01 → X17 → TW01 → C47 → DE01 → O-1042` (edges E-01,E-02,E-03,E-04,E-05); M = `MY02 → C47 → DE01 → O-1042` (E-M-01,E-04,E-05); P2 = `JP01 → X17 → TW02 → C47 → DE01 → O-1042` (E-01,E-P2-01,E-P2-02,E-04,E-05). T10 emits the bounded cycle witness only, with no extra path or order.

## Experiment A — explicit meaning vs conventional SQL (same engine)

- **Agreement:** 29/29 states, 0 differences in canonical results (`a1_sql` vs `a2_sql`).
- **Measured inventory at T03:** A1 has 23 tables, 6 views, 5 indexes; A2 has 26 tables, 4 indexes, 2 domain/range triggers. Separate code-size scopes (manual inventory, not a timing or maintenance-cost claim): A1 model files 936 lines; A2 shared semantics/policy files 817 lines; A2 SQL/path files 776 lines; A2 Python traversal file 309 lines.
- **Change exercise (computed from separate comparable runs, not artifact edits):** both policies already exist in the opening fixture, so toggling them is a data/context fixture change, not a source edit. For the site-feed fixture toggle `T03 -> T21` (only a site_feed/source_record row is added), the two separately built states differ in canonical field `mapping_outputs`: base outputs `[]`, changed outputs `[F-201: S201 -> TW01 via MAP-S201-TW01]`, unmapped items remain `[]`; both models resolve the feed to TW01 through the existing S201 crosswalk without new routes or mapping rows. For the policy toggle, all 29 states were separately evaluated under `decision` and `through_delivery` with only `policy_id` changed. Observed full-output changed cases: 24 of 29 (reason/operand evidence can change even when the verdict does not); decision-output changed cases: 13 of 29 (`T03`, `T05`, `T09`, `T10`, `T11`, `T13`, `T14`, `T18`, `T19`, `T21`, `T22`, `T23`, `X05`; exact computed lists and fields are in `comparison/a_comparison.json`). The observation exposes inputs, changed case lists and changed fields per case; wall-clock time and maintenance cost remain **unmeasured** and no manual copy-count advantage is claimed.
- **Conclusion:** no outcome advantage for A2 on this fixture; both encode the same meaning equally well for verdicts. A2 consolidates the predicate vocabulary into one catalog shared by SQL loading, both paths and evidence projection, at the cost of more declarations and code; A1 is smaller and simpler for direct SQL consumers. This is an honest tie on decisions; maintenance advantage and timing are not measured.
- **Counterexample:** a stable monthly single-source sales report (one fact table, conformed date/product/region dimensions, no identity ambiguity, no contextual roles, no dated policy versions) is better served by a conventional star schema; an explicit semantic layer would add mapping and governance cost without changing any decision.

## Experiment B — recursive SQLite vs Python adjacency (frozen A2 semantics)

Both sides consume identical authorised facts, effective edges, policy version, date, duplicate/cycle semantics and the same `src/policy.py` evaluator; path discovery is separate (SQLite recursive CTE vs Python adjacency DFS with path-local visited). Observed checks in `comparison/b_workload.json`, all `equal=true` (11 checks):

1. **Deeper chain** — deterministic six-hop chain with off-path dead-end `W-PX` reaches the pre-specified ordered node sequence `["W-S1","W-P1","W-S2","W-P2","W-S3","W-P3","W-S4","W-OUT"]` at 2027-01-31 in both; at 2027-07-01 the dated edge `EW-02` breaks reachability and both return `[]`; off-path branch is excluded.
2. **Direct lookup** — capacity lookup for route M equals 100 at T03 and 99 at T07 in both SQL and Python.
3. **Group aggregation** — impact paths grouped by `order_id` (grain: distinct order; path_count secondary) give `{O-1042: path_count=2, distinct_orders=1}` at T09 and T10, identical in both; two paths are not counted as two orders. Under row caps (`max_rows` 1–3), both engines now group the same deterministic retained proof set shown in detail, excluding overflow and cycle diagnostics, then dedupe at the declared path grain: SQL uses a genuine SQL `GROUP BY` over a retained CTE that reproduces the detail window (not a cap on a final sum), and Python groups its retained detail. On an incomplete walk with an empty retained set the result carries `bounds.complete=false` / `traversal_bound_hit`, so empty rows are not proof of no exposure. Controls cover `T09` 1/1, 2/2 and `T10` 0/0, 1/1, 2/2 retained paths/group count, plus default, mid-chain, duplicate-edge and cycle cases.
4. **Convergence/cycle** — T09 and T10 produce identical canonical results across SQL and Python: paths P and P2, one distinct exposed order; T10 adds canonical cycle witness `X17 → TW01 → X17` (edges E-02, E-CYCLE) only; T09 has none.
5. **Update then re-query** — starting at T03, changing as-of to 2027-02-01 and re-querying equals a fresh rebuild from T04 for both engines, and reverting equals T03. Capacity update T03→T07 (C-077=99) equals fresh T07 (`at_risk`), restoring 100 equals fresh T03 (`covered`) for both.
6. **No-op control** — re-querying without changes equals baseline and fresh rebuild in both engines.

**Scope limit:** these are correctness/parity checks on a tiny synthetic graph. No latency, memory, scale, engine or production performance ranking is claimed; elapsed time is marked unmeasured in the B artifact.

## Negative controls and integrity checks

- **Unit tests (139, all pass):** data dictionary; scenario inheritance; validation rejecting malformed dates (`malformed_date`), negative capacity (`negative_capacity`), duplicate identical/conflicting ids (`duplicate_id`, `duplicate_conflicting_id`), malformed intervals, unknown references, invalid relation domain/range, missing fields (distinct from malformed/missing evidence); all eight coverage-table rows in both A1 SQL and A2 Python; all 24 frozen cases across all three methods; exact nodes/edges; exposure vs coverage controls; T03/T04 boundary flip; T05 unknown not expiry; T09/T10 paths/cycle; T11 identity; T12 ownership; T13 dispute; T15 refusal; T21/T22 policy flip; snapshot contract and edge/query references; unlabelled controls; A/B parity and update/requery; runner/verify behavior. Repair 01 regressions add coherent per-approval qualification and contradictory-denial expiry checks; inconsistent key/unit validation and diluted evidence controls; mid-chain activation, dated expiry, duplicate paths, depth/row truncation with withheld negatives and bound propagation; effective snapshot explanations, original-observation separation and change trails; equal replays with mutated snapshot measures, actual query rows, case-mismatched locators and per-method snapshots rejected against trusted local reconstruction; verified/failed/unverified receipts; dynamic mapping parity, unmapped outputs and computed change deltas. Repair 02 regressions add selected-proof ownership for missing documents under rare renewal IDs and reversed input order (T05 unchanged); exact retained-detail/group parity under caps with incomplete-empty signalling and genuine SQL grouping; and trusted reconstruction comparison of `a_comparison.json` study observations, `b_workload.json` check values and `queries/workloads.json` entries, tested clean, each artifact mutated, both mutated, and a workload value changed while its `equal` flag stays true.
- **Corrupted replay (observed on repair runs):**
  - Byte edit in `repair-01a/results/a2_sql.json` copied to `dist/pilot/repair-01-corrupt-byte`: `experiments.verify` exited **1**, first error `digest_mismatch [run_a]: sha256 differs for results/a2_sql.json` (plus result_digest/replay mismatches). Original byte-corrupt evidence `dist/pilot/corrupt-byte` is preserved.
  - Semantic edit (T04 coverage changed to `covered`) with manifest digests recomputed copy `dist/pilot/repair-01-corrupt-semantic`: exited **1** with manifest/replay mismatch, `key_mismatch [a2_sql:T04]: coverage: observed 'covered' expected 'at_risk'`, `semantic_mismatch` (coverage vs route tests), `semantic_mismatch` (`result differs from trusted reconstruction in fields ['coverage']`), `method_parity_mismatch` and snapshot-reasoning consistency error. A receipt generated for the failing pair (`dist/pilot/repair-01-receipt-failed.json`) reports `verified=false`, `failed=3`, `unverified=0`, `verified=84`, with `cases.T04.a2_sql="failed"`. Original semantic-corrupt evidence `dist/pilot/corrupt-semantic` is preserved.
- **Evidence-mutation regressions (R5):** equal replay copies with recomputed manifests are rejected when snapshot `measures.route_units` is changed in both copies, when `queries/a2_sql.json` `T07:capacity` rows are emptied (actual query evidence compared against trusted local reconstruction), when both are changed, when a snapshot query locator points at another case, when snapshot coverage outcome is flipped, and when only a per-method snapshot is changed. Verification reconstructs trusted results, snapshots and query evidence from current data with trusted code and never executes SQL supplied by a replay; it does not alter immutable run wrappers, which remain `pending_key_check`.
- **Study/workload artifact mutations (Repair 02):** on disposable equal-manifest pairs with refreshed digests, verification compares `comparison/a_comparison.json`, `comparison/b_workload.json` and `queries/workloads.json` against trusted in-process reconstruction of current data (never replay-provided SQL). It rejects a changed policy-observation `decision_changed_count`, wiped workload query entries, both changes together and a changed reported workload value with `equal=true`; the CLI exits nonzero and the receipt sets overall `verified=false` with artifact-level errors while unchanged individual case rows remain honestly `verified` (87 verified, 0 failed), rather than claiming the whole replay was checked only through booleans. Clean control passes with 87 verified.
- **Stale proof rejection:** copying a run, changing `inputs/fixture.json` and recomputing run digests triggers `stale_input` because run inputs no longer match current `data/`. Missing cases, wrong verdicts, missing files, unlisted files and drift between run-a/run-b are each covered by tests and produce nonzero verifier exit.
- **Access boundary:** T15 and X04 on contrasting facts return exactly `{"access":"denied"}`; no counts, rows, paths, hidden-state links or diagnostic fields are present; tests assert equality of both projections while the allowed worlds differ.

## Counterexamples per reusable part and limitations

- **Meaning/semantic layer (A2):** the monthly star-schema report above; also on this fixture the semantic layer changes no verdict, so the benefit is structural clarity/reuse, not decision quality.
- **Traversal layer (B):** direct lookup or fixed star-schema grouping for a stable monthly report needs no recursive path walk; SQLite recursion and a Python adjacency index are overkill there. The Python index is not a graph database, and small runs cannot establish production scaling.
- **Evidence/replay layer:** a precomputed replay snapshot is wrong for live operational data that changes between runs; the pilot proves offline replay only. A denied projection is a simulated access boundary, not a production security control (synthetic data may be read directly in this open repository).
- **Policy layer:** the `decision` policy assumes approval at sourcing time is meaningful; the `through_delivery` comparison shows a different policy can flip coverage on identical facts. Neither is an empirical contract; each verdict is restricted to its labeled policy.
- **General limits:** single synthetic order and factory-scale toy graph; calendar dates only; no inventory/split-sourcing/competing orders; no financial loss forecast; conservative SQL/Python defaults are working defaults, not empirical data; no real performance, AI quality, future-of-ontologies, deployment or reader-comprehension claim is made. Time was not measured for the A change exercise; only run-level elapsed seconds are recorded in volatile metadata.
- **Unsupported / out of scope:** website, visual design, HTML/CSS/JS, additional domains (banking, AI operations), external engines/OWL/graph databases, dependency installs, Git commits/pushes/releases, production security, benchmark claims. A successful run is not independent acceptance; independent review owns reproduction of T02–T05, the converging cycle, policy flip and refusal before any next phase.
