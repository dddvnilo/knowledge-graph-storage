"""Structures from the graph in the form the KST platform reads.

The payloads are those of platform/core/ksplatform/structures.py: a prerequisite relation is
{"items", "pairs", "relation_form"}, a knowledge space {"items", "states"}. Item ids are the
local ids of the items in the graph.

The SPARQL queries are in queries/export/ and run unchanged on an rdflib Dataset (the files
in store.toml) or on Virtuoso, so the same export is tested offline and used on the live
store. `select` is any function that runs a SELECT query and returns rows as
{variable: value} dicts: `dataset_select(ds)` for files, `sparql_json_rows` for Virtuoso.

`relation_hash` and `structure_hash` compute the platform's content hashes of these
payloads, which every platform run records for its inputs. Equal hashes mean the structure
came back from the graph unchanged (ksgraph/tests/test_platform_contract.py checks that the
hashes match the platform's own).
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from collections.abc import Callable

from rdflib import BNode, Dataset

from . import iris
from .iris import KS
from .store import REPO_ROOT

QUERIES = REPO_ROOT / "queries" / "export"
VALUES = re.compile(r"VALUES \?structure \{[^}]*\}")

Select = Callable[[str], list[dict[str, str]]]


class ExportError(ValueError):
    """The structure cannot be exported in the requested form."""


def dataset_select(ds: Dataset) -> Select:
    """Run queries on an rdflib Dataset; blank nodes become "_:id"."""
    def select(query: str) -> list[dict[str, str]]:
        return [{str(k): (f"_:{v}" if isinstance(v, BNode) else str(v)) for k, v in row.asdict().items()}
                for row in ds.query(query)]
    return select


def sparql_json_rows(result: dict) -> list[dict[str, str]]:
    """Rows of a SPARQL JSON result (Virtuoso); blank nodes become "_:id"."""
    return [{k: (f"_:{v['value']}" if v["type"] == "bnode" else v["value"]) for k, v in binding.items()}
            for binding in result["results"]["bindings"]]


def query(name: str, structure_id: str, folder=QUERIES) -> str:
    """The query `{folder}/{name}.rq` for one structure: its `VALUES ?structure` line is replaced."""
    text = (folder / f"{name}.rq").read_text(encoding="utf-8")
    text, n = VALUES.subn(f"VALUES ?structure {{ <{iris.structure(iris.local(structure_id))}> }}", text)
    if n != 1:
        raise RuntimeError(f"{name}.rq must contain exactly one `VALUES ?structure {{ ... }}` line")
    return text


KINDS = {"q_matrix": KS.QMatrix, "prerequisite_relation": KS.PrerequisiteRelation,
         "knowledge_space": KS.KnowledgeSpace, "learning_progression": KS.LearningProgression,
         "competency_mapping": KS.CompetencyMapping}
PLATFORM_KINDS = ("prerequisite_relation", "knowledge_space")


def kind(select: Select, structure_id: str) -> str:
    """The kind of a structure (a key of KINDS), from its metadata graph."""
    s, m = iris.structure(structure_id), iris.meta(structure_id)
    types = {row["type"] for row in select(f"SELECT ?type WHERE {{ GRAPH <{m}> {{ <{s}> a ?type }} }}")}
    if not types:
        raise ExportError(f"{structure_id}: no such structure in the store")
    for name, cls in KINDS.items():
        if str(cls) in types:
            return name
    raise ExportError(f"{structure_id}: unknown structure type {', '.join(sorted(types))}")


def export(select: Select, structure_id: str) -> dict:
    """The platform payload of a prerequisite relation or knowledge space."""
    found = kind(select, structure_id)
    if found not in PLATFORM_KINDS:
        raise ExportError(f"{structure_id}: only prerequisite relations and knowledge spaces can be exported "
                          f"for the platform; this is a {found.replace('_', ' ')}")
    if found == "prerequisite_relation":
        return relation_payload(select, structure_id)
    return space_payload(select, structure_id)


def _item_ids(structure_id: str, item_iris: set[str]) -> dict[str, str]:
    ids, tests = {}, set()
    for i in item_iris:
        parsed = iris.parse_item(i)
        if parsed is None:
            raise ExportError(f"{structure_id}: <{i}> is not an item IRI")
        tests.add(parsed[0])
        ids[i] = parsed[1]
    if len(tests) > 1:
        raise ExportError(f"{structure_id}: covers items of several tests: {', '.join(sorted(tests))}")
    return ids


def relation_payload(select: Select, structure_id: str) -> dict:
    rows = select(query("relation", structure_id))
    if not rows:
        raise ExportError(f"{structure_id}: no relation with covered items in the store")
    links = {(r["item"], r["successor"]) for r in rows if "successor" in r}
    ids = _item_ids(structure_id, {r["item"] for r in rows} | {x for link in links for x in link})
    return {
        "items": sorted({ids[r["item"]] for r in rows}),
        "pairs": sorted([ids[a], ids[b]] for a, b in links),
        "relation_form": "as_given",
    }


def space_payload(select: Select, structure_id: str) -> dict:
    rows = select(query("space", structure_id))
    covered = {r["item"] for r in rows if "item" in r}
    members = defaultdict(set)
    for r in rows:
        if "state" in r:
            members[r["state"]].update([r["member"]] if "member" in r else [])
    if not covered or not members:
        raise ExportError(f"{structure_id}: no knowledge space with items and states in the store")
    ids = _item_ids(structure_id, covered | {x for m in members.values() for x in m})
    items = sorted(ids[i] for i in covered)
    states = sorted([int(item in {ids[x] for x in m}) for item in items] for m in members.values())
    return {"items": items, "states": states}


def metadata_query(structure_id: str) -> str:
    """CONSTRUCT query for the metadata graph of a structure: its description and provenance."""
    return f"CONSTRUCT {{ ?s ?p ?o }} WHERE {{ GRAPH <{iris.meta(iris.local(structure_id))}> {{ ?s ?p ?o }} }}"


def turtle(triples) -> str:
    """Triples as Turtle with the data model's prefixes, e.g. the provenance written next to an export."""
    from rdflib import Graph

    from .trig import PREFIXES
    g = Graph()
    for prefix, namespace in PREFIXES.items():
        g.bind(prefix, namespace, override=True, replace=True)
    for t in triples:
        g.add(t)
    return g.serialize(format="turtle")


def _canonical_hash(value: object) -> str:
    """platform: ksplatform.inputs.canonical_hash."""
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def relation_hash(payload: dict) -> str:
    """platform: PrerequisiteRelation.content_hash."""
    return _canonical_hash({"items": sorted(payload["items"]), "pairs": sorted(map(list, payload["pairs"]))})


def structure_hash(payload: dict) -> str:
    """platform: KnowledgeStructure.content_hash."""
    items = payload["items"]
    order = sorted(range(len(items)), key=lambda i: items[i])
    states = sorted("".join(str(row[i]) for i in order) for row in payload["states"])
    return _canonical_hash({"items": sorted(items), "states": states})
