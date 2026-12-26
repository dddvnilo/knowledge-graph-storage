# Design decisions

Short records of decisions about the knowledge graph and why they were made. Newest first.

## 2026-12-26: The published expert matrix is corrected in a new version

In Table 2 of Tatsuoka and Tatsuoka (1992), the values of `A1` (at least one addend has a whole part) and `A2` (both have) contradict their descriptions in items 5 and 16; the names of the two rows were probably swapped. The transcription is faithful: the scanned table was checked.

- **The published matrix stays as it is.** `tatsuoka-1992-q-table2-items01-19-v2` is a revision of it (`prov:wasRevisionOf`) that changes only those four cells, each with its rationale. This is what versions in the graph are for: what was published, what was corrected and why can all be read and compared.
- **The correction is attributed to the project team,** not to the authors. Its plan states the rule, and a test applies it to the expressions of the items, so nobody has to take it on trust.
- **CQ2 compares every LLM run with both versions.** The models followed the descriptions, so four cells per run counted as errors: the mean kappa of the pilot runs rises from 0.726 to 0.775 (GPT-6 Sol) and from 0.813 to 0.862 (Claude Sonnet 5.5). Their order does not change.

## 2026-12-26: The whole system starts with one docker compose

`docker-compose.yml` in the root runs Virtuoso, the graph's API and the KST platform, and `tools/e2e.py` checks the circle between them.

- **The API runs inside Docker.** With the platform in Docker and the API outside it, about 1 in 200 calls from the platform hung for 10 seconds and failed (Docker Desktop on Windows; 12 of 5,368 calls in one test, 4 of 830 in another). Between containers, 6,000 of 6,000 succeeded.
- **The platform's own compose file is included, not copied.** It comes from the submodule, and `infra/platform.override.yml` holds the only differences: the address of the graph's API, no published database port, and no test suite at start.
- **Virtuoso is filled on every start** from `store.toml`, so it always matches the files. Imports are files too (`data/imported/`), so they come back.
- **The platform's service key is made automatically,** once, and kept in a volume that only the two services see.
- **The API and Virtuoso listen on this computer only,** because neither asks who is calling.

## 2026-12-24: The graph reads the platform with a service key

The platform now has user accounts, and its API answers only for the owner of a run. An import must read a run that any user sent, so the graph has a service account there (permission `runs.read_all`): its key may read any run, step and dataset by id. A user's own key would work only for that user's runs.

- **The key comes from `KG_PLATFORM_TOKEN`,** in the environment or `infra/.env`, and is sent as `Authorization: Token <key>`. There is no command-line option for it, because arguments are visible in the list of processes.
- **A missing or refused key is an error of its own** (502 with the name of the setting), not a run that "does not exist".
- **The submodule moved to the platform's version with accounts,** together with this change, because the older import cannot read from it.

## 2026-12-20: The KST platform is a git submodule

