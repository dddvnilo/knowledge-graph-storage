"""Start the HTTP API:

  python -m api                 over Virtuoso (--endpoint, or KG_ENDPOINT, default http://localhost:8890)
  python -m api --files         over the files in store.toml: no Docker or Virtuoso needed

Options can also be set in the environment, for running in a container: KG_ENDPOINT,
KG_API_HOST, KG_API_PORT and KG_API_ORIGINS (comma-separated web origins, default every origin).
"""

from __future__ import annotations

import argparse
import os
import sys

import uvicorn

from ksgraph.reader import FileReader, VirtuosoReader
from ksgraph.store import StoreFileError, load_dataset

from .app import create_app


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m api", description="HTTP API of the knowledge graph, read-only.")
    parser.add_argument("--files", action="store_true", help="read the files in store.toml instead of Virtuoso")
    parser.add_argument("--endpoint", default=os.environ.get("KG_ENDPOINT", "http://localhost:8890"))
    parser.add_argument("--host", default=os.environ.get("KG_API_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("KG_API_PORT", "8001")))
    args = parser.parse_args(argv)
    origins = [o.strip() for o in os.environ.get("KG_API_ORIGINS", "").split(",") if o.strip()]

    if args.files:
        try:
            reader, source = FileReader(load_dataset()), "files"
        except StoreFileError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
    else:
        reader, source = VirtuosoReader(args.endpoint), "virtuoso"
    print(f"API over {source}: http://{args.host}:{args.port}/api/structures, documentation at /docs")
    uvicorn.run(create_app(reader, source=source, origins=origins), host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
