# ksgraph

Python package with the code the knowledge graph tools share. The command-line tools in [`tools/`](../tools/) are thin wrappers around it.

| Module | What |
|---|---|
| `store.py` | the files that make up the store: expands [`store.toml`](../store.toml), parses each RDF file into named graphs and loads everything into one rdflib `Dataset`, without touching Virtuoso |
| `checks.py` | rules of the data model that a SPARQL store does not enforce; the table is in [ontology/README.md](../ontology/README.md#named-graphs) |
| `iris.py` | the IRI patterns of the data model (`iris.item("T1", "z1")`, `iris.structure(id)`, …) and validation of local ids; the placeholder base `https://example.org/` appears only here |
| `provenance.py` | `Structure` + `Provenance` → the metadata graph `meta:{id}`; `Provenance.from_package` reads the `provenance` block of a Q-matrix package v0.1 |
| `trig.py` | writes named graphs as TriG that is byte-for-byte the same when regenerated, replacing a file only once it is complete |

Errors in the manifest or in an RDF file raise `StoreFileError`, whose message names the file. The tools print that message and exit with code 1. Incomplete or ambiguous provenance raises `ProvenanceError`, and an id that cannot be part of an IRI raises `IdError`.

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

The tests need neither Docker nor Virtuoso. Among them: every rule of `checks.py` is shown to fire on a small valid store changed in one place, four metadata graphs of `examples/model-example.trig` are rebuilt from code and compared with the hand-written ones, and TriG output is compared across processes with different hash seeds.
