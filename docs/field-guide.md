# Field guide · What does an ontology fix?

Background reading for the interactive study. Research snapshot: **25 December 2026**. The applications to the factory, trade-offs and proposed tests are our interpretations, not claims made by the sources. These references are distinct from the local experiment results. At release, the OMG and ACL entries [22, 33] were cross-checked against publisher search listings; their full pages were not independently retrieved again.

## 1 · Three rows, how many suppliers?

Procurement pays V104. Engineering qualifies S201. Finance groups the exposure under G008. Would you give all three a single surrogate key? First ask what each key names. The company operates a site, the site makes a part, and the parent owns the company. A correct join can still give a wrong answer if it collapses those three roles. Supplier **to whom, for what, where and when** is more useful than a permanent supplier flag.

Build the vocabulary from that question. A **class** is a kind of thing, a **site** in our example. An **instance** is one specific thing, TW01. A **property** describes it or links it to another thing. A **role** depends on context: a firm can sell to one company and buy from another. A **rule** says which conclusions follow. The ontology specifies the shared meanings; the knowledge graph records connected assertions; a sourcing policy makes an operational decision; the engine executes it. They need not be separate products. Gruber's knowledge-sharing work explicitly contemplated relational target languages.[1]

| What the visitor sees | Why it matters |
| --- | --- |
| Asserted: V104 operates TW01 | A row and its source, not a guess from the name |
| Derived: TW01 is a physical facility | Follows from its type and a declared subclass rule |
| Invalid: a required approval record has no document link | The record fails a completeness check |
| Unknown: is this route qualified? | That failed check does not prove rejection |

The counterexample is G008: owning an operator does not make the parent a qualified supplier. A graph with more edges can support more wrong answers if it follows the wrong verbs.

## 2 · What does an empty join prove?

A query returns no alternatives. That can mean none qualify, the feed is partial, the evidence is absent or the viewer lacks access. Only a declared complete roster with no qualifying or unresolved candidate supports the negative conclusion in this study. One documented qualifying route can still prove coverage on a partial roster. A refusal is neither result.

OWL uses open-world reasoning: absence need not mean falsity; distinct names alone need not imply different individuals. An existential restriction can imply that a child exists without naming one.[7] Translate that distinction to a qualification requiring a document. Logical existence does not provide the document. A SHACL minimum count can fail on the supplied data graph when a required value is absent.[8] The planner can therefore return unknown. This is an analogy, not an executed OWL or SHACL example. Neither SQL nor a business register automatically makes the whole world complete.

## 3 · Give the familiar approach a fair chance

A normalised database can preserve typed IDs, date intervals, contracts, provenance and the scope of completeness. PostgreSQL documents recursive component queries and cycle handling; SQLite documents traversal of a graph in tables.[3][4] Test a path-local cycle guard: deduplicating by node alone can erase a second explanation. R2RML even describes virtual RDF views over relational sources.[2] Migration is not the starting assumption.

In a star schema, separate a fact at order × assessment grain from a bridge at order × assessment × path grain. Group by the selected region or parent. Count distinct orders under the active date and exposure filters; do not count path rows as orders. Microsoft describes fact/dimension responsibilities and filter context.[5][6] A stable monthly report may need nothing more. A cross-system sourcing definition and permission-aware evidence trail answer another question entirely. Compare initial modelling, upkeep and regressions as well as correctness.

## 4 · Several tools, not a ladder

One illustrative fact: SQL row `Manufactures(TW01, C47)`; RDF shorthand `:TW01 :manufactures :C47 .`; property-graph sketch `(TW01)-[:MANUFACTURES]->(C47)`. None proves approval for DE01. Inspect the same IDs across all lenses.

- A taxonomy organises categories. A thesaurus can add preferred and alternate labels and broader/narrower concepts, as in SKOS.[16] A lightweight domain model adds agreed identities, roles and permitted inferences.
- RDF expresses statements; RDFS adds vocabulary such as subclasses; OWL supports richer axioms.[13][14][15] Validation is a different question.[8]
- A labelled property graph can carry typed directional relationships and properties.[9] It need not supply formal semantics. An operational platform can also manage mappings, actions, permissions and evidence; evaluate those separately.

## 5 · History as changes to the same factory

Philosophical ontology asks what exists and how it is related.[10] Computational modelling needs an explicit vocabulary for a purpose. There is no single company-origin story. Each row below is a demonstration idea; the last column is the cost to discuss, not a measured historical cost.

