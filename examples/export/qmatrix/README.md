# Verify the Tatsuoka expert Q-matrix export

The check reads the published expert matrix from Virtuoso using the project's
existing exporter. It compares it with the original expert CSV and the item
and attribute mappings in the source metadata. For example, source item
`2` has the graph id `item-02`. The exported attribute ids are `A1`–`A9`.
Both checks require the same row and column order and exact cell equality.

| Verification | Package | Checked inside the package | Result |
|---|---|---|---|
| R 4.6.2 | CDM 8.3-14 | `q.matrix` in the DINA model object | 19 item ids, 9 attribute ids, 171 equal cells |
| Python 3.13 | flexpydcm 0.0.1 | item names, attribute names and values in the DINA specification | 19 item ids, 9 attribute ids, 171 equal cells |

Both checks ran against the CSV exported from Virtuoso 7.2.17. Its SHA-256
was `28e65ca436509fb5fb393a9e5225589ef4146725e4f84e2b16877ea23bfc589f`.
CDM takes item responses when building its DINA object, so the R check uses
seeded simulated responses to exercise that interface. The Python check
constructs a DINA specification, which takes only the Q-matrix. The results
measure preservation of the expert Q-matrix during export and package input.
[CDM](https://cran.r-project.org/package=CDM) · [flexpydcm 0.0.1](https://pypi.org/project/flexpydcm/0.0.1/)

Run the commands from the repository root with a populated Virtuoso store,
the project Python requirements, Python 3.12+ for flexpydcm and R with
`Rscript` on your path. The [Virtuoso setup](../../../infra/README.md) describes
how to populate a fresh local store. The exporter reads `KG_ENDPOINT` or the
settings in `infra/.env`.

```sh
python -m pip install flexpydcm==0.0.1
Rscript -e 'install.packages("CDM", repos="https://cran.r-project.org")'

python tools/export.py tatsuoka-1992-q-table2-items01-19 --store --out .venv/qmatrix-export-check/expert-from-virtuoso.csv
python examples/export/qmatrix/verify_python.py .venv/qmatrix-export-check/expert-from-virtuoso.csv .venv/qmatrix-export-check/expert-source-reference.csv
Rscript examples/export/qmatrix/verify_r.R .venv/qmatrix-export-check/expert-from-virtuoso.csv .venv/qmatrix-export-check/expert-source-reference.csv
```

The Python script writes the reference CSV from the original expert data after
applying the documented id mapping. The R script takes both CSV files as
arguments and compares the reference with the matrix returned by CDM.
