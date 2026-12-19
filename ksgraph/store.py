"""The files that make up the store, read without touching Virtuoso.

store.toml lists every file in the store (infra/README.md). `read_manifest` expands it,
`parse_rdf_file` splits one file into named graphs, and `load_dataset` puts everything into
one rdflib Dataset: exactly what `tools/kg.py rebuild` would upload.
"""

from __future__ import annotations

import sys
import tomllib
from collections.abc import Iterable
from pathlib import Path

from rdflib import Dataset, Graph, URIRef

REPO_ROOT = Path(__file__).resolve().parent.parent
MANIFEST = REPO_ROOT / "store.toml"
ENV_FILE = REPO_ROOT / "infra" / ".env"
IMPORTED = REPO_ROOT / "data" / "imported"      # written by the HTTP API (ksgraph/platform_import.py)

RDF_FORMATS = {
    ".trig": "trig",
    ".nq": "nquads",
    ".ttl": "turtle",
    ".nt": "nt",
    ".rdf": "xml",
    ".owl": "xml",
    ".jsonld": "json-ld",
}
QUAD_FORMATS = {"trig", "nquads"}


class StoreFileError(Exception):
    """The manifest or a file it lists cannot be read. The message names the file."""


def read_env_file(path: Path = ENV_FILE) -> dict[str, str]:
    """The settings in infra/.env (e.g. DBA_PASSWORD); empty if there is no such file."""
    values: dict[str, str] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, value = line.partition("=")
                values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def parse_rdf_file(path: Path, graph: str | None = None) -> list[tuple[str, Graph]]:
    """Parse one RDF file into (graph IRI, triples) pairs.

    Quad formats keep their own graph names; `graph` is used for single-graph
    formats and for TriG triples written outside any GRAPH block.
    """
    fmt = RDF_FORMATS.get(path.suffix.lower())
    if fmt is None:
        raise StoreFileError(f"{path}: unknown RDF file extension (known: {', '.join(RDF_FORMATS)})")
    try:
        if fmt in QUAD_FORMATS:
            ds = Dataset()
            ds.parse(path, format=fmt)
            result = []
            for g in sorted(ds.graphs(), key=lambda g: str(g.identifier)):
                if len(g) == 0:
                    continue
                iri = str(g.identifier)
                if iri.startswith("urn:x-rdflib:"):          # triples outside any GRAPH block
                    if not graph:
                        raise StoreFileError(f"{path} has {len(g)} triples outside named graphs; "
                                             f"give a target graph for them.")
                    iri = graph
                result.append((iri, g))
            return result
        if not graph:
            raise StoreFileError(f"{path}: {path.suffix} holds a single graph; give a target graph.")
        g = Graph()
        g.parse(path, format=fmt)
        return [(graph, g)]
    except StoreFileError:
        raise
    except Exception as e:                                # rdflib raises many parser-specific types
        raise StoreFileError(f"{path}: cannot parse as {fmt}: {e}") from e


def read_manifest(path: Path = MANIFEST, *, root: Path = REPO_ROOT) -> list[tuple[Path, str | None]]:
    """Expand the manifest into (file, target graph) pairs, in manifest order.

    File patterns are globs relative to `root`, the repository root unless a test says otherwise.
    """
    if not path.exists():
        raise StoreFileError(f"Manifest not found: {path}")
    try:
        entries = tomllib.loads(path.read_text(encoding="utf-8")).get("load", [])
    except tomllib.TOMLDecodeError as e:
        raise StoreFileError(f"{path}: {e}") from e
    files: list[tuple[Path, str | None]] = []
    for i, entry in enumerate(entries, start=1):
        pattern = entry.get("files")
        if not pattern:
            raise StoreFileError(f"{path}: [[load]] entry {i} has no `files`.")
        matches = sorted(p for p in root.glob(pattern) if p.is_file())
        if not matches:
            print(f"warning: {path.name} entry {i}: `{pattern}` matches no files", file=sys.stderr)
        files.extend((p, entry.get("graph")) for p in matches)
    return files


def load_dataset(manifest: Path = MANIFEST, *, root: Path = REPO_ROOT, exclude: Iterable[Path] = ()) -> Dataset:
    """Everything the manifest lists, in one Dataset. Several files may fill one graph.

    Files in `exclude` are left out, e.g. the files a converter is about to regenerate.
    """
    skip = {p.resolve() for p in exclude}
    ds = Dataset()
    for path, graph in read_manifest(manifest, root=root):
        if path.resolve() in skip:
            continue
        for iri, g in parse_rdf_file(path, graph):
            target = ds.graph(URIRef(iri))
            for t in g:
                target.add(t)
    return ds
