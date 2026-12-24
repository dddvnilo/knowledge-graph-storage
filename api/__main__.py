"""Start the HTTP API:

  python -m api                 over Virtuoso (--endpoint, or KG_ENDPOINT, default http://localhost:8890)
  python -m api --files         over the files in store.toml: no Docker or Virtuoso needed
  python -m api --platform URL  also import results from the KST platform at URL (or KG_PLATFORM_URL)

Options can also be set in the environment, for running in a container: KG_ENDPOINT,
KG_API_HOST, KG_API_PORT, KG_PLATFORM_URL, KG_PLATFORM_TOKEN (the platform's service key,
needed to import; only from the environment or infra/.env, so that it does not show in the
list of processes), KG_PLATFORM_PUBLIC_URL (the platform's address as users see it, if it
differs) and KG_API_ORIGINS (comma-separated web origins; by default every page may read,
and none may import).

Importing into Virtuoso needs its user and password: KG_USER (default dba) and KG_PASSWORD
or DBA_PASSWORD, also read from infra/.env, as for tools/kg.py.
"""

from __future__ import annotations

import argparse
import os
import sys

import uvicorn

from ksgraph.platform_import import Importer, Platform
from ksgraph.reader import FileStore, VirtuosoReader, VirtuosoStore
from ksgraph.store import StoreFileError, load_dataset, read_env_file

from .app import create_app


def main(argv: list[str] | None = None) -> int:
    env = {**read_env_file(), **os.environ}
    parser = argparse.ArgumentParser(prog="python -m api", description="HTTP API of the knowledge graph.")
    parser.add_argument("--files", action="store_true", help="read the files in store.toml instead of Virtuoso")
    parser.add_argument("--endpoint", default=env.get("KG_ENDPOINT", "http://localhost:8890"))
    parser.add_argument("--platform", metavar="URL", default=env.get("KG_PLATFORM_URL"),
                        help="base URL of the KST platform, to import results from it")
    parser.add_argument("--host", default=env.get("KG_API_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(env.get("KG_API_PORT", "8001")))
    args = parser.parse_args(argv)
    origins = [o.strip() for o in env.get("KG_API_ORIGINS", "").split(",") if o.strip()]

    if args.files:
        try:
            store, source = FileStore(load_dataset()), "files"
        except StoreFileError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
    elif args.platform:
        password = env.get("KG_PASSWORD") or env.get("DBA_PASSWORD")
        if not password:
            print("Error: importing into Virtuoso needs KG_PASSWORD or DBA_PASSWORD (or infra/.env)", file=sys.stderr)
            return 1
        store, source = VirtuosoStore(args.endpoint, env.get("KG_USER", "dba"), password), "virtuoso"
    else:
        store, source = VirtuosoReader(args.endpoint), "virtuoso"
    importer = None
    if args.platform:
        token = env.get("KG_PLATFORM_TOKEN", "").strip()
        if not token:
            print("Warning: KG_PLATFORM_TOKEN is not set, so the KST platform will refuse imports", file=sys.stderr)
        importer = Importer(Platform(args.platform, token=token, public_url=env.get("KG_PLATFORM_PUBLIC_URL")), store)

    print(f"API over {source}: http://{args.host}:{args.port}/api/structures, documentation at /docs; "
          f"imports from {args.platform or 'nowhere'}")
    uvicorn.run(create_app(store, source=source, origins=origins, importer=importer), host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
