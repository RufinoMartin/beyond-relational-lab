# From a run to a clickable proof · interface v1

The later page must be able to answer **what changed, why, and according to whom?** A final Boolean cannot tell the story. This is a logical contract for the pilot, not a prescribed object model. Document the actual keys and relative file layout in the reproduction guide. Use UTF-8 JSON, explicit units and ISO dates. Keep machine IDs stable across methods. A front end must not need to interpret business rules to colour a route.

## Run package

| Artifact | Minimum contents |
| --- | --- |
| Manifest | Schema version, method names, supported cases, relative file map, input and result digests, fixed parameters and policy versions. Separate volatile metadata like elapsed time from deterministic results. |
| Fixture catalogue | Original synthetic source rows, source IDs, mapping provenance, scenario changes, relationship direction and evidence references. No expected verdicts. |
| Per-method raw results | Case, named method, actual returned values, ordered paths and diagnostics, verification status and errors. No cherry-picked success-only file. |
| Replay projection | One UI-ready snapshot per verified allowed state, plus a refusal projection. Include the state identifier, changes from the prior state and valid transitions or a separate transition map. Unverified states unavailable, not substituted. |
| Query evidence | Executable SQL text or a stable path to it, bound parameter values, actual column names and returned rows from that run. Include reconstruction steps. Distinguish illustrative syntax from executed statements. |
| Comparison | Expected vs observed by method, coverage and unsupported cases, changes in A and workload checks in B. Report measured scope only. |

## Snapshot for an allowed state

- **Context:** fixture version, as-of date, policy, viewer scope, order, product, plant, component, requirement and unit, due date, disruptions, completeness and applicable scope. Distinguish structural connection, current exposure, individual route eligibility and final coverage.
- **Rows:** stable IDs and source fields, source system, evidence locator, observation/effective dates and stated limitations. A missing document has a missing-evidence diagnostic, not an invented row.
- **Measures:** filters, grain, order ID set, distinct exposed count, path count, per-route units and required units. Missing quantity stays missing. Do not sum alternatives or count a converging order twice.
- **Meaning:** classes, roles, crosswalks, typed predicates and policy identifiers. Link positive, negative and unresolved findings to supporting facts or missing requirements. Avoid accidental identity merges.
- **Connected facts:** nodes and directed edges with stable IDs, typed endpoints, route membership, effective interval and source reference. Supply structural paths, highlighted impact paths, coverage paths and cycle witness separately. Preserve semantic direction even when an impact walk goes in reverse.
- **Reasoning:** expose per-route tests with rule ID, operands, operator, units, pass/fail/unknown, reason and supporting row IDs. Record asserted, derived, disputed, invalid and missing separately. Show which predicate failed on expiry, not just the word “expired”. Include winning sites, coverage verdict and limitations. Deterministic order for lists; never sort away the sequence within a path.

## Presentation boundary

A denied projection is exactly `{"access":"denied"}`. Keep the test harness case label outside it. No source records, links, verdicts or shared caches reachable from that projection. Full synthetic cases may be independently inspected in the study; hiding a browser panel is not access control. Never publish non-public data in HTML, bundles, hashes, search indexes or URLs.

A future page keeps chapter, scenario, order, selected fact, lens and mode in one state. Navigation can change presentation without changing facts. A story action replaces the whole snapshot, including charts and evidence. Use verified combinations only; unknown business evidence is a real result, while a missing run is **not tested**. Distinguish **recorded run**, **live computation**, **illustration** and **not tested**. Replaying a precomputed answer is not running SQL in the browser.

## Acceptance probes

- Compare T02 and T03: same highlighted P, new M, changed verdict. T04: start, end, as-of, comparison and failed predicate visible. T05: revert to the in-window date, then remove proof. No invented expiry explanation.
- T07: requirement and confirmed capacity separately recoverable. T09 and T10: both paths, one distinct order; T10 has a cycle witness. T21 and T22: same facts, changed policy and explicit proof of the flip.
- Every edge reference and query locator resolves. Test broken references and corrupted quantities in copies, not by changing approved inputs. A verifier must detect semantic inconsistencies as well as byte drift. Re-run from fresh output paths and compare deterministic artifacts.