| Milestone and evidence | Before → what to let the reader do | Cost or question |
| --- | --- | --- |
| Quillian, 1966 · semantic memory research[11] | Separate descriptions → follow associations from a component | Which links matter? |
| Minsky, 1974 · frames[12] | Associations → inspect expected fields and defaults for an order | A plausible default may be unjustified |
| Gruber, 1993 · Ontolingua[1] | Local terms → translate a shared vocabulary between representations | Who reconciles meanings? |
| W3C, 1999 · RDF[13] | Local rows → exchange a statement with identifiers | Maintain stable mappings |
| Gene Ontology Consortium, 2000 · scientific collaboration[17] | Independent annotations → compare using shared terms | Ongoing curation |
| W3C, 2004 · RDFS and OWL[14][15] | Statements → infer a broader facility type | A wrong axiom propagates |
| W3C, 2009 SKOS and 2012 OWL 2 primer edition[16][7] | Labels → contrast synonym, subclass and equivalence | Choose only needed expressiveness |
| Google, 2012 · product launch[27] | Text match → distinguish two entities sharing a label | Reconciliation is not automatic proof |
| OMG, November 2015 · FIBO Foundations 1.0[22] | General roles → inspect an industry definition | Maintain versions and consensus |
| W3C, 2017 · SHACL[8] | Inferred existence → check for recorded evidence | Maintain validation separately |
| Current platform documentation · Helix Foundry[29][30] | Static model → inspect draft mappings and workflows | Who reviews the first load? |

## 6 · Operational evidence and its limits

| Institution and task | Evidence from the reviewed edition | Limit and lesson |
| --- | --- | --- |
| Gene Ontology Consortium · cross-resource annotation | GO describes multiple parents and annotation evidence, including why missing annotations need not be negative.[18][19] The 5 August 2026 release lists 38,092 valid terms and 15,129,348 annotations.[20] | Annotations are not independent experiments. Carry evidence type on each fact. |
| GLEIF · direct and ultimate accounting parent reporting | Q3 2026 report, released 22 October, p. 8 and Golden Copy exceptions distinguish no parent under the definition, parent without LEI and non-public information.[24][25] | The same blank parent key can mean different things. Consolidation does not establish a guarantee. |
| Wikidata · checking parent organisation statements | P749 report data timestamp 18 December 2026: 197,108 items processed; the report warns about false positives.[26] | Items processed are not violations. Review flagged statements rather than deleting them. |
| EDM Council / OMG · financial vocabulary | FIBO is a standards effort.[21][22] The reviewed Contracts ontology models a contract with at least two contract parties, and a contract party as a role played by a legal person.[23] | A definition is not evidence of bank deployments or ROI. Compare supplier as a role. |
| Google · disambiguation | The 2012 monument vs musician example and September 2026 organisation markup guidance illustrate entity disambiguation.[27][28] | Neither exposes the full architecture or guarantees search appearance. |

## 7 · Engine versus application

The pinned HelixDB README describes a property graph, vector and full-text engine.[32] Foundry documentation describes AI data flows, versioned mapping drafts and a first-workspace-ontology exception to review.[29][30] Its access guide describes restrictions on source visibility and graph access.[31] These are vendor descriptions, not independent deployment, privacy, licensing or performance tests. Test the engine against comparable queries; test the platform against authoring, mapping correction, evidence and access workflows. Neither has been adopted. Do not send the fixture or private information to a service for this pilot.

## 8 · Futures worth testing

| Hypothesis | Evidence now | Failure and decisive test |
| --- | --- | --- |
| AI can lower modelling cost | Zhang et al. evaluated generated ShEx schemas on knowledge-graph datasets.[33] | A believable wrong mapping. Measure expert correction time and false merges on held-out feeds; schema generation is not identity resolution. |
| Explicit policy can help agents | The original τ-bench studied repeated tool and policy tasks with simulated users.[34] | A correct explanation but an unauthorised action. Compare repeated end states and violations, not a convincing transcript. No causal benefit established here. |
| Graph-grounded retrieval can help | Edge et al. reported gains on certain global summarisation comparisons.[35] | A fluent answer follows a false edge. Compare supported answers to deterministic SQL and retrieval baselines on held-out dated decisions. Global summaries are not precise eligibility checks. |

## Sources

All sources below were consulted for the opening study on 25 December 2026. The case and proposed visuals are original. The Python licence and SQLite dedication describe those components, not this project's reuse terms.[36][37] Linked content is not redistributed. Dynamic documentation is a snapshot; revalidate before release.

