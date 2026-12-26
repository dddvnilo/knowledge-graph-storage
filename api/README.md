# HTTP API of the knowledge graph

The graph for the web interface and for other services, as JSON: reading everything in it, and importing results from the KST platform. A client needs neither SPARQL nor the ontology: structures, tests, items and competencies are named by their ids.

## Start it

With the KST platform and Virtuoso, everything connected: `docker compose up` in the repository root ([README](../README.md#run-the-whole-system)). The API alone:

From the repository root, with Python 3.11+:

```bash
pip install -r api/requirements.txt
python -m api --files      # reads the files in store.toml; no Docker or Virtuoso needed
python -m api              # reads Virtuoso, filled by `python tools/kg.py rebuild --yes`
python -m api --platform http://localhost:8000      # also imports results from the KST platform
```

The API is at `http://127.0.0.1:8001/api/`, and `http://127.0.0.1:8001/docs` lists every endpoint and lets you try it. Both ways give the same answers.

| Environment variable | Meaning | Default |
|---|---|---|
| `KG_ENDPOINT` | base URL of Virtuoso | `http://localhost:8890` |
| `KG_API_HOST`, `KG_API_PORT` | where the API listens | `127.0.0.1`, `8001` |
| `KG_API_ORIGINS` | web origins whose pages may call it, comma-separated | every page may read, none may import |
| `KG_PLATFORM_URL` | base URL of the KST platform; without it the API only reads | |
| `KG_PLATFORM_TOKEN` | the platform's service key, needed to import ([below](#importing-a-result-from-the-kst-platform)); can also be in `infra/.env` | |
| `KG_PLATFORM_PUBLIC_URL` | the platform's address as users see it, recorded in the graph; needed when it differs, as in Docker | `KG_PLATFORM_URL` |
| `KG_USER`, `KG_PASSWORD` | Virtuoso user for imports; the password can also be `DBA_PASSWORD` in `infra/.env` | `dba` |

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
| `POST /api/imports/platform-step` | import one step of a run on the KST platform | |

Kinds of structure are `q_matrix`, `prerequisite_relation`, `knowledge_space`, `learning_progression` and `competency_mapping`.

An error is `{"error": "..."}` with status 400 (the request makes no sense, e.g. structures over different tests are compared), 404 (no such id), 409 (the id is taken), 502 (the KST platform does not answer) or 503 (Virtuoso does not answer, or imports are off).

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

## Importing a result from the KST platform

The platform runs an analysis and keeps the result; the graph fetches it from there. The client sends only which step it is and what the structure should be called:

```bash
curl -X POST http://127.0.0.1:8001/api/imports/platform-step -H "Content-Type: application/json" -d '{
  "run": "3843f20a-c1ab-4ee8-881c-4714fcc1e03e",
  "step": "derive",
  "structure": {"id": "pr-pisa-iita-2", "label": "IITA, second run"}
}'
```

The answer is 201 with the new structure, the same as `GET /api/structures/{id}`. It can be compared and exported at once.

**The platform's key.** Every run and dataset on the platform belongs to someone, so the graph reads them with the key of a service account, which may read any run by its id but cannot change other people's data. Make it once in the platform's repository and put it in `infra/.env`:

```bash
docker compose run --rm web python web/manage.py service_key      # prints the key
# infra/.env:  KG_PLATFORM_TOKEN=<the key>
```

The joint [`docker-compose.yml`](../docker-compose.yml) makes this key itself, so do not run the command there: making a new key stops the old one from working. If that happens, `docker compose down` and `docker volume rm knowledge-graph_keys` make it start with a new one. The key is a password: `infra/.env` is not in Git. Without it, or with a wrong one, an import answers 502 and says so.

| Field | Meaning |
|---|---|
| `run`, `step` | id of the run on the platform (`POST /api/runs` returns it) and id of the step in its pipeline |
| `structure` | `id` (letters, digits, `.`, `_`, `-`) and optionally `label` |
| `test` | `id` and optionally `label`; needed only for responses the graph does not know yet |
| `relation` | id of the relation a knowledge space was made from; needed only when several relations in the graph are equal to it |
| `lang` | language of the labels, `en` by default |

- **What can be imported:** steps of `daks.iita`, `pks.ita` and `kst.space`. Fit and assessment stay on the platform.
- **The order matters:** import the relation before the knowledge space made from it, so that the graph can link them.
- **Everything is checked first:** the response file must have the hash the run recorded, and the new structure must follow the rules of the data model. If anything fails, nothing is kept, and `error` says why.

An imported structure is also written to `data/imported/<id>.trig`, so `tools/kg.py rebuild` loads it again. Git shows it as a new file: commit it if the group should have it. To remove a structure, delete its file and rebuild.

The API has no users or passwords. Run it where only the group can reach it, and set `KG_API_ORIGINS` to the address of the web interface.

Q-matrices, QUERY sessions and Learning Commons data still enter the graph with the tools in [`ingest/`](../ingest/README.md) and [`ksgraph/`](../ksgraph/README.md).

## Code and tests

`api/app.py` holds only addresses and status codes. The answers come from [`ksgraph/catalog.py`](../ksgraph/catalog.py), imports from [`ksgraph/platform_import.py`](../ksgraph/platform_import.py), and both use the graph through [`ksgraph/reader.py`](../ksgraph/reader.py).

```bash
python -m pytest api/tests ksgraph/tests/test_catalog.py ksgraph/tests/test_platform_import.py
```

Set `KG_TEST_ENDPOINT=http://localhost:8890` to also check that a loaded Virtuoso gives the same answer as the files at every address.
