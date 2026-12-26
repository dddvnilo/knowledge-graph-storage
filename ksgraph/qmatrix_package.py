"""Q-matrix packages v0.1 (ingest/) as structures in the graph.

A package is what ingest/qmatrix_csv.py prepares from an expert or LLM Q-matrix: the matrix,
its items and competencies, and its provenance (ingest/contracts/qmatrix_v0_1). This module
is the receiving side of that handoff:

    python -m ksgraph.qmatrix_package PACKAGE.json [PACKAGE.json ...] --out-dir DIR --lang sr [--labels LABELS.json]

checks every package with the package's own validator, turns it into graphs of the data
model and writes DIR/<structure id>.trig, after checking the new graphs together with
everything in store.toml (ksgraph/checks.py). If anything fails, no file is written.

Each file holds everything its structure needs: the test with its items (ids and texts),
the competency scheme (ids, labels, definitions), the Q-matrix (content graph `struct:{id}`)
and its provenance (`meta:{id}`). Packages for the same test write the same test and scheme
graphs, and the checks make sure that what they say agrees.

Not written to the graph: the package's own block (`package`: when and by which program it
was prepared, from which file). It describes the handoff, not the structure, and changes
every time a package is prepared again. The header of the TriG file names the package.
Package v0.1 has no language, so --lang gives the language of its texts: item texts,
competency labels, the plan, input descriptions and rationales. It has no names for people
either: --labels gives them, in the same language, by the ids of structures, tests and schemes:

    {"structures": {"<id>": "GPT-6 Sol, run 1"}, "tests": {"<id>": "..."}, "schemes": {"<id>": "..."}}
"""

from __future__ import annotations

import argparse
import json
import sys
from functools import lru_cache
from pathlib import Path

from rdflib import Graph

from . import iris
from .checks import check
from .content import ContentError, competency_scheme_graph, graph_of_test, q_matrix_graph
from .provenance import Provenance, ProvenanceError, Structure, meta_graph
from .qmatrix import QMatrix, QMatrixError, from_package, package_notes, package_source_labels
from .store import MANIFEST, REPO_ROOT, StoreFileError, load_dataset
from .trig import write_trig


class PackageError(ValueError):
    """A package that is not valid, or that cannot be written as the model requires."""


@lru_cache(maxsize=1)
def _validator():
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))   # ingest/ lives next to ksgraph/
    try:
        from jsonschema import Draft202012Validator
        from ingest.contracts.qmatrix_v0_1 import proveri
    except ImportError as e:
        raise PackageError(f"cannot load the package validator ({e}); install requirements.txt") from e
    schema = json.loads(proveri.SCHEMA_PATH.read_text(encoding="utf-8"))
    return proveri, Draft202012Validator(schema)


def validate(package) -> None:
    """Check a package with the validator of its contract (ingest/contracts/qmatrix_v0_1/proveri.py)."""
    proveri, validator = _validator()
    errors = proveri.schema_errors(validator, package) or proveri.semantic_errors(package)
    if errors:
        raise PackageError("not a valid package v0.1:\n  " + "\n  ".join(f"{e['path']}: {e['message']}"
                                                                          for e in errors))


LABEL_KINDS = ("structures", "tests", "schemes")


def read_labels(path: Path | None) -> dict[str, dict[str, str]]:
    """Names of structures, tests and schemes by id; one file may name more than is converted."""
    if path is None:
        return {}
    try:
        labels = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise PackageError(f"{path}: cannot be read as JSON: {e}") from e
    if not isinstance(labels, dict) or set(labels) - set(LABEL_KINDS):
        raise PackageError(f"{path}: expected an object with {', '.join(LABEL_KINDS)}")
    for kind, names in labels.items():
        if not isinstance(names, dict) or any(not isinstance(v, str) or not v.strip() for v in names.values()):
            raise PackageError(f"{path}: {kind} must map ids to names")
    return labels


