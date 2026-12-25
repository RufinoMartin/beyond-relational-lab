# Factory case · frozen reference v1

All entities and transactions are fictional. [Expected cases](../spec/cases.csv) and [coverage table](../spec/coverage.csv) are manually specified acceptance criteria, not engine output. Case IDs are test labels, never inputs to scoring logic. Each experiment starts from a named snapshot, not whatever the previous visitor left behind.

## The records on the planner's desk

| Source | ID | What the row identifies | What it does not identify |
| --- | --- | --- | --- |
| Procurement | V104 | Formosa Microelectronics Ltd., the Taiwanese legal entity that operates TW01 | The site itself |
| Engineering | S201 | Formosa Microelectronics — Taichung Plant, a site crosswalked to TW01 | A second company |
| Finance | G008 | Formosa Industrial Holdings, Singapore, parent of V104 | A qualified source or guarantor |
| Production | JP01 | Kensei Chemicals, Japan, source of X17 | A contractual counterparty inferred from reachability |
| Sourcing | MY02 | Independent Malaysian plant, potential source of C47 | Evidence of a valid qualification by itself |
| Orders | O-1042 | Nordwerk Automation, Germany: build 100 AX9 controllers at DE01, due 2027-02-05 | A financial loss forecast |

Each AX9 requires one C47. Order requirement: 100 C47, no inventory, no split sourcing, no competing orders. Assume arrival by the due date suffices; no extra assembly or transit delay. The initial as-of date is 2027-01-31. Calendar dates, no implicit local time or today's date. The working defaults below make the pilot identifiable; they are not empirical data.

## Proof paths and state

Paths here run in the direction of **impact**, not necessarily the stored predicate. `P` = JP01 → X17 → TW01 → C47 → DE01 → O-1042. Read as produces, consumed at, manufactured as, required at, assembles for. `M` = MY02 → C47 → DE01 → O-1042. Attach route IDs to site-specific supply facts; do not infer that MY02 uses X17 merely because both routes yield C47. `P` remains a structural path even while unusable. Identity and ownership edges are not material dependencies. All ordinary fixture links span all test dates unless explicitly bounded.

- **Opening (T01):** only TW01 is registered. It is available, approved for DE01/C47 throughout, has confirmed capacity 100 and promises delivery 2027-02-03. Complete source register. No incident.
- **Outage (T02):** JP01 goes offline **and** TW01 confirms it cannot deliver. These are distinct facts. A separate control (T20) removes the second fact: TW01 explicitly remains able to deliver despite the incident. Do not derive availability from the path.
- **Rescue (T03):** keep T02; add MY02, independently available, capacity 100, delivery 2027-02-03, approval Q-077 for DE01/C47 with supporting document, effective `[2027-01-01, 2027-02-01)`. A decision on 31 January qualifies even though delivery is later. No other source. T04 changes only the decision date to 1 February. T05 removes the only approval proof from **T03, not T04**; no authoritative expiry or denial can be inferred from the removed proof.
- Each further CSV row inherits its `base` recursively then applies `change`. `opening` is the only root. `P2` (T09) adds JP01 → X17 → TW02 → C47 → DE01 → O-1042 with an explicitly unavailable second component site. T10 adds TW01 → X17 as a bad upstream data edge, closing X17 → TW01 → X17. Emit a bounded cycle diagnostic, not an extra order/path. Preserve other simple paths; a global visited set that drops a second proof is wrong.
- T11 adds V105 with the same display name but no mapping to V104. T12 inspects G008 → V104 → TW01 only: no supply or guarantee for G008. T13 adds a simultaneous denial of the same authority and scope as the approval with no precedence. T14 and T15 evaluate the same facts with different viewers. T21 adds a documented site feed with `supplier=S201` resolving to TW01, not a new supplier, qualification or route.

## Rules, in order

1. **Visibility first.** Full access except T15, which is a simulated order-level refusal. Emit `denied` at the access boundary and no business fields, counts, IDs, input echoes, paths, hidden-state links or diagnostic detail. CSV dashes are test-only absence markers. Compare to the same refusal on T02. This is not a security boundary for a site shipping synthetic data to browsers.
2. **Exposure:** a currently disrupted source has a permitted, active dependency path to the selected order. The CSV `impact_paths` is a sorted set of these path aliases, separated by `+`; `-` means none for an allowed case. The order is always O-1042 for allowed rows. Count distinct exposed order IDs, not path rows. Keep alternate coverage and the disrupted path separate.
3. **Route qualification:** require availability, part, destination, supported approval, correct validity, confirmed capacity ≥ requirement and promised delivery ≤ due date. Default `decision` policy: start ≤ as-of < end. `through_delivery` also requires that same uninterrupted approval to include promised delivery, not just the decision date. The end is always exclusive. Missing required dates are not unbounded. If any mandatory condition definitively fails, that route fails; otherwise missing, disputed or indeterminate required proof means unknown. Contradictory approval evidence is not itself a definitive denial. Keep every reason, including evidence gaps alongside failures.
4. **Coverage:** any proven route → `covered`, even if the register is incomplete. Otherwise an unresolved route or incomplete register → `unknown`; otherwise → `at_risk`. The completeness statement covers the candidate roster for this part, plant, assessment date and viewer; it does not guarantee every document is present. An explicitly complete empty roster is negative evidence. A missing register is not. `at_risk` does not mean a confirmed delay, and `covered` is conditional, not a customer guarantee.
5. **Diagnostics:** `check` in the CSV names the minimum finding to assert semantically, not a string to print. `covering_sites` lists all proven sites, `-` if none. Compare exact path nodes, stable IDs, proof rows and predicates as well as labels. Reject malformed dates, negative capacity and duplicate contradictory IDs as invalid input with useful diagnostics; distinguish missing data from malformed data and separately sourced disputes.
