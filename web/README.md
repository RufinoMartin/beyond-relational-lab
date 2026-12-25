# Beyond Relational · reader edition

From the repository root, run `python3 -B -m web.build`. Open `dist/reader/index.html` directly. No server, installs, pre-existing run directories or review files are required. Rebuilding replaces the generated page only after verification. Keep edits in `web/`.

`build.py` runs the pilot twice, verifies the runs with the existing verifier, checks the resulting receipt and digests, and selects nine cases with their supporting records. `frame.html` is the shell. `objects.js` draws the sites, `story.js` renders the selected replay, `scenes.js` supplies narrative and evidence panels, and `chapters.js` connects guided chapters to the same replays. No results are computed from reader choices. This is a six-chapter study, not the full roadmap, a production benchmark or a deployment.

`#scale` opens the fourth view. Its [companion study](../scale_study/README.md) has its own key, synthetic batch, change exercise and two text-only responses. The build verifies the batch separately from the pilot. The architecture recommendation is an interactive judgement, not an experiment outcome. Study controls reset on reload.

## Checks

Run `python3 -B -m unittest discover -s tests -p test_reader.py` to compare the generated edition with the frozen cases, query records and source references. Run `python3 -B -m unittest discover -s tests` for the whole suite.

For a manual check in an isolated browser:

1. Start without a fragment. Data view opens on the documented Malaysian route. Compare Tables only and Tables + ontology: the lower rows must stay the same. Follow factory → approval → document. With the document missing, Q-077 remains; on expiry the document remains but the date check fails. Inspect the actual A1 result next to the A2 checks. The short join is illustrative; the quality locator identifies a synthetic record, not a hosted file. Open Explore on that case. Use Start the guided story or chapter 1 to start from the beginning.
2. Take the call, choose a response, try the other reply and return. The two replays have the same outage, but different dispatch evidence. Select each company/site record in chapter 2. Inspect the crosswalk and compare the second offer. No prediction may change an underlying outcome.
3. Test chapter 5 on both assessment dates and under both policies. The missing document in chapter 6 is a new case on 31 January, not a change to the expired case. Check the handover, restore the document, reset and repeat with skipped predictions.
4. Open Explore and switch network, capacity and records. Confirm the case and as-of date stay fixed. Follow a path to a source row. Open the index, verify the chapter links, reload a non-default fragment and use browser Back. A nonexistent case must not silently display a baseline verdict.
5. Repeat at narrow phone and laptop widths, including keyboard-only navigation, Escape and focus return. Predictions exist only in page memory. A fragment restores a replay, not a reader’s answers.
6. Enter At scale from the top bar and the final debrief. Compare 1, 10 and 50 notices. With 50, watch orders 01, 11, 21, 31 and 41 change under the delivery rule, then inspect the timings. Toggle the policy from the consumer section and confirm the order matrix stays in sync. Try the supplier feed and new link; the latter adds an impact pair, not an order. Follow D11 and D12 through validation, compare the two scored responses, and switch off both sources of variation to see the SQL recommendation. Reload to reset the exercises.

Smoke checks cannot show that a reader understood the distinction. The unaided reader exercise in `docs/story.md` is a separate check.