"""Convert a Learning Commons CSV package into the project's named RDF graphs."""

from __future__ import annotations

import argparse
import csv
import sys
import tomllib
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import urlsplit

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DC, DCTERMS, PROV, RDF, RDFS, SKOS

from . import iris
from .checks import check
from .content import competency_scheme_graph
from .iris import KS
from .provenance import Agent, Input, Provenance, Structure, meta_graph
from .store import MANIFEST, StoreFileError, load_dataset
from .trig import write_trig

STANDARD_COLUMNS = (
    "lc_id", "code", "description", "case_uri", "author", "license", "attribution",
)
RELATIONSHIP_COLUMNS = (
    "lc_id", "type", "source_id", "source_code", "target_id", "target_code",
    "author", "license", "attribution",
)
MAPPING_COLUMNS = ("competency_id", "standard_id", "standard_code", "match", "status", "rationale")
MAPPING_TARGET = ("standard_id", "standard_code", "match")
RELATIONSHIPS = {"buildsTowards": KS.buildsTowards, "relatesTo": SKOS.related}
MATCHES = {name: SKOS[name] for name in ("exactMatch", "closeMatch", "broadMatch", "narrowMatch", "relatedMatch")}
METADATA_FIELDS = (
    "standard_scheme", "scheme_label", "local_scheme", "progression_id", "mapping_id", "source_version",
    "standards_source", "relationships_source", "standards_language", "mapping_language",
)


def _metadata(path: Path) -> tuple[dict, Agent]:
    metadata = tomllib.loads(path.read_text(encoding="utf-8"))
    for key in METADATA_FIELDS:
        if not isinstance(metadata.get(key), str) or not metadata[key].strip():
            raise ValueError(f"{path}: {key} must be a non-empty string")
    author = metadata.get("mapping_agent")
    if not isinstance(author, dict) or any(not isinstance(author.get(k), str) or not author[k].strip()
                                           for k in ("id", "kind", "name")):
        raise ValueError(f"{path}: mapping_agent needs an id, kind and name")
    if metadata["standard_scheme"] == metadata["local_scheme"]:
        raise ValueError(f"{path}: the source and target competency schemes must be different")
    if metadata["progression_id"] == metadata["mapping_id"]:
        raise ValueError(f"{path}: the progression and mapping must have different ids")
    for key in ("standards_source", "relationships_source"):
        _http_iri(metadata[key], f"{path}: {key}")
    return metadata, Agent(author["id"], author["kind"], author["name"])


def _rows(path: Path, columns: tuple[str, ...], *, optional: tuple[str, ...] = ()) -> Iterator[tuple[str, dict]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        if tuple(reader.fieldnames or ()) != columns:
            raise ValueError(f"{path}: expected CSV header {', '.join(columns)}")
        for row in reader:
            at = f"{path}:{reader.line_num}"
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"{at}: the number of fields differs from the CSV header")
            if any(not row[key].strip() for key in columns if key not in optional):
                raise ValueError(f"{at}: missing required field")
            yield at, row


def _http_iri(value: str, at: str) -> URIRef:
    parsed = urlsplit(value)
    if parsed.scheme not in {"https", "http"} or not parsed.netloc or any(c.isspace() for c in value):
        raise ValueError(f"{at}: expected an HTTP URL, got {value!r}")
    return URIRef(value)


def _source_details(graph: Graph, node: URIRef, row: dict, at: str) -> None:
    graph.add((node, DCTERMS.identifier, Literal(row["lc_id"])))
    graph.add((node, DC.creator, Literal(row["author"])))
    graph.add((node, DCTERMS.license, _http_iri(row["license"], at)))
    graph.add((node, DC.rights, Literal(row["attribution"])))


def _statement(graph: Graph, node: URIRef, subject: URIRef, predicate: URIRef, object_: URIRef) -> None:
    graph.add((subject, predicate, object_))
    graph.add((node, RDF.type, RDF.Statement))
    graph.add((node, RDF.subject, subject))
    graph.add((node, RDF.predicate, predicate))
    graph.add((node, RDF.object, object_))