The platform is developed in its own repository, [andro02/kst-platform](https://github.com/andro02/kst-platform), which the SOTIS course grades separately; the copy in `platform/` was older and lacked `pks.ita`. `platform/` is now a git submodule pointing to that repository, at a fixed commit, so the path every tool and test here uses stays the same:

- `ksgraph/tests/test_platform_contract.py` checks the fields and hashes the conversion relies on against the platform's real code, and no longer skips `pks.ita`;
- `tools/platform_run.py` still runs analyses through `platform/docker-compose.yml`.

At run time the graph uses the platform as a service, through its HTTP API (`ksgraph/platform_import.py`). Moving the submodule to a newer platform commit is a deliberate change (`git -C platform pull`, then commit), so the contract test runs against it before it is used. After cloning, `git submodule update --init` fetches the platform. How the model is used in practice: [ontology/README.md](../ontology/README.md).

## 2026-12-19: Imports through the API are fetched from the platform and kept twice

`POST /api/imports/platform-step` brings a result of the KST platform into the graph ([api/README.md](../api/README.md#importing-a-result-from-the-kst-platform)). It uses the same adapter and the same checks as the saved runs in `examples/platform/`.

- **The graph fetches, the client only points.** The client names the run and the step, and the API takes the result and the response file from the platform itself. The web interface does not carry data between the two services, and a result cannot be changed on the way.
- **Kept as a file and in Virtuoso.** `rebuild` empties Virtuoso and loads only files, so each import is also written to `data/imported/`. Whether it becomes part of the shared data is decided by committing the file.
- **All or nothing.** The file is written first and the metadata graph last, because a structure is visible through its metadata. If Virtuoso fails in between, the file and the new graphs are removed.
- **Inputs are recognised by hash, nothing is guessed.** Known responses keep their id, description and test. The caller is asked only when the graph cannot know: the test of new responses, and which relation was used when several have the same content (IITA versions 1 and 2 on the PISA data do).
- **A web page must be named to import.** Any page may read, but a page could otherwise write to a service on the visitor's own computer. There are no user accounts, so the API belongs on a network only the group can reach.

## 2026-12-19: An HTTP API for reading the graph

The KST platform became a service of its own, in its own repository, and one web interface will use both. A web page cannot call the command-line tools, so the graph gets an HTTP API ([api/README.md](../api/README.md)).

- **The logic is in `ksgraph`, the API only adds URLs.** [`ksgraph/catalog.py`](../ksgraph/catalog.py) returns plain dicts and knows nothing about HTTP. Its answers are tested against the same expected results as the CQ queries, so the two cannot drift apart.
- **Virtuoso or the files, with the same answers.** `python -m api --files` needs no Docker, which makes it easy to develop the web interface against. A test compares both at every address.
- **Simple queries, joined in Python.** Virtuoso limits paths and `BIND` ([infra/README.md](../infra/README.md#known-virtuoso-behaviour)), so lineage and counterparts are read with plain patterns and put together in Python.
- **Ids, not IRIs.** The namespace is still a placeholder, and clients should not depend on it.
- **Comparisons check the test and the scheme.** Item ids are local to their test, so item `a` of two tests is not the same item. `tools/compare.py` now also refuses knowledge spaces over different items, which it used to compare without a warning.

## 2026-12-19: ITA is the second method over the same responses (task T9)

`pks.ita` joins `daks.iita` in the adapter for platform runs, with runs over the PISA 2003 and the simulated responses. IITA versions 1-3 are variants of one method; ITA (R package pks) is a different one, so the graph now compares two methods over the same data. kst-transformer can be added the same way when it is ready.

- **The runs come from the platform's own repository.** [andro02/kst-platform](https://github.com/andro02/kst-platform) is where the platform is developed now, and the copy in `platform/` is older and has no `pks.ita`. The contract test skips that one analysis until the copy is replaced; how the platform is included here is still open.
- **The threshold is not a parameter in the graph.** The method chose it from the data, so the graph records how (`search`), and the saved run holds the value.

## 2026-12-13: Fit to data and assessment stay with the platform

The KST platform also computes how well a structure fits response data (`kst.validate`: gamma, VC, DI, DA; `pks.blim`: BLIM fit) and assesses respondents (`kst.assess`, `pks.assess`: each respondent's state and fringes). These results are not stored in the graph:

- **They need what the graph does not hold.** Both need the response matrix, and the graph stores only a reference to the response file and its SHA-256. Fitting a BLIM is statistical estimation, not a query.
- **They can be computed again at any time.** The graph exports a structure, the platform computes the fit, and the run records the hash of every input, so it is clear what the result was computed on.
- **The roles stay separate.** The graph stores structures and their provenance and compares structures with each other: CQ2, CQ3 and `ksgraph/compare.py`, computed by queries when asked. The platform does everything that needs response data: deriving structures, fit and assessment.

The cost: "which source's structure explains the 2026 responses best" (approach C in the README) takes two steps, export from the graph and then the platform, instead of one query. If that is needed later, fit results can be added as statements about a structure, with their own provenance.

The platform's demo runs (`examples/platform/`) are in the graph as `data/chain-sim/` and `data/pisa/`, generated the same way as `data/tatsuoka-1992/`.

## 2026-12-12: Q-matrix packages enter the graph through `ksgraph.qmatrix_package`

Packages v0.1 prepared in `ingest/` are the handoff format for expert and LLM Q-matrices. [`ksgraph/qmatrix_package.py`](../ksgraph/qmatrix_package.py) is the receiving side. Its first data, `data/tatsuoka-1992/`, is the first real data in the store: a published expert Q-matrix for fraction addition and a GPT-6 Sol matrix for the same items.

- **One definition of a valid package.** Packages are checked with the validator of their contract (`ingest/contracts/qmatrix_v0_1/proveri.py`), not with a second copy of its rules. The graph's own rules (`checks.py`) run after that, on the new graphs together with the store, and if either fails nothing is written.
- **One self-contained file per structure,** as for platform runs. A file holds the test with its items, the competency scheme, the Q-matrix and its provenance. Packages for the same test therefore write the same test and scheme graphs, and the existing rule that the same IRI must mean the same thing in every graph rejects a package whose item texts or competency labels contradict what the store already says.
- **The package's own block is not written.** `package` records when and by which program the package was prepared. That describes the handoff, not the structure, and it changes every time a package is prepared, so the generated TriG would no longer be reproducible. The header of each file names the package it came from.
- **`--lang` is required.** Package v0.1 does not say which language its texts are in, and nothing is guessed. The language applies to every text of the package: item texts, competency labels and definitions, the plan, input descriptions and rationales. Item texts that are only expressions (`2/5 + 12/8 = ?`) get the tag as well.
- **Where package fields go.** Item and competency texts go to the test and scheme graphs, because they describe the item or competency itself. Source labels (`1`, `A1`) go to the Q-matrix's content graph, because another source may label the same item differently.
- **Generated data is committed** and regenerated by the tests byte for byte. `.gitattributes` keeps `data/**/*.trig` at LF in every clone, whatever `core.autocrlf` says.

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
- **Fit results stay outside the graph.** `kst.validate` and `pks.blim` produce numbers about a structure and data, not a structure. See the decision of 2026-12-13.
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
