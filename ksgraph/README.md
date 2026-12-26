# ksgraph

Python package with the code the knowledge graph tools share. The command-line tools in [`tools/`](../tools/) are thin wrappers around it.

| Module | What |
|---|---|
| `store.py` | the files that make up the store: expands [`store.toml`](../store.toml), parses each RDF file into named graphs and loads everything into one rdflib `Dataset`, without touching Virtuoso |
| `checks.py` | rules of the data model that a SPARQL store does not enforce; the table is in [ontology/README.md](../ontology/README.md#named-graphs) |
| `iris.py` | the IRI patterns of the data model (`iris.item("T1", "z1")`, `iris.structure(id)`, …) and validation of local ids; the placeholder base `https://example.org/` appears only here |
| `provenance.py` | `Structure` + `Provenance` → the metadata graph `meta:{id}`; `Provenance.from_package` reads the `provenance` block of a Q-matrix package v0.1 |
| `content.py` | content graphs: a test with its items (and their texts), a competency scheme (labels, definitions), a Q-matrix (with unknown cells, notes and source labels), a prerequisite relation with its closure graph, a knowledge space with its states |
| `qmatrix.py` | one shape for Q-matrices, made from a package v0.1 (`from_package`), from the graph (`from_graph`, with the CQ7 query) or from CSV; `to_csv` writes the wide CSV CDM packages read |
| `qmatrix_package.py` | converts Q-matrix packages v0.1 (from `ingest/`) into TriG: checks each package with its contract's validator and the new graphs together with the store, then writes one file per structure |
| `learning_commons.py` | converts the [Learning Commons CSV package](../examples/ingest/learning-commons/fraction-addition/README.md) into a checked TriG bundle with a competency scheme, learning progressions and mappings |
| `trig.py` | writes named graphs as TriG that is byte-for-byte the same when regenerated, replacing a file only once it is complete |
| `platform_run.py` | converts runs of the KST platform (`AnalysisRun.to_dict()` as JSON, plus a spec file) into TriG |
| `platform_import.py` | imports a step of a run straight from the KST platform's API: finds its inputs in the graph by hash, converts it with `platform_run.py`, and writes it to `data/imported/` and to the running store |
| `export.py` | exports a prerequisite relation or knowledge space in the form the KST platform reads, from the files or from Virtuoso, with the platform's content hash |
| `reader.py` | the graph in the files or in Virtuoso behind one interface: rows of a query, one named graph, and for imports adding and dropping a graph |
| `catalog.py` | what is in the graph as plain dicts: structures with provenance, their content, lineage, comparison and counterparts in other schemes; the [HTTP API](../api/README.md) adds URLs to it |
| `compare.py` | measures for comparing two structures of one kind (prerequisite relations in closure, Hasse or lenient mode; Q-matrices; knowledge spaces), Fleiss' kappa, and a source × source matrix of any measure; definitions in the module docstring |

Errors in the manifest or in an RDF file raise `StoreFileError`, whose message names the file. The tools print that message and exit with code 1. Incomplete or ambiguous provenance raises `ProvenanceError`, a structure its type does not allow `ContentError`, a run that cannot be converted `RunError`, a Q-matrix package that is not valid or cannot be written `PackageError`, a structure that cannot be exported `ExportError`, a matrix that is not a Q-matrix `QMatrixError`, two structures that cannot be compared as they are `CompareError`, and an id that cannot be part of an IRI `IdError`.

## Comparing structures

The measures work on plain Python values, so they do not depend on where the structures come from: links `(a, b)` ("a is a prerequisite of b") with the list of nodes, Q-matrix cells `{(item, competency): 1 | 0 | None}`, or knowledge states as sets of items.

```python
from ksgraph.compare import cells_of, compare_qmatrices, compare_relations, relation_from_graph
from ksgraph.export import dataset_select
from ksgraph.qmatrix import from_graph
from ksgraph.store import load_dataset

select = dataset_select(load_dataset())
nodes, query = relation_from_graph(select, "pr-query-T1")       # the links as the source states them
_, iita = relation_from_graph(select, "pr-iita-T1")
compare_relations(query, iita, nodes).f1                         # 0.889 (closure mode)
compare_relations(query, iita, nodes, mode="lenient").as_dict()

expert, llm = (cells_of(from_graph(select, s)) for s in ("qm-expert-T1-v2", "qm-llm-T1-r1"))
compare_qmatrices(expert, llm).kappa                             # 0.824, as CQ2
```

From the command line, from the files or from Virtuoso (`--store`):

```bash
python tools/compare.py pr-query-T1 pr-iita-T1 pr-transformer-T1                 # each against the first
python tools/compare.py pr-query-T1 pr-iita-T1 pr-transformer-T1 --mode lenient
python tools/compare.py qm-expert-T1-v2 qm-llm-T1-r1 qm-llm-T1-r2 --pairwise kappa  # source x source
python tools/compare.py qm-llm-T1-r1 qm-llm-T1-r2 --fleiss
```

Add `--csv` for CSV output. Undefined rates (denominator 0) are left empty.

## Q-matrices

Everything that uses a Q-matrix works on `QMatrix` (structure, test and scheme ids, item and competency ids, cells 1 / 0 / `None`), so it does not depend on where the matrix came from:

```python
from ksgraph.export import dataset_select
from ksgraph.qmatrix import from_graph, from_package, to_csv
from ksgraph.store import load_dataset

qm = from_graph(dataset_select(load_dataset()), "qm-expert-T1-v2")   # or from_package(package)
print(to_csv(qm))                                                     # item,add,expand,reduce ...
```

The other direction is `content.q_matrix_graph` (cells, notes from `qmatrix.package_notes`, labels from `qmatrix.package_source_labels`) together with `provenance.meta_graph` (`Provenance.from_package`). The tests turn two packages v0.1 into graphs that are identical to the hand-written Q-matrices of `examples/model-example.trig`, and read the same matrices back from the graph.

`qmatrix_package.py` does this for whole packages, with the test and the competency scheme they refer to:

```bash
python -m ksgraph.qmatrix_package PACKAGE.json [PACKAGE.json ...] --out-dir data/<dataset> --lang sr
```

Each package is first checked with the validator of its contract (`ingest/contracts/qmatrix_v0_1/proveri.py`). The new graphs are then checked together with everything in `store.toml`. Only when both pass are the files `<structure id>.trig` written. Package v0.1 has no language, so `--lang` is required. It has no names either; `--labels` takes a JSON file with names of structures, tests and schemes by id. From a package:

| Package | Graph |
|---|---|
| item `text` / `label` | `ks:text` / an `rdfs:label` in that language, in the test graph (the item's id stays its plain `rdfs:label`) |
| competency `label` / `text` | `skos:prefLabel` / `skos:definition`, in the scheme graph |
| `source_label` of items and competencies | `ks:sourceLabel`, in the content graph, because it belongs to the source |
| `structure`, `provenance` | the metadata graph |
| `package` (when and by which program the package was prepared) | nothing; the header of the TriG file names the package |

`data/tatsuoka-1992/` is generated this way ([data/README.md](../data/README.md)).

From the command line: `python tools/export.py qm-expert-T1-v2 --out qm.csv` writes the CSV and `qm.provenance.ttl`. Unknown cells stop the export; `--unknown NA` writes them as `NA`.

## KST platform runs

A run file `<name>.run.json` is what `tools/platform_run.py` saves after running a platform analysis. Next to it, `<name>.spec.json` says what the run does not know:

```json
{
  "lang": "en",
  "structure": {"id": "pr-chain-iita-v2", "label": "IITA, corrected (DAKS iita, v = 2), simulated chain"},
  "test": {"id": "chain-sim", "label": "Simulated test: chain a → b → c, item d independent"},
  "responses": {"id": "responses-chain-sim", "file": "examples/platform/data/chain.csv", "label": "..."}
}
```

An analysis of a relation (`kst.space`) has `"relation": "<structure id>"` instead of `"responses"`. Then

```bash
python -m ksgraph.platform_run path/to/*.run.json --out-dir DIR
```

writes `DIR/<structure id>.trig` for every run. Before writing, it checks that the response file still has the hash the run recorded and the run's items as columns, that an input relation is in the graph with the hash the run recorded, and that the new graphs follow the rules of `checks.py` together with everything in `store.toml`. If anything fails, no file is written. Supported analyses: `daks.iita`, `kst.space`.

To give a structure from the graph to the platform: `python tools/export.py <structure id> --out relation.json` (add `--store` to read from Virtuoso, `--hash` for the content hash).

`data/chain-sim/` and `data/pisa/` are generated this way from the platform's demo runs in `examples/platform/` ([examples/platform/README.md](../examples/platform/README.md)).

## Example

```python
from pathlib import Path

from ksgraph.provenance import Agent, Input, Plan, Provenance, Structure, meta_graph
from ksgraph.trig import write_trig

structure = Structure("pr-iita-T1", "prerequisite_relation", test_id="T1")
provenance = Provenance(
    "data_driven", (Agent("daks", "software", "R package DAKS", "2.1.3"),),
    plan=Plan("daks-iita", "DAKS iita(): inductive item tree analysis"),
    parameters={"version": 2},
    inputs=(Input("responses-T1-2026", "Responses to T1, 2026", location="podaci/T1/odgovori-2026.csv",
                  response_dataset=True),),
    generated_at="2026-11-01T11:00:00Z", lang="en")
write_trig(Path("pr-iita-T1.trig"), [meta_graph(structure, provenance)])
```

## Tests

From the repository root:

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt     # Windows: .venv\Scripts\pip
.venv/bin/python -m pytest                    # Windows: .venv\Scripts\python
```

The tests need neither Docker nor Virtuoso. Among them: every rule of `checks.py` is shown to fire on a small valid store changed in one place, four metadata graphs of `examples/model-example.trig` are rebuilt from code and compared with the hand-written ones, TriG output is compared across processes with different hash seeds, hand-written platform runs go through the graph and come back with the hashes the platform recorded, the platform's demo runs regenerate `data/chain-sim/` and `data/pisa/` byte for byte and their structures come back from the graph with the hashes the runs recorded, packages v0.1 become exactly the hand-written Q-matrix graphs and read back unchanged, `test_platform_contract.py` checks the platform code (imported from `platform/core`) for the fields and hashes the conversion relies on, the comparison measures are checked against the hand-computed answers of CQ2, the files in `data/` are regenerated from their packages and compared byte for byte, the published expert and GPT-6 Sol Q-matrices give the agreement and the 16 differences recorded when their packages were prepared, and `test_cq_offline.py` runs every CQ query in `queries/` with rdflib and compares it with the expected results that `tools/cq.py` uses on Virtuoso.
