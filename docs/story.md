# The interrupted order · story and interaction design

**You are the planner on duty on 31 January.** Procurement has one question: “Our chemical supplier has gone offline. Which orders should we warn customers about?” Keep the real decision on screen. Let the player make a prediction before revealing an explanation. This is a story game about reasoning, not a quiz about terminology. No countdown, lives, leaderboards, quizzes that gate chapters, or fake financial stakes. Predictions are local; no messages are sent.

## Index and pacing

A persistent **Contents** button opens a chapter index anywhere on the long page. Desktop may pin it as a slim rail with chapter titles and a current marker; on phone use a compact disclosure, return focus on close. Support direct links, Back/Forward, refresh, previous/next, skip to the experiment, restart chapter and reset all. Current location is not a score. Keep a short path through the incident; history, glossary, sources and technical details are one action away without losing the decision. **Guided** introduces one action at a time; **Explore** exposes verified controls without resetting facts. **Decide** and **Learn** reveal different depths of explanation, not different results.

| Chapter | Player action | Visible consequence and proof |
| --- | --- | --- |
| 01 · The call | Open O-1042. Predict whether to warn, hold, or ask for evidence. Select **Simulate disruption**. | T01 → T02. Trace Japan → Taiwan → Germany. A separate dispatch notice confirms TW01 cannot deliver. The order becomes exposed and at risk. No claim of certain loss. |
| 02 · Three suppliers? | Click V104, S201 and G008 in the source rows. Decide whether to merge them. | Cross-highlight the legal entity, site and parent in a small diagram. Show the S201 → TW01 crosswalk. Group membership is not qualification. Allow skipping this detour. |
| 03 · A second factory | Select **Enable second source**. Predict what disappears before revealing the result. | T02 → T03. The interrupted path stays lit. A separate lane adds MY02. Capacity reaches the requirement, and coverage changes. Ask: “Why is the original route still highlighted?” |
| 04 · Break it | Move the calendar from 31 Jan to 1 Feb, then choose **Go back to 31 Jan and lose the document**. | T03 → T04, then restore T03 before T05. Show the excluded end tick. Missing proof is different from expiry. A visible change log explains both reset and removal. |
| 05 · Prove it | Select the approval, change the view, inspect its dates and click the source row. | Preserve the order, date and active route. Explain the exact predicate, its operands and the reason for the result. Compare incomplete register and insufficient capacity. |
| 06 · Make the call | Reassess a changed order scenario unaided and open the debrief. | Show the player's reasoning beside the evidence, not a red/green score. Credit uncertainty when justified. What new fact would change your mind? |
| 07 · Under the hood | Switch representations and compare methods; select a real query and its result. | Same data and filters. Show an honest tie and unsupported tests. Contrast a monthly star schema, not a straw man. |
| 08 · Where the ideas came from | Explore the timeline, field examples, glossary, AI hypotheses and sources. | Each milestone changes one visible capability in the example; distinguish history, adoption, cost and conjecture. Return to the exact case. |

The fast path from 01 directly to 03 should reveal the first surprise within a minute. No definition or reading wall before the first working action. Later visitors can skip directly to **Break it** or a saved proof.

## Visual language

Take the [portfolio visual reference](https://rufinomartin.github.io/state-of-the-art-dataviz/) as family resemblance, not an asset source. Dark navy reading panels, restrained lime for selection, mono IDs and numbers, legible body type, rounded controls and subtle chart texture. Give this incident its own motif: two route lanes feeding one order ticket. Preserve position across changes. Motion should explain one change at a time, not run continuously.

- **Dependency diagram:** clickable sites and directed edges, short verbs, visible interrupted path plus separate covering route. Reveal neighbours on demand. Do not encode capacity with line thickness unless quantitatively true. List equivalent paths as text.
- **Capacity chart:** horizontal unit bars per candidate against a labelled 100-component requirement; distinguish promised units from eligible units. Compare 99 and 100. Do not stack mutually exclusive routes or draw missing evidence as zero.
- **Approval timeline:** show start, hollow exclusive end, decision marker, promised arrival and due date on one scale. Switch policy to see why delivery after expiry may matter. Missing dates get text, never invented ticks.
- **Comparison chart:** at convergence, pair the count of supporting paths with distinct exposed orders. Under the hood show measured differences only where runs exist and are comparable. No decorative numbers or benchmark chart made from fixtures.
- **Tooltips:** use short two-part explanations, e.g. “Exposed: the order depends on the failed route. Another route may still cover it.” Hover, focus or tap; Escape dismisses, click pins full evidence, focus returns. Never hide a decisive condition only in a tooltip. Use icons, text and stroke patterns as well as colour for stated, derived, invalid, disputed and missing evidence.

## Same incident, four lenses

**Rows** shows actual keys, source and dates. **Measures** shows distinct orders versus paths, grouping grain, active filters and their effect. **Meaning** shows classes, roles, mapping and which inferences are forbidden. **Connected facts** shows the permitted paths. All four bind to one selection and [evidence interface](evidence.md). Select an edge to see direction, source row, assertion versus derivation, dates, authority, limitations, rule operands and supporting query. Preserve visible failures, not just passing predicates. Never use percentage confidence without a defined basis.

## Acceptance, later web phase

- Check keyboard-only and touch, visible focus, non-colour cues, screen-reader verdict text, accessible chart tables, reduced motion, labelled units, no hover-only action. At 320 px, common phone, narrow laptop and desktop widths, keep question and selection visible. Use a stepwise breadcrumb with a table on phone instead of shrinking a network into illegibility.
- Replay T01–T05, change lens, refresh a deep link, use Back and reset. Check tooltips and chart selection stay synchronised. Try missing, invalid, disputed, denied, unavailable and empty data. Unsupported transitions explain what is unavailable rather than inventing results. A failed load must not leave an old verdict in place.
- **Human test:** invite a new reader to play the opening without hints. Record time to the first insight and help needed. Then give a new case: TW01 cannot deliver, the only substitute can supply enough on time, its approval is reported but the sole document is unavailable. Ask for the verdict, whether the disruption path changed and what evidence would settle it. Hide the solution until the prediction. Accept only an explanation of uncertainty, unchanged exposure and a trace to the missing proof. Restore valid proof as an opposite control. Record mistakes and help separately; automation is not evidence of comprehension.
