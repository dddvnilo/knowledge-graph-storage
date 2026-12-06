"""Writing named graphs as TriG files that stay the same when regenerated.

Generated files are committed, so writing the same graphs twice must give the same bytes,
in any process. rdflib orders subjects, predicates and objects within a graph, but writes
the graphs of a Dataset in an order that depends on Python's hash seed; so each graph is
serialized on its own and the graphs are written in IRI order. Blank nodes must carry ids
chosen by the code that creates them (provenance.py does this), because random ids would
change their order. A file is replaced only once it is complete.
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import Iterable
from pathlib import Path

from rdflib import Dataset, Graph
from rdflib.namespace import PROV, RDF, RDFS, SKOS, XSD

from . import iris
from .iris import KS

PREFIXES = {
    "ks": str(KS),
    "prov": str(PROV),
    "skos": str(SKOS),
    "rdf": str(RDF),
    "rdfs": str(RDFS),
    "xsd": str(XSD),
    **{kind: f"{iris.DATA}{kind}/" for kind in ("test", "scheme")},
    "struct": f"{iris.DATA}structure/",
    **{kind: f"{iris.DATA}{kind}/" for kind in ("meta", "closure", "agent", "plan", "activity", "source")},
}


def to_trig(graphs: Iterable[Graph], *, prefixes: dict[str, str] | None = None, header: str = "") -> str:
    """TriG text of the graphs; graphs with the same IRI are merged.

    `prefixes` adds shorthands for this file, e.g. {"t": <items of a test>}. `header` is
    written first and must consist of comment lines.
    """
    if any(line and not line.startswith("#") for line in header.splitlines()):
        raise ValueError("header lines must be comments starting with '#'")
    bindings = {**PREFIXES, **(prefixes or {})}
    merged: dict[str, Graph] = {}
    for g in graphs:
        target = merged.setdefault(str(g.identifier), Graph(identifier=g.identifier))
        for t in g:
            target.add(t)

    prefix_lines: set[str] = set()
    blocks = []
    for iri in sorted(merged):
        ds = Dataset()
        for prefix, namespace in bindings.items():
            ds.bind(prefix, namespace, override=True, replace=True)
        target = ds.graph(merged[iri].identifier)
        for t in merged[iri]:
            target.add(t)
        lines = ds.serialize(format="trig").splitlines()
        prefix_lines.update(line for line in lines if line.startswith("@prefix"))
        blocks.append("\n".join(line for line in lines if not line.startswith("@prefix")).strip())

    if header and not header.endswith("\n"):
        header += "\n"
    return (header + ("\n" if header else "") + "\n".join(sorted(prefix_lines)) + "\n\n"
            + "\n\n".join(blocks) + "\n")


def write_trig(path: Path, graphs: Iterable[Graph], **options) -> None:
    """Write `to_trig(graphs, **options)` to `path`, replacing it only when complete."""
    text = to_trig(graphs, **options)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=path.parent,
                                         suffix=".tmp", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(text)
        os.replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()