def _standards(path: Path, meta: dict) -> tuple[Graph, dict[str, str]]:
    sid = meta["standard_scheme"]
    records = {}
    codes = set()
    for at, row in _rows(path, STANDARD_COLUMNS):
        key = iris.local(row["lc_id"], at)
        if key in records or row["code"] in codes:
            raise ValueError(f"{at}: duplicate Learning Commons identifier or standard code")
        records[key] = (at, row)
        codes.add(row["code"])
    labels = {key: row["code"] for key, (_, row) in records.items()}
    graph = competency_scheme_graph(sid, list(records), label=meta["scheme_label"], labels=labels,
                                    definitions={key: row["description"] for key, (_, row) in records.items()},
                                    lang=meta["standards_language"])
    for key, (at, row) in records.items():
        node = iris.competency(sid, key)
        graph.add((node, SKOS.notation, Literal(row["code"])))
        graph.add((node, RDFS.seeAlso, _http_iri(row["case_uri"], at)))
        _source_details(graph, node, row, at)
    return graph, labels


def _standard(sid: str, codes: dict[str, str], key: str, code: str, at: str) -> URIRef:
    if not key or not code or codes.get(key) != code:
        raise ValueError(f"{at}: unknown standard or mismatched code {key!r} / {code!r}")
    return iris.competency(sid, key)


def _progression(path: Path, meta: dict, codes: dict[str, str]) -> Graph:
    scheme = meta["standard_scheme"]
    structure = iris.structure(meta["progression_id"])
    graph = Graph(identifier=structure)
    for key in codes:
        graph.add((structure, KS.coversCompetency, iris.competency(scheme, key)))
    ids = set()
    for at, row in _rows(path, RELATIONSHIP_COLUMNS):
        key = iris.local(row["lc_id"], at)
        if key in ids:
            raise ValueError(f"{at}: duplicate Learning Commons relationship id {key!r}")
        ids.add(key)
        predicate = RELATIONSHIPS.get(row["type"])
        if predicate is None:
            raise ValueError(f"{at}: unsupported relationship type {row['type']!r}")
        source = _standard(scheme, codes, row["source_id"], row["source_code"], at)
        target = _standard(scheme, codes, row["target_id"], row["target_code"], at)
        if source == target:
            raise ValueError(f"{at}: a progression cannot link a standard to itself")
        evidence = URIRef(f"{structure}/statement/{key}")
        _statement(graph, evidence, source, predicate, target)
        _source_details(graph, evidence, row, at)
    return graph


def _mapping(path: Path, meta: dict, codes: dict[str, str], local_graph: Graph) -> Graph:
    scheme = iris.scheme(meta["local_scheme"])
    if (scheme, RDF.type, KS.CompetencyScheme) not in local_graph:
        raise ValueError(f"{path}: local competency scheme {meta['local_scheme']!r} is missing from the store")
    structure = iris.structure(meta["mapping_id"])
    graph = Graph(identifier=structure)
    pairs, matched, unmatched = set(), set(), set()
    for at, row in _rows(path, MAPPING_COLUMNS, optional=MAPPING_TARGET):
        key = row["competency_id"]
        source = iris.competency(meta["local_scheme"], key)
        if (source, SKOS.inScheme, scheme) not in local_graph:
            raise ValueError(f"{at}: unknown local competency {key!r}")
        status = row["status"]
        if status == "no_match":
            if key in unmatched or key in matched or any(row[column] for column in MAPPING_TARGET):
                raise ValueError(f"{at}: conflicting or duplicate no_match row for {key!r}")
            unmatched.add(key)
            continue
        if status not in {"proposed", "accepted"} or row["match"] not in MATCHES:
            raise ValueError(f"{at}: expected a mapping status and a supported SKOS match")
        target_id = row["standard_id"]
        target = _standard(meta["standard_scheme"], codes, target_id, row["standard_code"], at)
        if key in unmatched or (key, target_id) in pairs:
            raise ValueError(f"{at}: conflicting or duplicate mapping for {key!r} / {target_id!r}")
        pairs.add((key, target_id))
        matched.add(key)
        assertion = URIRef(f"{structure}/statement/{key}/{target_id}")
        _statement(graph, assertion, source, MATCHES[row["match"]], target)
        graph.add((assertion, KS.reviewStatus, Literal(status)))
        graph.add((assertion, SKOS.note, Literal(row["rationale"], lang=meta["mapping_language"])))
    if not pairs:
        raise ValueError(f"{path}: expected at least one proposed or accepted mapping")
    return graph


