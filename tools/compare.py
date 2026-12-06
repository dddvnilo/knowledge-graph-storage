#!/usr/bin/env python3
"""
compare.py - compares structures in the graph (measures: ksgraph/compare.py).

  python tools/compare.py REFERENCE CANDIDATE [CANDIDATE ...]      each candidate against the reference
  python tools/compare.py A B C --pairwise f1                      source x source matrix of one measure
  python tools/compare.py A B C --fleiss                           Fleiss' kappa of several Q-matrices

Options:
  --mode closure|hasse|lenient   how prerequisite relations are compared (default: closure)
  --store                        read from Virtuoso (KG_ENDPOINT) instead of the files in store.toml
  --csv                          print CSV instead of a table

All structures must be of one kind (Q-matrices, prerequisite relations or knowledge spaces)
and cover the same items or competencies. Undefined rates (denominator 0) are left empty.
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import kg  # noqa: E402
from ksgraph.compare import (MODES, CompareError, cells_of, compare_qmatrices,  # noqa: E402
                             compare_relations, compare_spaces, fleiss_kappa, pairwise, relation_from_graph)
from ksgraph.export import ExportError, dataset_select, kind, space_payload, sparql_json_rows  # noqa: E402
from ksgraph.iris import IdError  # noqa: E402
from ksgraph.store import StoreFileError, load_dataset  # noqa: E402

KINDS = ("q_matrix", "prerequisite_relation", "knowledge_space")


def load(select, structure_id: str, what: str):
    if what == "prerequisite_relation":
        return relation_from_graph(select, structure_id)
    if what == "knowledge_space":
        payload = space_payload(select, structure_id)
        return [{i for i, v in zip(payload["items"], row) if v} for row in payload["states"]]
    from ksgraph.qmatrix import QMatrixError, from_graph       # needs the Q-matrix shape (ksgraph/qmatrix.py)
    try:
        return cells_of(from_graph(select, structure_id))
    except QMatrixError as e:
        raise CompareError(str(e)) from e


def measure(what: str, reference, candidate, mode: str):
    if what == "q_matrix":
        return compare_qmatrices(reference, candidate)
    if what == "knowledge_space":
        return compare_spaces(reference, candidate)
    (ref_nodes, ref_links), (cand_nodes, cand_links) = reference, candidate
    if ref_nodes != cand_nodes:
        raise CompareError("the relations cover different items or competencies; map them first")
    return compare_relations(ref_links, cand_links, ref_nodes, mode)


def text(value) -> str:
    if value is None:
        return ""
    return f"{value:.4f}" if isinstance(value, float) else str(value)


def show(header: list[str], rows: list[list], as_csv: bool) -> None:
    rows = [[text(v) for v in row] for row in rows]
    if as_csv:
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)
        return
    widths = [max(len(str(c)) for c in column) for column in zip(header, *rows)]
    for row in [header, *rows]:
        print("  ".join(str(c).ljust(w) for c, w in zip(row, widths)).rstrip())


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("structures", nargs="+", help="structure ids; the first is the reference")
    parser.add_argument("--mode", choices=MODES, default="closure")
    parser.add_argument("--pairwise", metavar="MEASURE", help="print a source x source matrix of MEASURE")
    parser.add_argument("--fleiss", action="store_true", help="Fleiss' kappa of all given Q-matrices")
    parser.add_argument("--store", action="store_true")
    parser.add_argument("--csv", action="store_true")
    args = parser.parse_args(argv)
    if len(args.structures) < 2:
        parser.error("give at least two structures")

    try:
        if args.store:
            env = {**kg.read_env_file(kg.ENV_FILE), **os.environ}
            store = kg.Store(env.get("KG_ENDPOINT", "http://localhost:8890"), "dba", None)
            select = lambda query: sparql_json_rows(store.select(query))  # noqa: E731
        else:
            select = dataset_select(load_dataset())
        kinds = {s: kind(select, s) for s in args.structures}
        what = kinds[args.structures[0]]
        if what not in KINDS or set(kinds.values()) != {what}:
            raise CompareError("give structures of one kind: Q-matrices, prerequisite relations or knowledge "
                               "spaces; got " + ", ".join(f"{s} ({k})" for s, k in kinds.items()))
        loaded = {s: load(select, s, what) for s in args.structures}

        if args.fleiss:
            if what != "q_matrix":
                raise CompareError("Fleiss' kappa is for Q-matrices")
            print(text(fleiss_kappa(list(loaded.values()))))
        elif args.pairwise:
            matrix = pairwise(loaded, lambda a, b: measure(what, a, b, args.mode).as_dict())
            if args.pairwise not in next(iter(matrix.values())):
                raise CompareError(f"unknown measure {args.pairwise!r}; "
                                   f"known: {', '.join(next(iter(matrix.values())))}")
            show([args.pairwise, *args.structures],
                 [[a, *(None if a == b else matrix[(a, b)][args.pairwise] for b in args.structures)]
                  for a in args.structures], args.csv)
        else:
            reference, *candidates = args.structures
            results = [measure(what, loaded[reference], loaded[c], args.mode).as_dict() for c in candidates]
            columns = [k for k in results[0] if k != "mode"]
            title = f"reference: {reference} ({what.replace('_', ' ')}"
            title += f", mode {args.mode})" if what == "prerequisite_relation" else ")"
            if not args.csv:
                print(title)
            show(["candidate", *columns], [[c, *(r[k] for k in columns)] for c, r in zip(candidates, results)],
                 args.csv)
    except (CompareError, ExportError, StoreFileError, IdError) as e:
        sys.exit(f"Error: {e}")


if __name__ == "__main__":
    main()
