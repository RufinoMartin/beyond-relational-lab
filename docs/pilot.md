# Work package 01 · Factory computation and proof export

**Deliverable:** a reproducible, offline answer to the factory decision, plus data that a separate web team can inspect without duplicating the business rules. Not a mockup, chapter draft, design system or deployed site. This is an open-book specification, not blind replication. The [decision record](decisions.md) defines the scope and the [story](story.md) explains why the proof matters.

## Inputs and ownership

- [Factory](factory.md) defines semantics. [Cases](../spec/cases.csv) and [coverage](../spec/coverage.csv) are fixed acceptance targets created before implementation. [Experiments](experiments.md) and [interface](evidence.md) define comparisons and evidence. Preserve these inputs. Report a counterexample rather than silently repairing an inconvenient answer.
- Implementation outputs: `data/` (original synthetic source records and scenario changes), `src/` (reusable loaders, models, SQL and evaluators), `tests/`, `experiments/` (runner and repeatability checks), `docs/reproduction.md` (tested instructions, input/output glossary, one counterexample per reusable part, limitations and results). Generated replays and run evidence go in ignored `dist/pilot/`; generation must not depend on a previous run or on ignored inputs. Do not commit generated output during development.
- Python standard library, SQLite, unittest, JSON/CSV. No installs, cloud, paid calls, private sources, real transactions, telemetry, automatic downloads, third-party project code or external databases. No site, UI, JavaScript, CSS, deployment, AI service, benchmark marketing or additional industries. Only original synthetic facts. No browser needed.

## Build order and demonstration

1. Establish the data dictionary and fail-first tests against the fixed targets. Record what fails before writing the corresponding logic. Test the coverage partitions and opposing controls without relying on either implementation to define truth.
2. Deliver T01–T05 end to end first. Show the broken route, separate unavailability proof, rescue and expiry comparison. T05 starts at T03. Expand through all remaining cases in the file. Implement both comparisons with the [reuse boundary](experiments.md). Check both intended and unsupported behaviour.
3. Produce the [replay bundle](evidence.md), including real SQL, inputs, parameters and results. Exercise at least one new unlabelled scenario and presentation projection for each critical boundary. Demonstrate that deleting previous output is unnecessary by running twice to different fresh directories. No fabricated timings or output. Distinguish comparisons completed from comparisons not performed.
4. Supply these command interfaces from the project root (targets, **not implemented** at the design baseline):

```sh
python3 -B -m unittest discover -s tests -v
python3 -B -m experiments.run --out dist/pilot/run-a
python3 -B -m experiments.run --out dist/pilot/run-b
python3 -B -m experiments.verify dist/pilot/run-a dist/pilot/run-b
```

Require nonzero exit on missing cases, wrong verdicts, malformed or stale proofs and mismatched deterministic content. Zero discovered tests is not success. Keep nondeterministic run metadata explicitly separate. Verify an intentionally corrupted copy fails. Use relative paths, bound SQL parameters, fixed inputs and dates. Include actual interpreter and SQLite versions; no machine identifiers, credentials or user paths.

## Exit and later review

Return one stopped candidate, including tested revision, file inventory, command outcomes, case-by-method differences, negative tests, evidence paths, time actually observed or unmeasured, assumptions and scope not completed. Do not alter the baseline, stage, commit, push, install or publish as part of this package. No overlapping writers. Preserve partial work and give a restart point if blocked. Independent review first reproduces T02/T03/T04/T05, the converging cycle, policy flip and refusal before deciding on repairs or web work.

The eventual release is a separate decision. Review full history, commit identities, rights, asset and dependency provenance and licence, clean build and a public-file allowlist. Before any new dependency, justify it and check maintainer, integrity, direct and transitive versions, install hooks, advisories, malware-check availability and fallback. For a later authorised GitHub Pages release, verify exact HTTPS assets anonymously, an interaction and a deep link; only then add the site first in README and to About. No automatic release or social posting.