def build(package: Path, output: Path, *, manifest: Path = MANIFEST) -> list[Graph]:
    """Read the package and check its graphs together with the store before writing."""
    meta, mapping_agent = _metadata(package / "package.toml")
    root = manifest.resolve().parent
    store = load_dataset(manifest, root=root, exclude=(output,))
    scheme_graph, codes = _standards(package / "standards.csv", meta)
    links = _progression(package / "relationships.csv", meta, codes)
    local = iris.scheme(meta["local_scheme"])
    mapping_csv = package / "mappings.csv"
    mappings = _mapping(mapping_csv, meta, codes, store.graph(local))

    progression_id = meta["progression_id"]
    progression_meta = meta_graph(
        Structure(progression_id, "learning_progression", scheme_id=meta["standard_scheme"],
                  label=meta["scheme_label"], lang=meta["standards_language"], version=meta["source_version"]),
        Provenance(activity="import", agents=(Agent("ksgraph-learning-commons", "software", "ksgraph Learning Commons importer"),),
                   inputs=(Input(f"{progression_id}-standards", "Learning Commons standards export", meta["standards_source"]),
                           Input(f"{progression_id}-relationships", "Learning Commons relationships export", meta["relationships_source"]))),
    )

    mapping_id = meta["mapping_id"]
    mapping_meta = meta_graph(
        Structure(mapping_id, "competency_mapping"),
        Provenance(activity="competency_alignment", agents=(mapping_agent,), derived_from=(progression_id,),
                   inputs=(Input(f"{mapping_id}-csv", "Competency mapping table", _location(mapping_csv, root)),)),
    )
    mappings_id = mappings.identifier
    mapping_meta.add((mappings_id, KS.fromScheme, local))
    mapping_meta.add((mappings_id, KS.toScheme, scheme_graph.identifier))
    for scheme in (local, scheme_graph.identifier):
        mapping_meta.add((iris.activity(mapping_id), PROV.used, scheme))

    graphs = [scheme_graph, links, progression_meta, mappings, mapping_meta]
    for graph in graphs:
        target = store.graph(graph.identifier)
        for triple in graph:
            target.add(triple)
    errors = check(store)
    if errors:
        raise ValueError("the package breaks rules of the data model:\n  " + "\n  ".join(errors))
    return graphs


def _location(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root).as_posix()
    except ValueError:
        return path.name


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path, help="directory containing package.toml and the three CSV files")
    parser.add_argument("--out", required=True, type=Path, help="TriG file to generate")
    parser.add_argument("--manifest", type=Path, default=MANIFEST, help="store to check the package against")
    args = parser.parse_args(argv)
    try:
        if args.out.suffix.lower() != ".trig":
            raise ValueError("--out must name a .trig file")
        graphs = build(args.package, args.out, manifest=args.manifest)
        write_trig(args.out, graphs, prefixes={"dc": str(DC), "dcterms": str(DCTERMS)},
                   header="# Generated by `python -m ksgraph.learning_commons` from a Learning Commons CSV package.")
    except (OSError, csv.Error, ValueError, StoreFileError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
