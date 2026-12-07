"""Q-matrices in one shape, whatever their source.

`QMatrix` is the core of a Q-matrix package v0.1 (ingest/contracts/qmatrix_v0_1): item ids
(rows), competency ids (columns) and cells 1, 0 or None (unknown), with the structure, test
and competency scheme it belongs to. Code that uses Q-matrices, such as export for CDM
packages or comparisons computed outside SPARQL, works on this shape only. It is made by

  from_package(package)        a package v0.1, as prepared from expert or LLM files
  from_graph(select, id)       a Q-matrix in the graph, read with the CQ7 query
  from_csv(text, ...)          the wide CSV written by to_csv

so when packages or the graph change how they represent Q-matrices, one function follows.
The other direction, a Q-matrix into the graph, is ksgraph.content.q_matrix_graph;
`package_notes` and `package_source_labels` give it what a package says beyond the cells.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass

from . import iris
from .content import CellNote
from .export import ExportError, Select, kind, query
from .iris import KS
from .store import REPO_ROOT

CQ7 = "cq7-qmatrix-export"
VALUES = {"1": 1, "0": 0, "NA": None}


class QMatrixError(ValueError):
    """Not a Q-matrix, or not one this shape can hold."""


@dataclass(frozen=True)
class QMatrix:
    structure_id: str
    test_id: str
    scheme_id: str
    items: tuple[str, ...]
    competencies: tuple[str, ...]
    cells: tuple[tuple[int | None, ...], ...]   # one row per item, one column per competency

    def __post_init__(self) -> None:
        object.__setattr__(self, "items", tuple(self.items))
        object.__setattr__(self, "competencies", tuple(self.competencies))
        object.__setattr__(self, "cells", tuple(tuple(row) for row in self.cells))
        for what, ids in (("item", self.items), ("competency", self.competencies)):
            if not ids or len(set(ids)) != len(ids):
                raise QMatrixError(f"{self.structure_id}: {what} ids must be given, each once")
        if len(self.cells) != len(self.items) or any(len(r) != len(self.competencies) for r in self.cells):
            raise QMatrixError(f"{self.structure_id}: the matrix must have {len(self.items)} rows "
                               f"of {len(self.competencies)} cells")
        for row in self.cells:
            for v in row:
                if v not in (0, 1, None) or isinstance(v, bool):
                    raise QMatrixError(f"{self.structure_id}: cell value {v!r}; expected 1, 0 or None")

    def value(self, item: str, competency: str) -> int | None:
        return self.cells[self.items.index(item)][self.competencies.index(competency)]

    def sorted(self) -> "QMatrix":
        """The same matrix with rows and columns in id order."""
        items, comps = sorted(self.items), sorted(self.competencies)
        return QMatrix(self.structure_id, self.test_id, self.scheme_id, items, comps,
                       [[self.value(i, c) for c in comps] for i in items])

    def same_as(self, other: "QMatrix") -> bool:
        """Equal apart from the order of rows and columns."""
        return self.sorted() == other.sorted()


# --------------------------------------------------------------------------- packages v0.1

def from_package(package: dict) -> QMatrix:
    """The Q-matrix of a package v0.1 (validated with the package's own validator)."""
    try:
        s = package["structure"]
        return QMatrix(s["id"], s["test_id"], s["competency_scheme_id"],
                       [i["id"] for i in package["items"]], [c["id"] for c in package["competencies"]],
                       package["matrix"])
    except (KeyError, TypeError) as e:
        raise QMatrixError(f"not a Q-matrix package v0.1: missing {e}") from e


def package_notes(package: dict) -> dict[tuple[str, str], CellNote]:
    """`cell_annotations` of a package as notes per (item, competency); one per cell."""
    notes = {}
    for a in package.get("cell_annotations", []):
        cell = (a["item_id"], a["competency_id"])
        if cell in notes:
            raise QMatrixError(f"{package['structure']['id']}: two annotations for the cell {cell[0]} / {cell[1]}")
        notes[cell] = CellNote(a.get("confidence"), a.get("rationale"))
    return notes


def package_source_labels(package: dict) -> tuple[dict[str, str], dict[str, str]]:
    """Labels used in the source file, for items and for competencies."""
    return ({i["id"]: i["source_label"] for i in package["items"] if "source_label" in i},
            {c["id"]: c["source_label"] for c in package["competencies"] if "source_label" in c})


# --------------------------------------------------------------------------- the graph

def from_graph(select: Select, structure_id: str) -> QMatrix:
    """A Q-matrix in the graph, read with the CQ7 query (queries/cq7-qmatrix-export.rq).

    Rows and columns are in id order; the graph does not record the order of the source.
    """
    try:
        found = kind(select, structure_id)
    except ExportError as e:
        raise QMatrixError(str(e)) from e
    if found != "q_matrix":
        raise QMatrixError(f"{structure_id} is a {found.replace('_', ' ')}, not a Q-matrix")
    s, m = iris.structure(structure_id), iris.meta(structure_id)
    rows = select(f"SELECT ?test ?scheme WHERE {{ GRAPH <{m}> {{ <{s}> <{KS.forTest}> ?test ; "
                  f"<{KS.usesScheme}> ?scheme }} }}")
    if len(rows) != 1:
        raise QMatrixError(f"{structure_id}: its metadata must name one test and one scheme")
    test_id, scheme_id = iris.local_id(rows[0]["test"], "test"), iris.local_id(rows[0]["scheme"], "scheme")

    cells: dict[tuple[str, str], int | None] = {}
    for row in select(query(CQ7, structure_id, folder=REPO_ROOT / "queries")):
        item, comp = iris.parse_item(row["item"]), iris.parse_competency(row["competency"])
        if item is None or item[0] != test_id or comp is None or comp[0] != scheme_id:
            raise QMatrixError(f"{structure_id}: cell <{row['item']}> / <{row['competency']}> is not an item "
                               f"of {test_id} and a competency of {scheme_id}")
        key = (item[1], comp[1])
        if key in cells:
            raise QMatrixError(f"{structure_id}: the cell {key[0]} / {key[1]} has more than one value")
        cells[key] = VALUES[row["value"]]
    if not cells:
        raise QMatrixError(f"{structure_id}: no cells; does the content graph declare its scope?")
    items = sorted({i for i, _ in cells})
    comps = sorted({c for _, c in cells})
    return QMatrix(structure_id, test_id, scheme_id, items, comps, [[cells[(i, c)] for c in comps] for i in items])


# --------------------------------------------------------------------------- CSV for CDM packages

def to_csv(qm: QMatrix, *, unknown: str = "error") -> str:
    """Wide CSV: a header `item,<competency>,...` and one row of 1/0 per item.

    CDM packages need every cell, so an unknown cell is an error unless `unknown="NA"`,
    which writes NA (R's missing value) for the user to resolve.
    """
    if unknown not in ("error", "NA"):
        raise ValueError("unknown must be 'error' or 'NA'")
    missing = [f"{i} / {c}" for i, row in zip(qm.items, qm.cells) for c, v in zip(qm.competencies, row) if v is None]
    if missing and unknown == "error":
        raise QMatrixError(f"{qm.structure_id}: unknown cells {', '.join(missing)}; CDM packages need every "
                           f"cell (write them as NA with unknown='NA')")
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["item", *qm.competencies])
    for item, row in zip(qm.items, qm.cells):
        writer.writerow([item, *("NA" if v is None else v for v in row)])
    return out.getvalue()


def from_csv(text: str, structure_id: str, test_id: str, scheme_id: str) -> QMatrix:
    """Read back a CSV written by `to_csv`."""
    rows = [row for row in csv.reader(io.StringIO(text)) if row]
    if not rows or rows[0][0] != "item":
        raise QMatrixError("the first column must be `item`")
    try:
        cells = [[VALUES[v] for v in row[1:]] for row in rows[1:]]
    except KeyError as e:
        raise QMatrixError(f"cell value {e}; expected 1, 0 or NA") from e
    return QMatrix(structure_id, test_id, scheme_id, [row[0] for row in rows[1:]], rows[0][1:], cells)
