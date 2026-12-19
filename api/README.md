# HTTP API of the knowledge graph

Read access to the graph for the web interface and for other services, as JSON. A client needs neither SPARQL nor the ontology: structures, tests, items and competencies are named by their ids.

## Start it

From the repository root, with Python 3.11+:

```bash
pip install -r api/requirements.txt
python -m api --files      # reads the files in store.toml; no Docker or Virtuoso needed
python -m api              # reads Virtuoso, filled by `python tools/kg.py rebuild --yes`
```

The API is at `http://127.0.0.1:8001/api/`, and `http://127.0.0.1:8001/docs` lists every endpoint and lets you try it. Both ways give the same answers.

| Environment variable | Meaning | Default |
|---|---|---|
| `KG_ENDPOINT` | base URL of Virtuoso | `http://localhost:8890` |
| `KG_API_HOST`, `KG_API_PORT` | where the API listens | `127.0.0.1`, `8001` |
| `KG_API_ORIGINS` | web origins whose pages may call it, comma-separated | every origin |

## Endpoints

| Endpoint | What | Question |
|---|---|---|
| `GET /api/health` | whether the graph can be read, and from where | |
| `GET /api/structures?kind=&test=&scheme=` | structures with who made them, how and when; every filter is optional | CQ1 |
| `GET /api/structures/{id}` | one structure with its full provenance and content hash | CQ1 |
| `GET /api/structures/{id}/content` | what the structure says, to show it | |
| `GET /api/structures/{id}/lineage` | everything it derives from, as nodes and edges | CQ4 |
| `GET /api/structures/{id}/export` | download for R and Python packages; `?unknown=NA` for a Q-matrix with unknown cells | CQ7 |
| `GET /api/structures/{id}/provenance` | its provenance as a Turtle file | CQ7 |
| `GET /api/compare?reference=&candidate=&candidate=&mode=` | measures and differences of each candidate against the reference | CQ2, CQ3 |
| `GET /api/response-datasets?sha256=` | response datasets and the structures derived from them | CQ5 |
| `GET /api/tests`, `/api/tests/{id}` | tests; one test with the texts of its items | |
| `GET /api/schemes`, `/api/schemes/{id}` | competency schemes; one scheme with its competencies | |
| `GET /api/schemes/{id}/counterparts` | its competencies in other schemes, e.g. Learning Commons, and how they are linked there | CQ6 |

Kinds of structure are `q_matrix`, `prerequisite_relation`, `knowledge_space`, `learning_progression` and `competency_mapping`.

An error is `{"error": "..."}` with status 400 (the request makes no sense, e.g. structures over different tests are compared), 404 (no such id) or 503 (Virtuoso does not answer).

## What the content looks like

| Kind | Keys besides `id` and `kind` |
|---|---|
| `q_matrix` | `items`, `competencies`, `cells`: one row per item with 1, 0 or `null` for unknown |
| `prerequisite_relation` | `level` (`item` or `competency`), `nodes`, `pairs` as the source states them, `direct`: only the direct links, which is what to draw |
| `knowledge_space` | `items`, `states`: one 0/1 row per state |
| `learning_progression` | `competencies`, `links`: `{from, relation, to}` |
| `competency_mapping` | `links`: `{competency, match, counterpart, status, rationale}` |

A pair `[a, b]` means *a is a prerequisite of b*, as in the KST platform.

## Example: two structures from the same responses

```bash
curl "http://127.0.0.1:8001/api/compare?reference=pr-pisa-iita-v1&candidate=pr-pisa-iita-v3"
```

```json
{
  "reference": "pr-pisa-iita-v1",
  "kind": "prerequisite_relation",
  "mode": "closure",
  "results": [{
    "candidate": "pr-pisa-iita-v3",
    "measures": {"tp": 4, "fp": 0, "fn": 5, "precision": 1.0, "recall": 0.444, "f1": 0.615, "shd": 5},
    "differences": {
      "only_reference": [["a", "b"], ["a", "c"], ["b", "c"], ["c", "d"], ["c", "e"]],
      "only_candidate": []
    }
  }]
}
```

(Some measures are left out and numbers are rounded here.) For Q-matrices, `differences` has `cells` instead: `{item, competency, reference, candidate}`. The measures are defined in [`ksgraph/compare.py`](../ksgraph/compare.py).

## With the KST platform

- **The same data is recognised by its hash.** `content_hash` of a relation or knowledge space, and `sha256` of a response dataset, are the hashes the platform records as `content_hash` for the same data. `GET /api/response-datasets?sha256=<content_hash>` finds what the graph already knows about an uploaded response file.
- **A relation or knowledge space goes to the platform unchanged.** The file from `/api/structures/{id}/export` can be uploaded to the platform's `POST /api/datasets` as it is.
- The response files must keep their bytes: a CSV whose line endings Git changed on Windows has another hash.

The API only reads. New structures still enter the graph with the tools in [`ingest/`](../ingest/README.md) and [`ksgraph/`](../ksgraph/README.md).

## Code and tests

`api/app.py` holds only addresses and status codes. The answers come from [`ksgraph/catalog.py`](../ksgraph/catalog.py), which reads the graph through [`ksgraph/reader.py`](../ksgraph/reader.py).

```bash
python -m pytest api/tests ksgraph/tests/test_catalog.py
```

Set `KG_TEST_ENDPOINT=http://localhost:8890` to also check that a loaded Virtuoso gives the same answer as the files at every address.
