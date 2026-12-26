# KST platform runs: demo data

Analyses run with the KST platform over two response files, saved as runs (`AnalysisRun.to_dict()`). They are the source of `data/chain-sim/` and `data/pisa/`, so the graph holds prerequisite relations and knowledge spaces derived from real response data.

| File | What |
|---|---|
| `data/chain.csv` | simulated responses of 200 respondents to items `a`–`d` (chain a → b → c, `d` independent); the platform's `chain_example.csv` |
| `data/pisa.csv` | the data set `pisa` of the R package DAKS: responses of 340 German students to 5 dichotomously scored items of the PISA 2003 mathematical literacy test (items `a`–`e`; their wording is not public) |
| `runs/<structure id>.run.json` | a platform run: analysis, parameters, hashes of the inputs, times, R and package versions, result |
| `fit/` | which of the PISA relations fits the responses better: the pipeline, its result and a cross-validation ([below](#which-relation-fits-the-responses-better)) |
| `runs/<structure id>.spec.json` | what the run does not know: the structure id and label, the test, and the response file or the input relation |

For each response file there are five runs: `daks.iita` with `version` 1 (minimized corrected), 2 (corrected) and 3 (original), `kst.space` over the relation of version 2, and `pks.ita`, a second method for deriving a relation. They were run in the platform's Docker image with R 4.4.2, DAKS 2.1.3, kst 0.5.4 and pks 0.8.0. `pisa.csv` was written from DAKS with `write.csv(pisa, row.names = FALSE, quote = FALSE)`.

| Run | chain | pisa |
|---|---|---|
| IITA v1 | a → b, a → c, b → c | 9 links: a → b → c, c → d, c → e (closure) |
| IITA v2 | as v1 | as v1 |
| IITA v3 | as v1 | 4 links: a → d, a → e, b → d, b → e |
| knowledge space of v2 | 8 states | 7 states |
| ITA | as IITA v1 (threshold L = 3) | 5 links: a → d, a → e, b → d, b → e, c → e (L = 15) |

ITA accepts a → b when at most L respondents solved b without solving a, and chooses L itself. Unlike IITA, it does not model careless errors and lucky guesses.

The response files' bytes are fixed (`.gitattributes`), because every run records their SHA-256 and the conversion checks it.

## Into the graph

```bash
python -m ksgraph.platform_run examples/platform/runs/*-chain-*.run.json --out-dir data/chain-sim
python -m ksgraph.platform_run examples/platform/runs/*-pisa-*.run.json --out-dir data/pisa
```

`ksgraph/tests/test_platform_demo.py` regenerates both folders and compares them byte for byte. It also checks the round trip: what the graph exports has the content hashes the platform recorded, including the hash of the relation the platform built each knowledge space from.

## Which relation fits the responses better?

The graph compares relations with each other; how well each explains the responses is computed on the platform and not stored in the graph ([decision](../../docs/decisions.md)). [`fit/pisa.pipeline.json`](fit/pisa.pipeline.json) derives the three different PISA relations, builds the knowledge space of each and checks it in two ways. Its relations have the same content hashes as those in the graph.

| Measure | IITA v2 | IITA v3 | ITA | Better |
|---|---:|---:|---:|---|
| links / knowledge states | 9 / 7 | 4 / 14 | 5 / 12 | |
| gamma index | 0.841 | **0.954** | 0.931 | higher |
| violational coefficient (VC) | 0.040 | **0.015** | 0.021 | lower |
| discrepancy index (DI) | 0.250 | **0.053** | 0.082 | lower |
| distance agreement (DA) | 0.242 | **0.085** | 0.110 | lower |
| BLIM: AIC | **1732.8** | 1737.4 | 1739.9 | lower |
| BLIM: BIC, n = 340 | **1794.1** | 1825.5 | 1820.3 | lower |
| BLIM: log-likelihood of respondents left out | -866.5 | **-865.2** | -870.1 | higher |

- **Read directly, the responses agree most with IITA v3.** It also claims the least: its four links are among the five of ITA, and those among the nine of IITA v2. Fewer links mean fewer ways to be wrong.
- **With careless errors and lucky guesses allowed for (BLIM), the nine links of IITA v2 are enough.** Its simpler space is best by AIC and BIC and predicts respondents left out about as well as IITA v3. The price is large error rates, up to 0.37 for one item. No model is rejected (p = 0.27, 0.40 and 0.14).
- **ITA is not the best by any measure,** and in the cross-validation it is the worst in each of five repetitions.

So there is no single winner: the answer depends on whether violations are counted as they are or as errors of the respondents. This is one test with five items, and the relations were derived from the same responses they are checked on.

BIC is recomputed as `-2 logL + parameters * ln(340)`. The value in the result file is lower, because `pks` counts the 23 different response patterns instead of the 340 respondents. The order of the relations changes only between IITA v3 and ITA.

```bash
docker compose build web          # in the repository root, once
docker run --rm -v "$PWD:/repo" -v "$PWD/platform:/app" knowledge-graph-web python -m ksplatform run \
    /repo/examples/platform/fit/pisa.pipeline.json \
    --data responses=/repo/examples/platform/data/pisa.csv --out /repo/examples/platform/fit/pisa.result.json
docker run --rm -v "$PWD/examples/platform:/x" knowledge-graph-web \
    Rscript /x/fit/cross_validation.R /x/fit/pisa.result.json /x/data/pisa.csv
```

## Running them again

From the repository root, in the platform's image (`tools/platform_run.py`; on Windows run `docker` from Git Bash with `MSYS_NO_PATHCONV=1` and `$(pwd -W)` in place of `$PWD`):

```bash
docker compose -f platform/docker-compose.yml build app
docker compose -f platform/docker-compose.yml run --rm --no-deps -v "$PWD:/repo" -w /repo app \
    python3 tools/platform_run.py daks.iita --responses examples/platform/data/pisa.csv \
        --param version=2 --out examples/platform/runs/pr-pisa-iita-v2.run.json
```

`kst.space` takes the relation as JSON: `python tools/export.py pr-pisa-iita-v2 --out relation.json` gives the relation from the graph, with the same content hash as the IITA run's result. Here the IITA result was passed directly, before the relation was in the graph. A new run has new times, so its TriG changes too.

`pks.ita` is not in the copy in `platform/`, only in the platform's own repository, [andro02/kst-platform](https://github.com/andro02/kst-platform). Its runs were made with an image built from commit `c6c856f`:

```bash
git clone https://github.com/andro02/kst-platform ../kst-platform
docker build -t kst-platform ../kst-platform
docker run --rm -v "$PWD:/repo" -w /repo kst-platform \
    python tools/platform_run.py pks.ita --responses examples/platform/data/pisa.csv \
        --out examples/platform/runs/pr-pisa-ita.run.json
```
