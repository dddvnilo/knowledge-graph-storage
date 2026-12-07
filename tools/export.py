#!/usr/bin/env python3
"""
export.py - exports one structure from the graph for R and Python packages.

  python tools/export.py STRUCTURE_ID                 from the files in store.toml (no Virtuoso)
  python tools/export.py STRUCTURE_ID --store         from Virtuoso (KG_ENDPOINT, default http://localhost:8890)
  python tools/export.py STRUCTURE_ID --out FILE      write to FILE, and its provenance to FILE-stem.provenance.ttl
  python tools/export.py STRUCTURE_ID --hash          print the KST platform's content hash instead

What is written depends on the structure:
  Q-matrix                wide CSV for CDM packages: `item,<competency>,...`, one row of 1/0 per item.
                          Unknown cells stop the export unless --unknown NA writes them as NA.
  prerequisite relation   JSON {"items", "pairs", "relation_form"}  (KST platform PrerequisiteRelation)
  knowledge space         JSON {"items", "states"}                  (KST platform KnowledgeStructure)

The provenance file is the structure's metadata graph in Turtle. See ksgraph/qmatrix.py,
ksgraph/export.py and the queries in queries/export/ and queries/cq7-qmatrix-export.rq.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from rdflib import Graph

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import kg  # noqa: E402
from ksgraph.export import (ExportError, dataset_select, export, kind, metadata_query,  # noqa: E402
                            relation_hash, sparql_json_rows, structure_hash, turtle)
from ksgraph.iris import IdError  # noqa: E402
from ksgraph.qmatrix import QMatrixError, from_graph, to_csv  # noqa: E402
from ksgraph.store import StoreFileError, load_dataset  # noqa: E402


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("structure", help="structure id, e.g. qm-expert-T1-v2 or pr-iita-T1")
    parser.add_argument("--store", action="store_true", help="read from Virtuoso instead of the files")
    parser.add_argument("--out", type=Path, help="write to this file, and the provenance next to it")
    parser.add_argument("--hash", action="store_true", help="print the KST platform's content hash")
    parser.add_argument("--unknown", choices=["error", "NA"], default="error",
                        help="Q-matrices: stop at unknown cells (default) or write them as NA")
    args = parser.parse_args(argv)

    try:
        if args.store:
            env = {**kg.read_env_file(kg.ENV_FILE), **os.environ}
            store = kg.Store(env.get("KG_ENDPOINT", "http://localhost:8890"), "dba", None)
            select = lambda query: sparql_json_rows(store.select(query))  # noqa: E731
            provenance = lambda: Graph().parse(data=store.raw_query(metadata_query(args.structure),  # noqa: E731
                                                                    "text/turtle"), format="turtle")
        else:
            ds = load_dataset()
            select = dataset_select(ds)
            provenance = lambda: ds.query(metadata_query(args.structure)).graph  # noqa: E731

        if kind(select, args.structure) == "q_matrix":
            if args.hash:
                sys.exit("Error: --hash is for prerequisite relations and knowledge spaces")
            text = to_csv(from_graph(select, args.structure), unknown=args.unknown)
        else:
            payload = export(select, args.structure)
            if args.hash:
                print(relation_hash(payload) if "pairs" in payload else structure_hash(payload))
                return
            text = json.dumps(payload, indent=2) + "\n"
    except (ExportError, QMatrixError, StoreFileError, IdError) as e:
        sys.exit(f"Error: {e}")

    if not args.out:
        sys.stdout.write(text)
        return
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text, encoding="utf-8", newline="\n")
    sidecar = args.out.with_name(args.out.stem + ".provenance.ttl")
    sidecar.write_text(turtle(provenance()), encoding="utf-8", newline="\n")
    print(f"wrote {args.out} and {sidecar}")


if __name__ == "__main__":
    main()
