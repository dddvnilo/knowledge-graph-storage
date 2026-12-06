# Design decisions

Short records of decisions about the knowledge graph and why they were made. Newest first. How the model is used in practice: [ontology/README.md](../ontology/README.md).

## 2026-12-06: Comparison measures (task T2)

The measures listed in the README (*Evaluating and comparing structures*, approaches A and B) are defined once, in [`ksgraph/compare.py`](../ksgraph/compare.py), and used from the command line with `tools/compare.py`. The definitions follow existing tools where the group already uses them, so that numbers can be compared with earlier results:

- **Prerequisite relations in three modes.** `closure` (default) compares the transitive closures, i.e. what each structure implies. `hasse` compares the candidate as stated with the direct links of the reference, so a correct but implied link counts as an error. `lenient` is the mode of [kst-transformer](https://github.com/dddvnilo/kst-transformer) (`src/util/metrics.py`): a candidate link implied by the reference is correct, and only direct reference links count as misses. F1 of two empty relations is 1, and lenient Hamming is normalised by TP + TN + FP + FN, both as in kst-transformer. In the other modes it is normalised by the number of ordered pairs `n(n−1)`.
- **SHD counts unordered pairs** `{a, b}` whose links differ, so a reversed link is one error, while Hamming counts it as two. Jaccard and SHD are not defined in lenient mode, because there the two sides are not sets of the same kind.
- **Equivalent items** (a cycle, which a quasi-order from IITA can contain) have no unique Hasse diagram. They are reduced to a cycle through the class in id order, and classes are linked through their smallest ids. kst-transformer assumes a partial order and does not need this rule.
- **Q-matrix rates as in [`Qval`](https://rdrr.io/cran/Qval/man/validation.html):** cell accuracy (QRR), over- and under-specification rate as a share of **all** compared cells (zOSR, zUSR), and the share of items whose whole row agrees (zVRR). TPR and TNR are the rates of the confusion matrix. Qval's zTPR and zTNR evaluate a corrected matrix against the one it started from, so they measure something else. Cohen's kappa is the formula of CQ2, and the tests check the Python results against the expected CQ2 answers. Fleiss' kappa covers several sources at once.
- **Unknown cells are left out and counted.** A cell unknown in either matrix is not counted as 0, and VRR uses only items with no unknown cells.
- **Same items and competencies, or no comparison.** Relations over different nodes, and Q-matrices over different cells, are rejected with a message to map them first. Comparison across levels needs a mapping, which is a separate step with its own provenance.
- **The SPARQL counterpart.** [`queries/cq3-prerequisite-agreement.rq`](../queries/cq3-prerequisite-agreement.rq) computes the closure-mode counts and rates on the stored closures, and gives the same numbers as `tools/compare.py`. SHD, the Hasse and lenient modes, and Fleiss' kappa stay in Python.

**CQ queries are standard SPARQL, checked with a second engine.** [`ksgraph/tests/test_cq_offline.py`](../ksgraph/tests/test_cq_offline.py) runs every query in `queries/` with rdflib on the files in `store.toml` and compares the result with the same expected CSV as `tools/cq.py`. Numbers are compared as numbers, because the engines type sums differently. The test found that CQ3 (differences) relied on Virtuoso: a `FILTER NOT EXISTS` inside a `UNION` branch used `?closureB`, which was bound outside the branch. Virtuoso allows that. Standard SPARQL does not, so rdflib returned no rows. Each branch now binds both closure graphs itself, and Virtuoso and rdflib return the same three rows.

## 2026-12-06: One Q-matrix shape between its sources and its uses

Expert and LLM Q-matrices arrive as packages v0.1 (CSV + metadata, `ingest/`), are stored in the graph as the model describes, and are used for comparisons and exports. [`ksgraph/qmatrix.py`](../ksgraph/qmatrix.py) defines one shape, `QMatrix`: the core of the package (item ids, competency ids, cells 1 / 0 / unknown). Uses work on that shape; `from_package` and `from_graph` make it. If packages or the graph representation change, one function follows, and the tests show which assumption broke.

- **The seam is tested against the hand-written model.** Two packages v0.1 carrying the Q-matrices of `model-example.trig` are turned into content and metadata graphs that must be isomorphic to the hand-written ones, and the graph must give back the packages' matrices. A new Q-matrix written from a package passes every rule of `check_rdf` and reads back unchanged.
- **The graph is read with the CQ7 query**, so "export a Q-matrix" has one definition, which `tools/cq.py` also checks.
- **Rows and columns come back in id order.** The graph does not record the order of the source file; comparisons ignore order (`QMatrix.same_as`).
- **Notes on cells are stricter than package v0.1:** two annotations for one cell, and an annotation with neither confidence nor rationale, are errors.
- **Export for CDM packages is a wide 0/1 CSV** (`item,<competency>,...`) with the structure's metadata graph next to it as provenance. CDM packages need every cell, so unknown cells stop the export unless they are written as `NA` on request.
- **Decimals in canonical form.** `model-example.trig` wrote a confidence as `0.40`; generated data writes `0.4`. Both are the same `xsd:decimal`, but different RDF terms, so the example now uses the canonical `0.4`.

## 2026-12-06: KST platform runs enter the graph through an adapter on the graph side

The platform (`platform/`) stays independent of the graph. The boundary is JSON in both directions: a run saved with `AnalysisRun.to_dict()` comes in, and a structure leaves in the platform's payload form (`items`, `pairs` / `states`). [`ksgraph/platform_run.py`](../ksgraph/platform_run.py) converts runs, [`ksgraph/export.py`](../ksgraph/export.py) exports, and [`ksgraph/tests/test_platform_contract.py`](../ksgraph/tests/test_platform_contract.py) imports the platform's code to check the fields and hashes this relies on, so a change on either side shows up as a failing test.

- **Verify, don't trust.** A run records SHA-256 hashes of its inputs. The response file named in the spec must have that hash and the run's items as its columns, and a relation used as input must be in the graph with that content hash. Exported structures carry the same hash, so "ingest → export → package unchanged" (task T11) is checked by comparing hashes.
- **Only listed analyses.** `ANALYSES` maps each supported analysis to a structure type and activity class (`daks.iita` → prerequisite relation, data-driven; `kst.space` → knowledge space, transformation). Any other analysis is rejected rather than guessed; adding one is one entry.
- **What a run does not know comes from a spec file** next to it: the structure id and label, the test, and the response file or the input relation.
- **Fit results stay outside the graph for now.** `kst.validate` and `pks.blim` produce numbers about a structure and data, not a structure, and the model has no class for them yet.
- **Export queries run on files and on Virtuoso** (`queries/export/`), so the same export is tested offline and used on the live store.

## 2026-12-06: Generated TriG is deterministic

Generated TriG files are committed and regenerated, so the same data must give the same bytes; otherwise every regeneration is a diff. rdflib orders triples within a graph, but writes the graphs of a dataset in an order that depends on Python's hash seed (found by a test that compares two processes), so [`ksgraph/trig.py`](../ksgraph/trig.py) serializes each graph on its own and writes them in IRI order. Blank nodes get ids derived from the structure id (`_:qm-1.association`, `_:qm-1.parameter.0`); random ids would reorder them.

## 2026-12-06: One provenance shape for every source

Metadata graphs are written by one function, [`ksgraph/provenance.py`](../ksgraph/provenance.py) `meta_graph`, from a `Provenance` record shaped like the `provenance` block of the Q-matrix package v0.1 (activity, agents, plan, parameters, inputs, time). Every source only fills in that record, so expert and LLM packages, platform runs and later sources produce the same shape, and the shape is tested once: four metadata graphs of `model-example.trig` (LLM run from a package block, expert revision, IITA over response data, transformation) are rebuilt from code and must be isomorphic to the hand-written ones. Choices that the hand-written model left implicit:

- **The plan belongs to the first agent** (one `prov:Association`), so CQ1 gets one row per agent and plan, not duplicates.
- **Attribution is explicit.** By default the structure is attributed to every agent; a transformation computed by a program is attributed to no one, as in the model (`ks-iita-T1`, `pr-derived-T1`).
- **Nothing is guessed.** A parameter without a value, a time without a time zone, a version on a person, or an id that cannot be part of an IRI is an error, not a default.
- **Numbers keep their Turtle types:** integers as `xsd:integer`, other numbers as `xsd:decimal`, also when they come from JSON as floats.

## 2026-12-06: Model rules checked on the files

The rules in [ontology/README.md](../ontology/README.md#named-graphs) were checked only for closures and scopes. Data will now come from several converters and people, and the store accepts anything, so [`ksgraph/checks.py`](../ksgraph/checks.py) also checks metadata graphs, membership of items and competencies, Q-matrix cells, revisions, and that repeated descriptions agree ("the same IRI always means the same thing"). The checks work on the files listed in `store.toml`, not on Virtuoso, so they run without Docker, and a converter can check new data together with the existing data before writing it. `model-example.trig` passes all of them.

## 2026-12-06: Shared code in a package, tools as thin wrappers

Reading the store files (`store.toml`) and checking them against the model rules moved from `tools/kg.py` and `tools/check_rdf.py` into the package [`ksgraph/`](../ksgraph/). Converters that turn source data into TriG need exactly what `rebuild` would load, so that new data can be checked against the existing data before it is written, and they cannot depend on a script's command-line behaviour. In the package, errors are exceptions (`StoreFileError`); the tools turn them into the same messages and exit codes as before.

## 2026-11-20: Data model v0.1 (task T3)

Tested on [examples/model-example.trig](../examples/model-example.trig): queries for all of CQ1–CQ7 give the hand-computed answers (`python tools/cq.py`).

**One structure version = one named graph, with metadata and closure in their own graphs.** The content graph `struct:S` holds only the structure, so it can be compared and exported as it is. Its provenance is in `meta:S`. This is what lets several versions of "the same" structure stand side by side, which is the key requirement of the project. One metadata graph per structure, instead of one shared metadata graph, means a structure can be replaced or removed by dropping its graphs, without editing a shared graph.

**Reuse PROV-O and SKOS; add only what neither has.** Provenance is entirely PROV-O (entities, activities, agents, plans, qualified association). Competencies and mappings are SKOS. The `ks:` vocabulary adds only the structure types, Q-matrix cells, knowledge states, activity subtypes and a few properties.

**Light OWL, no reasoning.** Classes and properties are declared with domains, ranges and comments, but nothing depends on inference: Virtuoso's reasoning is limited and none of the questions need it. Data therefore states what queries need explicitly (most specific class; `prov:wasDerivedFrom` next to `prov:wasRevisionOf`).

**Q-matrix: 1 as a triple, 0 as absence inside a declared scope, unknown as an explicit node.** Writing every cell as a node would make simple queries heavy; writing only 1s would make 0 and "not considered" look the same. The declared scope (`ks:coversItem`, `ks:coversCompetency`) makes 0 well-defined and true negatives countable. Unknown cells are explicit so they are never counted as 0.

**Prerequisite closures are stored, not computed in queries.** Virtuoso 7.2.17 cannot compare two transitive closures in one query. Storing the closure at ingest makes closure-based comparison (the default evaluation mode) a plain `FILTER NOT EXISTS`. The relation as stated by the source is kept as well, so Hasse-based comparison stays possible.

**Hierarchical IRIs separated by `/`.** Local ids may contain `-` and `.`, so joining them with `-` could make two different things share an IRI. Ids can never contain `/`, so `…/test/{test}/item/{item}` cannot collide. Items are scoped by their test and competencies by their scheme.

**Competencies of different schemes are never merged.** They are linked by a `ks:CompetencyMapping`, which has its own provenance. Learning Commons is one more scheme and one more imported structure; it is treated as the reference only by queries, not by the model.

**Namespace `https://example.org/` for now.** Placeholder until the real one is chosen; it appears only in prefixes and in `store.toml`.

**English names.** Classes `UpperCamelCase`, properties `lowerCamelCase`; labels carry language tags (`@en`, `@sr`).

## 2026-11-20: Store contents are reproducible from the repository (task T6)

`store.toml` lists every file in the store, and `python tools/kg.py rebuild --yes` empties the store and loads them. Anything not listed there is not in the store after a rebuild. All files are parsed before anything is dropped, so a broken file cannot leave a half-emptied store.
