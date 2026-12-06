#!/usr/bin/env python3
"""
export.py - exports one structure in the form the KST platform reads, as JSON.

  python tools/export.py STRUCTURE_ID                 from the files in store.toml (no Virtuoso)
  python tools/export.py STRUCTURE_ID --store         from Virtuoso (KG_ENDPOINT, default http://localhost:8890)
  python tools/export.py STRUCTURE_ID --out FILE      write the JSON to a file
  python tools/export.py STRUCTURE_ID --hash          print the platform's content hash instead

A prerequisite relation becomes {"items", "pairs", "relation_form"} (ksplatform
PrerequisiteRelation), a knowledge space {"items", "states"} (ksplatform KnowledgeStructure).
The queries are in queries/export/; see ksgraph/export.py.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import kg  # noqa: E402
from ksgraph.export import (ExportError, dataset_select, export, relation_hash,  # noqa: E402
                            sparql_json_rows, structure_hash)
from ksgraph.iris import IdError  # noqa: E402
from ksgraph.store import StoreFileError, load_dataset  # noqa: E402


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("structure", help="structure id, e.g. pr-iita-T1")
    parser.add_argument("--store", action="store_true", help="read from Virtuoso instead of the files")
    parser.add_argument("--out", type=Path, help="write the JSON to this file")
    parser.add_argument("--hash", action="store_true", help="print the platform's content hash")
    args = parser.parse_args(argv)

    try:
        if args.store:
            env = {**kg.read_env_file(kg.ENV_FILE), **os.environ}
            store = kg.Store(env.get("KG_ENDPOINT", "http://localhost:8890"), "dba", None)
            select = lambda query: sparql_json_rows(store.select(query))  # noqa: E731
        else:
            select = dataset_select(load_dataset())
        payload = export(select, args.structure)
    except (ExportError, StoreFileError, IdError) as e:
        sys.exit(f"Error: {e}")

    if args.hash:
        print(relation_hash(payload) if "pairs" in payload else structure_hash(payload))
        return
    text = json.dumps(payload, indent=2) + "\n"
    if args.out:
        args.out.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {args.out}")
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
