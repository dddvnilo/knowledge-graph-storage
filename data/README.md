# Data

RDF that goes into the store, as TriG (`.trig`): each structure in its own named graph, together with its provenance. Every `.trig` file under this folder, including subfolders, is loaded by `python tools/kg.py rebuild --yes` (see [`../store.toml`](../store.toml)).

Each file is generated from its source by a command, so do not edit the files by hand: change the source and regenerate. The tests regenerate the files and compare them byte for byte.

`imported/` is different: the [HTTP API](../api/README.md#importing-a-result-from-the-kst-platform) writes there what users import from the KST platform. The header of each file names the run. These files are loaded by `rebuild` like the others, but the expected results of the queries do not include them, so `python tools/cq.py` reports their rows in CQ5 as unexpected.

## `chain-sim/` and `pisa/`: structures derived from response data

Prerequisite relations derived with IITA (DAKS `iita`, versions 1, 2 and 3) and with ITA (pks `ita`), and the knowledge space of the IITA version 2 relation (kst `kspace`), computed by the KST platform:

| Folder | Response data | Structures |
|---|---|---|
| `chain-sim/` | simulated, 200 respondents, items `a`–`d` | `pr-chain-iita-v1`, `-v2`, `-v3`, `pr-chain-ita`, `ks-chain-iita-v2` |
| `pisa/` | PISA 2003, 340 German students, 5 mathematical literacy items (DAKS data set `pisa`) | `pr-pisa-iita-v1`, `-v2`, `-v3`, `pr-pisa-ita`, `ks-pisa-iita-v2` |

The sources are the saved platform runs in [`examples/platform/`](../examples/platform/README.md), which also gives the commands that regenerate these folders. Each file holds one structure: the test with its items, the content and closure graphs, and the provenance. On the PISA data, versions 1 and 2 give the same relation (9 links in the closure) and version 3 keeps 4 of them, so CQ3 has a real pair to compare: F1 0.615, recall 0.444, SHD 5. ITA is a different method over the same responses and gives 5 links, all among the 9 of IITA version 2: F1 0.714, recall 0.556, SHD 4.

## `tatsuoka-1992/`: Q-matrices for fraction addition

Q-matrices over the same 19 items of a fraction addition test and the same nine attributes (`A1`–`A9`):

| Structure | Source |
|---|---|
| `tatsuoka-1992-q-table2-items01-19` | the expert matrix published by K. K. Tatsuoka and M. M. Tatsuoka (1992), Table 2, items 1–19 |
| `tatsuoka-1992-q-table2-items01-19-v2` | a correction of the published matrix by the project team: `A1` and `A2` in items 5 and 16, whose published values contradict the descriptions of the attributes |
| `tatsuoka-1992-q-llm-r1` | one run of GPT-6 Sol given the same items and attribute descriptions |
| `tatsuoka-1992-q-gpt-6-sol-pilot-r01` to `-r03`, `tatsuoka-1992-q-claude-sonnet-5-5-pilot-r01` to `-r03` | three runs of each model with the same prompt |

They come from the packages v0.1 in [`examples/ingest/qmatrix/tatsuoka-1992/`](../examples/ingest/qmatrix/tatsuoka-1992/README.md), which also describes the sources. Each file holds one structure with everything it needs: the test with its items and their texts, the competency scheme, the Q-matrix and its provenance. Regenerate with:

```bash
python -m ksgraph.qmatrix_package examples/ingest/qmatrix/tatsuoka-1992/generated/*-package.json \
    examples/ingest/qmatrix/tatsuoka-1992/runs/generated/*-package.json --out-dir data/tatsuoka-1992 --lang sr \
    --labels examples/ingest/qmatrix/tatsuoka-1992/labels.json
```

Agreement between the published matrix and the first run (`python tools/compare.py tatsuoka-1992-q-table2-items01-19 tatsuoka-1992-q-llm-r1`, and CQ2):

| Measure | Value |
|---|---:|
| Compared cells | 171 |
| Equal cells | 155 (accuracy 0.906) |
| 1 in the expert matrix only (under-specified by the LLM) | 10 |
| 1 in the LLM matrix only (over-specified by the LLM) | 6 |
| Items whose whole row agrees | 9 of 19 |
| Cohen's kappa | 0.805 |

These are the numbers computed when the packages were prepared. The 16 differing cells are those listed in `generated/differences.csv` next to the packages.

## `learning-commons/`: fraction-addition learning progressions

The TriG file contains seven Common Core standards, twelve direct Math Coherence
Map progressions and seven proposed mappings from the Tatsuoka competency scheme.
Use the tracked [CSV package](../examples/ingest/learning-commons/fraction-addition/README.md) to regenerate it.

```bash
python -m ksgraph.learning_commons examples/ingest/learning-commons/fraction-addition --out data/learning-commons/fraction-addition.trig
```

CQ6 reads both the Tatsuoka mappings and the original illustrative mappings.
