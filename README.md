# Beyond Relational

**[Open the interactive study →](https://rufinomartin.github.io/beyond-relational-lab/)**

**Our chemical supplier has gone offline. Which orders should we warn customers about?**

You are the planner for a German factory. One order needs 100 controllers. Follow a component back to Taiwan and a chemical back to Japan. Cut that supply line. Then bring a second factory online. **The first path is still broken. Is the order still in trouble?**

**When two systems mean different things by “supplier”, what exactly does an ontology fix?** Change the facts, compare representations and follow a verdict back to its evidence. No SQL knowledge or repository checkout required.

## Four ways to explore

- **Data view** — follow a factory approval to its supporting document in SQL and in a shared business model.
- **Explore** — change a condition and inspect the evidence behind the decision.
- **Guided** — follow one order through six chapters and make the call yourself.
- **At scale** — compare 1, 10 and 50 disruptions, change a rule, and see how two AI agents handled the [same four tickets](scale_study/README.md).

## Reproduce the study

Run `python3 -B -m web.build` at the repository root, then open `dist/reader/index.html`. Tested with Python 3.14.9 and SQLite 3.53.1. No third-party packages required. Run `python3 -B -m unittest discover -s tests` for the full suite.

The build verifies two fresh pilot runs and embeds nine selected synthetic replays and their query records. The browser does not run SQL or send predictions anywhere. The scale study has a separate answer key and measurements. See [reader checks](web/README.md) and [pilot reproduction](docs/reproduction.md). The CSVs below are expectations fixed before code, not observations.

## Reading order

| Start here | What you will find |
| --- | --- |
| [Story and interaction design](docs/story.md) | A playable incident, chapter index, linked charts, view switches and evidence inspector |
| [Factory case](docs/factory.md) | Synthetic facts, identities, date rule and failure cases |
| [Expected cases](spec/cases.csv) · [Decision table](spec/coverage.csv) | Independent acceptance targets, including negative controls |
| [Experiments](docs/experiments.md) | A strong SQL baseline, separate tests of meaning and traversal, limits on conclusions |
| [Evidence interface](docs/evidence.md) | What the page needs from a reproducible run |
| [Teaching notes and sources](docs/field-guide.md) | From semantic memory to enterprise software; what the evidence actually establishes |
| [Decisions and open questions](docs/decisions.md) | Scope, alternatives, uncertainties and gates |
| [Pilot work package](docs/pilot.md) | Deliverables, reproduction commands, review boundaries and release safeguards |

## What would count as a result?

A route can be connected to a disruption without proving a shortage. A missing record can be different from a negative finding. A conventional relational design may be the best solution. Show the cases where it wins. Never use a small example to estimate production performance or predict the capabilities of future AI.

Original synthetic fixtures only. No redistribution licence has been selected. References are credited to their publishers and remain subject to their own terms.