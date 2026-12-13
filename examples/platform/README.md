# KST platform runs: demo data

Analyses run with the KST platform over two response files, saved as runs (`AnalysisRun.to_dict()`). They are the source of `data/chain-sim/` and `data/pisa/`, so the graph holds prerequisite relations and knowledge spaces derived from real response data.

| File | What |
|---|---|
| `data/chain.csv` | simulated responses of 200 respondents to items `a`–`d` (chain a → b → c, `d` independent); the platform's `chain_example.csv` |
| `data/pisa.csv` | the data set `pisa` of the R package DAKS: responses of 340 German students to 5 dichotomously scored items of the PISA 2003 mathematical literacy test (items `a`–`e`; their wording is not public) |
| `runs/<structure id>.run.json` | a platform run: analysis, parameters, hashes of the inputs, times, R and package versions, result |
| `runs/<structure id>.spec.json` | what the run does not know: the structure id and label, the test, and the response file or the input relation |

For each response file there are four runs: `daks.iita` with `version` 1 (minimized corrected), 2 (corrected) and 3 (original), and `kst.space` over the relation of version 2. They were run in the platform's Docker image with R 4.4.2, DAKS 2.1.3 and kst 0.5.4. `pisa.csv` was written from DAKS with `write.csv(pisa, row.names = FALSE, quote = FALSE)`.

| Run | chain | pisa |
|---|---|---|
| IITA v1 | a → b, a → c, b → c | 9 links: a → b → c, c → d, c → e (closure) |
| IITA v2 | as v1 | as v1 |
| IITA v3 | as v1 | 4 links: a → d, a → e, b → d, b → e |
| knowledge space of v2 | 8 states | 7 states |

The response files' bytes are fixed (`.gitattributes`), because every run records their SHA-256 and the conversion checks it.

## Into the graph

```bash
python -m ksgraph.platform_run examples/platform/runs/*-chain-*.run.json --out-dir data/chain-sim
python -m ksgraph.platform_run examples/platform/runs/*-pisa-*.run.json --out-dir data/pisa
```

`ksgraph/tests/test_platform_demo.py` regenerates both folders and compares them byte for byte. It also checks the round trip: what the graph exports has the content hashes the platform recorded, including the hash of the relation the platform built each knowledge space from.

## Running them again

From the repository root, in the platform's image (`tools/platform_run.py`; on Windows run `docker` from Git Bash with `MSYS_NO_PATHCONV=1` and `$(pwd -W)` in place of `$PWD`):

```bash
docker compose -f platform/docker-compose.yml build app
docker compose -f platform/docker-compose.yml run --rm --no-deps -v "$PWD:/repo" -w /repo app \
    python3 tools/platform_run.py daks.iita --responses examples/platform/data/pisa.csv \
        --param version=2 --out examples/platform/runs/pr-pisa-iita-v2.run.json
```

`kst.space` takes the relation as JSON: `python tools/export.py pr-pisa-iita-v2 --out relation.json` gives the relation from the graph, with the same content hash as the IITA run's result. Here the IITA result was passed directly, before the relation was in the graph. A new run has new times, so its TriG changes too.