def graphs(package: dict, *, lang: str, labels: dict[str, dict[str, str]] | None = None) -> list[Graph]:
    """Test, competency scheme, content and metadata graph of a valid package."""
    info = package["structure"]
    names = {kind: (labels or {}).get(kind, {}) for kind in LABEL_KINDS}
    items = {i["id"]: i for i in package["items"]}
    comps = {c["id"]: c for c in package["competencies"]}
    try:
        qm = from_package(package)
        item_labels, competency_labels = package_source_labels(package)
        test = graph_of_test(qm.test_id, qm.items, lang=lang, label=names["tests"].get(qm.test_id),
                             texts={i: e.get("text") for i, e in items.items()},
                             labels={i: e.get("label") for i, e in items.items()})
        scheme = competency_scheme_graph(qm.scheme_id, qm.competencies, lang=lang,
                                         label=names["schemes"].get(qm.scheme_id),
                                         labels={c: e.get("label") for c, e in comps.items()},
                                         definitions={c: e.get("text") for c, e in comps.items()})
        content = q_matrix_graph(qm.structure_id, qm.test_id, qm.scheme_id, qm.items, qm.competencies, qm.cells,
                                 notes=package_notes(package), item_labels=item_labels,
                                 competency_labels=competency_labels, lang=lang)
        structure = Structure(qm.structure_id, info["type"], test_id=qm.test_id, scheme_id=qm.scheme_id,
                              version=info["version"], run=info["run"], revision_of=info["revision_of"],
                              label=names["structures"].get(qm.structure_id), lang=lang)
        meta = meta_graph(structure, Provenance.from_package(package["provenance"], lang=lang))
    except (ContentError, ProvenanceError, QMatrixError, iris.IdError) as e:
        raise PackageError(str(e)) from e
    return [test, scheme, content, meta]


def read_package(path: Path) -> dict:
    try:
        package = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise PackageError(f"{path}: cannot be read as JSON: {e}") from e
    try:
        validate(package)
    except PackageError as e:
        raise PackageError(f"{path.name}: {e}") from e
    return package


def build(package_paths: list[Path], out_dir: Path, *, lang: str, labels: dict[str, dict[str, str]] | None = None,
          manifest: Path = MANIFEST, root: Path = REPO_ROOT) -> dict[Path, tuple[Path, list[Graph], QMatrix]]:
    """Convert the packages and check them with the store: {output file: (package, graphs, matrix)}."""
    if not lang:
        raise PackageError("give the language of the packages' texts (package v0.1 does not record it)")
    jobs = []
    for path in package_paths:
        package = read_package(path)
        sid = iris.local(package["structure"]["id"], "structure id")
        jobs.append((path, package, out_dir / f"{sid}.trig"))
    outputs = [out for _, _, out in jobs]
    if len(set(outputs)) != len(outputs):
        raise PackageError("two packages have the same structure id")

    store = load_dataset(manifest, root=root, exclude=outputs)
    built = {}
    for path, package, out in jobs:
        try:
            new = graphs(package, lang=lang, labels=labels)
        except PackageError as e:
            raise PackageError(f"{path.name}: {e}") from e
        for g in new:
            target = store.graph(g.identifier)
            for t in g:
                target.add(t)
        built[out] = (path, new, from_package(package))

    errors = check(store)
    if errors:
        raise PackageError("the new graphs break rules of the data model:\n  " + "\n  ".join(errors))
    return built


def _header(path: Path, root: Path) -> str:
    try:
        name = path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        name = path.name
    return (f"# Generated by `python -m ksgraph.qmatrix_package` from {name}.\n"
            f"# Do not edit by hand: change the package and regenerate.")


def prefixes(qm: QMatrix) -> dict[str, str]:
    return {"t": f"{iris.test(qm.test_id)}/item/", "k": f"{iris.scheme(qm.scheme_id)}/competency/"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Convert Q-matrix packages v0.1 into TriG files of the graph.")
    parser.add_argument("packages", nargs="+", type=Path, help="package files (JSON)")
    parser.add_argument("--out-dir", required=True, type=Path, help="where <structure id>.trig files are written")
    parser.add_argument("--lang", required=True, help="language of the packages' texts, e.g. sr or en")
    parser.add_argument("--labels", type=Path, help="JSON with names of the structures, tests and schemes")
    parser.add_argument("--manifest", type=Path, default=MANIFEST, help="the store the new data is checked with")
    args = parser.parse_args(argv)
    root = args.manifest.resolve().parent
    try:
        built = build(args.packages, args.out_dir, lang=args.lang, labels=read_labels(args.labels),
                      manifest=args.manifest, root=root)
    except (PackageError, StoreFileError, iris.IdError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    for out, (path, new, qm) in built.items():
        write_trig(out, new, prefixes=prefixes(qm), header=_header(path, root))
        print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
