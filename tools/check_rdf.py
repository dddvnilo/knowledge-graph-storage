#!/usr/bin/env python3
"""
check_rdf.py - checks the RDF files listed in store.toml against rules of the data model
that a SPARQL store does not enforce. Works on the files, no store needed.

  python tools/check_rdf.py [--manifest FILE]

Checks (described in ksgraph/checks.py and ontology/README.md):
  closure, scope, metadata, members, cells, revisions, shared

Exit code 0 if all checks pass, 1 otherwise.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ksgraph.checks import check  # noqa: E402
from ksgraph.store import MANIFEST, StoreFileError, load_dataset  # noqa: E402


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--manifest", default=str(MANIFEST))
    args = parser.parse_args(argv)
    try:
        errors = check(load_dataset(Path(args.manifest)))
    except StoreFileError as e:
        sys.exit(str(e))
    for e in errors:
        print(f"FAIL  {e}")
    if errors:
        sys.exit(1)
    print("check_rdf passed")


if __name__ == "__main__":
    main()