- [1] [Gruber · 1993, full abstract](https://tomgruber.org/writing/ontolingua-kaj-1993/)
- [2] [W3C R2RML · 2012, abstract](https://www.w3.org/TR/2012/REC-r2rml-20120927/)
- [3] [PostgreSQL 19 · §7.8.2, parts and cycles](https://www.postgresql.org/docs/19/queries-with.html)
- [4] [SQLite · WITH §3.3, graph traversal](https://www.sqlite.org/lang_with.html)
- [5] [Microsoft · Star schema, fact and dimension tables](https://learn.microsoft.com/en-us/power-bi/guidance/star-schema)
- [6] [Microsoft · DAX, filter context](https://learn.microsoft.com/en-us/dax/dax-overview)
- [7] [W3C OWL 2 Primer · 2012, §§2, 4.2, 4.7, 5.2](https://www.w3.org/TR/2012/REC-owl2-primer-20121211/)
- [8] [W3C SHACL · 2017, §4.2.1 minCount](https://www.w3.org/TR/2017/REC-shacl-20170720/)
- [9] [Neo4j · Graph database concepts, Relationships](https://neo4j.com/docs/getting-started/appendix/graphdb-concepts/)
- [10] [Stanford Encyclopedia of Philosophy · Logic and Ontology §3](https://plato.stanford.edu/entries/logic-ontology/)
- [11] [Quillian · Semantic Memory, 1966, original report abstract](https://archive.org/details/DTIC_AD0641671)
- [12] [Minsky · MIT AI Memo 306, 1974, frames and default assignments](https://web.mit.edu/dxh/www/marvin/web.media.mit.edu/~minsky/papers/Frames/frames.html)
- [13] [W3C RDF · 1999 model](https://www.w3.org/TR/1999/REC-rdf-syntax-19990222/)
- [14] [W3C RDFS · 2004 classes and subclasses](https://www.w3.org/TR/2004/REC-rdf-schema-20040210/)
- [15] [W3C OWL · 2004 overview](https://www.w3.org/TR/2004/REC-owl-features-20040210/)
- [16] [W3C SKOS · 2009, §§5 and 8](https://www.w3.org/TR/skos-reference/)
- [17] [Gene Ontology Consortium · Nature Genetics, May 2000, common vocabulary](https://pmc.ncbi.nlm.nih.gov/articles/PMC3037419/)
- [18] [Gene Ontology · Overview, hierarchy](https://geneontology.org/docs/ontology-documentation/)
- [19] [Gene Ontology · Annotation principles and evidence codes](https://geneontology.org/docs/go-annotations/)
- [20] [Gene Ontology · 2026-08-05 release, ontology.valid_terms and annotations.total](https://release.geneontology.org/2026-08-05/release_stats/go-stats-summary.json)
- [21] [EDM Council · FIBO overview](https://spec.edmcouncil.org/fibo/)
- [22] [OMG · FIBO Foundations 1.0, adoption date](https://www.omg.org/spec/EDMC-FIBO/FND/1.0)
- [23] [FIBO · Contracts version 20260601, Contract and ContractParty](https://raw.githubusercontent.com/edmcouncil/fibo/c1a1fc127f159daf5b1a5ac7ba80534373b413f8/FND/Agreements/Contracts.rdf)
- [24] [GLEIF · Q3 2026 report, p. 8, Level 2 parent reporting](https://www.gleif.org/lei-data/global-lei-index/download-global-lei-system-business-reports/download-global-lei-system-business-report-q3-2026/q3-2026-quarterly_business_report.pdf)
- [25] [GLEIF · Golden Copy, Level 2 exceptions](https://www.gleif.org/en/lei-data/gleif-golden-copy/download-the-golden-copy)
- [26] [Wikidata · P749 report, data timestamp and caveats](https://www.wikidata.org/w/index.php?title=Wikidata:Database_reports/Constraint_violations/P749&oldid=2585942817)
- [27] [Google · Knowledge Graph launch, §1](https://blog.google/products-and-platforms/products/search/introducing-knowledge-graph-things-not/)
- [28] [Google Search Central · Organization, disambiguation](https://developers.google.com/search/docs/appearance/structured-data/organization)
- [29] [Helix Foundry · Introduction, AI data flows](https://docs.helix-db.com/foundry/start-here/introduction)
- [30] [Helix Foundry · Generation, first version](https://docs.helix-db.com/foundry/ontologies/generate-and-version)
- [31] [Helix Foundry · Access, restricted members](https://docs.helix-db.com/foundry/workspace/access)
- [32] [HelixDB · Pinned README, storage model](https://raw.githubusercontent.com/HelixDB/helix-db/cc1e11d6d8294f8737a4dc2525770ce847747c99/README.md)
- [33] [Zhang et al. · 2025, schema generation, abstract](https://aclanthology.org/2025.findings-emnlp.671/)
- [34] [Sierra · 2024, τ-bench original experiment and repeated success](https://sierra.ai/blog/benchmarking-ai-agents)
- [35] [Edge et al. · 2024, GraphRAG, abstract](https://www.microsoft.com/en-us/research/publication/from-local-to-global-a-graph-rag-approach-to-query-focused-summarization/)
- [36] [Python 3.14.9 · PSF licence v2](https://docs.python.org/release/3.14.9/license.html)
- [37] [SQLite · public domain dedication](https://www.sqlite.org/copyright.html)
