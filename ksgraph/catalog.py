"""What is in the graph, as plain JSON-ready dicts.

This is the read side of the graph for programs that are not SPARQL clients: the HTTP API
(api/) only adds URLs to these functions. Each takes a reader (ksgraph/reader.py), so it
works the same on the files in store.toml and on Virtuoso.

  structures, structure       which structures exist, and one with its provenance (CQ1)
  content                     what a structure says, in a form that is easy to draw
  lineage                     what a structure was derived from, as nodes and edges (CQ4)
  response_datasets           structures derived from the same response data (CQ5)
  compare                     measures and differences of structures (CQ2, CQ3)
  counterparts                a scheme's competencies in other schemes, e.g. Learning Commons (CQ6)
  tests, test, schemes, scheme   items with their texts, competencies with their labels

Structures, tests, items and so on are named by their local ids, not by IRIs. Keys that do
not apply are None, so a kind of object always has the same keys.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import PROV, RDF, RDFS, SKOS

from . import iris
from .compare import (COMPARABLE, CompareError, compare_loaded, hasse, load_comparable, relation_differences,
                      relation_from_graph, short)
from .export import relation_hash, relation_payload, space_payload, structure_hash
from .iris import KS
from .provenance import ACTIVITY_CLASSES, AGENT_CLASSES, STRUCTURE_CLASSES
from .qmatrix import from_graph
from .reader import Reader

KIND_OF = {str(cls): kind for kind, cls in STRUCTURE_CLASSES.items()}
ACTIVITY_OF = {str(cls): name for name, cls in ACTIVITY_CLASSES.items()}
AGENT_KIND_OF = {str(cls): kind for kind, cls in AGENT_CLASSES.items()}
MATCHES = {str(SKOS[name]): name for name in ("exactMatch", "closeMatch", "broadMatch", "narrowMatch", "relatedMatch")}
# Links between competencies: (how the link reads from its subject, how it reads from its object).
LINKS = {
    KS.prerequisiteOf: ("prerequisiteOf", "hasPrerequisite"),
    KS.buildsTowards: ("buildsTowards", "buildsOn"),
    SKOS.related: ("relatesTo", "relatesTo"),
}
STRUCTURE_VALUES = " ".join(f"<{cls}>" for cls in STRUCTURE_CLASSES.values())


class NotFound(LookupError):
    """The graph has nothing with this id."""


class CatalogError(ValueError):
    """The question does not make sense for these structures."""


# --------------------------------------------------------------------------- helpers

def _utc(value) -> str | None:
    """A time as YYYY-MM-DDTHH:MM:SSZ; the two stores write the same xsd:dateTime differently."""
    if value is None:
        return None
    moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _id(iri, kind: str) -> str | None:
    return iris.local_id(iri, kind) if iri is not None else None


def _text(g: Graph, subject, predicate) -> str | None:
    """One text of `subject`. If there are several languages, the first in language order."""
    values = sorted(g.objects(subject, predicate), key=lambda o: (getattr(o, "language", None) or "", str(o)))
    return str(values[0]) if values else None


def _number(value: Literal | None):
    """A literal as a JSON value. A whole decimal becomes an integer, because Virtuoso writes 0.0 as 0."""
    if value is None:
        return None
    python = value.toPython()
    if isinstance(python, Decimal):
        return int(python) if python == python.to_integral_value() else float(python)
    return python if isinstance(python, (bool, int, float, str)) else str(value)


# --------------------------------------------------------------------------- structures (CQ1)

def _summary(sid: str, properties: dict[str, list[str]], activity: str | None, agents: list[dict]) -> dict:
    def one(predicate) -> str | None:
        values = properties.get(str(predicate))
        return min(values) if values else None

    return {
        "id": sid,
        "kind": next((KIND_OF[t] for t in properties.get(str(RDF.type), []) if t in KIND_OF), None),
        "label": one(RDFS.label),
        "test": _id(one(KS.forTest), "test"),
        "scheme": _id(one(KS.usesScheme), "scheme"),
        "from_scheme": _id(one(KS.fromScheme), "scheme"),
        "to_scheme": _id(one(KS.toScheme), "scheme"),
        "version": one(KS.versionLabel),
        "run": one(KS.runLabel),
        "revision_of": _id(one(PROV.wasRevisionOf), "structure"),
        "activity": ACTIVITY_OF.get(activity, activity),
        "agents": sorted(agents, key=lambda a: a["id"]),
        "attributed_to": sorted(_id(a, "agent") for a in properties.get(str(PROV.wasAttributedTo), [])),
        "generated_at": _utc(one(PROV.generatedAtTime)),
    }


def structures(reader: Reader, *, kind: str | None = None, test: str | None = None,
               scheme: str | None = None) -> list[dict]:
    """Every structure, or those of one kind, test or competency scheme, in id order.

    A competency mapping belongs to both schemes it connects.
    """
    if kind is not None and kind not in STRUCTURE_CLASSES:
        raise CatalogError(f"unknown kind {kind!r} (known: {', '.join(STRUCTURE_CLASSES)})")
    properties: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    for row in reader.select(f"""SELECT DISTINCT ?structure ?p ?o WHERE {{
            VALUES ?type {{ {STRUCTURE_VALUES} }}
            GRAPH ?meta {{ ?structure a ?type ; ?p ?o }} }}"""):
        properties[row["structure"]][row["p"]].append(row["o"])
    activities: dict[str, str] = {}
    agents: dict[str, dict[str, dict]] = defaultdict(dict)
    for row in reader.select(f"""SELECT DISTINCT ?structure ?activity ?agent ?name WHERE {{
            GRAPH ?meta {{ ?structure <{PROV.wasGeneratedBy}> ?a . ?a a ?activity .
                OPTIONAL {{ ?a <{PROV.wasAssociatedWith}> ?agent . OPTIONAL {{ ?agent <{RDFS.label}> ?name }} }} }} }}"""):
        activities[row["structure"]] = row["activity"]
        if "agent" in row:
            agent_id = _id(row["agent"], "agent")
            agents[row["structure"]][agent_id] = {"id": agent_id, "name": row.get("name")}

    found = []
    for iri, p in properties.items():
        summary = _summary(_id(iri, "structure"), p, activities.get(iri), list(agents[iri].values()))
        if (kind in (None, summary["kind"]) and test in (None, summary["test"])
                and (scheme is None or scheme in (summary["scheme"], summary["from_scheme"], summary["to_scheme"]))):
            found.append(summary)
    return sorted(found, key=lambda s: s["id"])


def _described(reader: Reader, structure_id: str) -> tuple[dict, Graph]:
    """Summary and metadata graph of one structure."""
    s = iris.structure(iris.local(structure_id, "structure id"))
    g = reader.graph(iris.meta(structure_id))
    if not set(g.objects(s, RDF.type)) & set(STRUCTURE_CLASSES.values()):
        raise NotFound(f"no structure {structure_id!r}")
    properties = defaultdict(list)
    for p, o in g.predicate_objects(s):
        properties[str(p)].append(str(o))
    activity = g.value(s, PROV.wasGeneratedBy)
    agents = [{"id": _id(a, "agent"), "name": _text(g, a, RDFS.label)} for a in g.objects(activity, PROV.wasAssociatedWith)]
    return _summary(structure_id, properties, str(g.value(activity, RDF.type)), agents), g


def structure(reader: Reader, structure_id: str) -> dict:
    """One structure with its provenance, and the KST platform's content hash where it has one."""
    summary, g = _described(reader, structure_id)
    return {**summary, "content_hash": _content_hash(reader, summary), "provenance": _provenance(g, structure_id)}


def _content_hash(reader: Reader, summary: dict) -> str | None:
    """The hash the platform computes for the same relation or space, so both sides can recognise it."""
    if summary["kind"] == "knowledge_space":
        return structure_hash(space_payload(reader.select, summary["id"]))
    if summary["kind"] == "prerequisite_relation" and summary["test"]:
        return relation_hash(relation_payload(reader.select, summary["id"]))
    return None


def _provenance(g: Graph, structure_id: str) -> dict:
    s = iris.structure(structure_id)
    activity = g.value(s, PROV.wasGeneratedBy)
    plan = next((p for a in g.objects(activity, PROV.qualifiedAssociation) for p in g.objects(a, PROV.hadPlan)), None)
    sources = {o for o in g.objects(s, PROV.wasDerivedFrom)} | set(g.objects(activity, PROV.used))
    return {
        "agents": sorted(({
            "id": _id(a, "agent"),
            "kind": next((AGENT_KIND_OF[str(t)] for t in g.objects(a, RDF.type) if str(t) in AGENT_KIND_OF), None),
            "name": _text(g, a, RDFS.label),
            "version": _text(g, a, KS.softwareVersion),
        } for a in g.objects(activity, PROV.wasAssociatedWith)), key=lambda a: a["id"]),
        "plan": None if plan is None else {
            "id": _id(plan, "plan"), "label": _text(g, plan, RDFS.label), "text": _text(g, plan, KS.planText)},
        "parameters": dict(sorted((str(g.value(p, KS.parameterName)), _number(g.value(p, KS.parameterValue)))
                                  for p in g.objects(activity, KS.hasParameter))),
        "inputs": sorted((_source(g, x) for x in sources if _id(x, "source")), key=lambda i: i["id"]),
        "derived_from": sorted(x for x in (_id(o, "structure") for o in g.objects(s, PROV.wasDerivedFrom)) if x),
        "started_at": _utc(g.value(activity, PROV.startedAtTime)),
        "ended_at": _utc(g.value(activity, PROV.endedAtTime)),
    }


def _source(g: Graph, source: URIRef) -> dict:
    return {
        "id": _id(source, "source"),
        "label": _text(g, source, RDFS.label),
        "location": _text(g, source, KS.location),
        "sha256": _text(g, source, KS.sha256),
        "response_dataset": (source, RDF.type, KS.ResponseDataset) in g,
        "respondents": _number(g.value(source, KS.respondentCount)),
    }


# --------------------------------------------------------------------------- content

def content(reader: Reader, structure_id: str) -> dict:
    """What a structure says. The keys besides `id` and `kind` depend on the kind:

      q_matrix               items, competencies, cells (rows of 1, 0 or None for unknown)
      prerequisite_relation  level ("item" or "competency"), nodes, pairs as the source states
                             them, and direct: the Hasse diagram, the links to draw
      knowledge_space        items, states (0/1 rows over items)
      learning_progression   competencies, links {from, relation, to}
      competency_mapping     links {competency, match, counterpart, status, rationale}
    """
    summary, _ = _described(reader, structure_id)
    kind = summary["kind"]
    head = {"id": structure_id, "kind": kind}
    if kind == "q_matrix":
        qm = from_graph(reader.select, structure_id)
        return {**head, "items": list(qm.items), "competencies": list(qm.competencies),
                "cells": [list(row) for row in qm.cells]}
    if kind == "prerequisite_relation":
        nodes, links = relation_from_graph(reader.select, structure_id)
        pairs = {(short(a), short(b)) for a, b in links}
        return {**head, "level": "item" if summary["test"] else "competency", "nodes": sorted(map(short, nodes)),
                "pairs": _pairs(pairs), "direct": _pairs(hasse(pairs))}
    if kind == "knowledge_space":
        return {**head, **space_payload(reader.select, structure_id)}

    s = iris.structure(structure_id)
    g = reader.graph(s)
    if kind == "learning_progression":
        links = [{"from": short(a), "relation": names[0], "to": short(b)}
                 for p, names in LINKS.items() for a, b in g.subject_objects(p)]
        return {**head, "competencies": sorted(short(c) for c in g.objects(s, KS.coversCompetency)),
                "links": sorted(links, key=lambda x: (x["from"], x["relation"], x["to"]))}
    return {**head, "links": _mapping_links(g)}


def _pairs(links) -> list[list[str]]:
    return sorted([a, b] for a, b in links)


def _mapping_links(g: Graph) -> list[dict]:
    """SKOS links of a mapping; status and rationale when the mapping records them."""
    reviewed = {(g.value(st, RDF.subject), g.value(st, RDF.predicate), g.value(st, RDF.object)): st
                for st in g.subjects(RDF.type, RDF.Statement)}
    links = []
    for iri, match in MATCHES.items():
        for a, b in g.subject_objects(URIRef(iri)):
            st = reviewed.get((a, URIRef(iri), b))
            links.append({"competency": short(a), "match": match, "counterpart": short(b),
                          "status": _text(g, st, KS.reviewStatus) if st is not None else None,
                          "rationale": _text(g, st, SKOS.note) if st is not None else None})
    return sorted(links, key=lambda x: (x["competency"], x["counterpart"], x["match"]))


# --------------------------------------------------------------------------- provenance chains (CQ4, CQ5)

def _derivations(reader: Reader) -> dict[str, set[str]]:
    edges = defaultdict(set)
    for row in reader.select(f"SELECT DISTINCT ?s ?o WHERE {{ GRAPH ?g {{ ?s <{PROV.wasDerivedFrom}> ?o }} }}"):
        edges[row["s"]].add(row["o"])
    return edges


def _ancestors(edges: dict[str, set[str]], start: str) -> set[str]:
    found, todo = set(), [start]
    while todo:
        for parent in edges.get(todo.pop(), ()):
            if parent not in found:
                found.add(parent)
                todo.append(parent)
    return found


def lineage(reader: Reader, structure_id: str) -> dict:
    """Everything a structure derives from, directly or not, as a graph to draw.

    Nodes are named "structure/{id}" or "source/{id}", because the two kinds of id are
    independent. An edge points from a structure to what it was derived from.
    """
    _described(reader, structure_id)                                # NotFound if there is none
    start = str(iris.structure(structure_id))
    edges = _derivations(reader)
    nodes = {start} | _ancestors(edges, start)
    described: dict[str, dict] = {}
    for row in reader.select(f"""SELECT DISTINCT ?x ?type ?label WHERE {{
            VALUES ?type {{ {STRUCTURE_VALUES} <{KS.ResponseDataset}> <{PROV.Entity}> }}
            GRAPH ?g {{ ?x a ?type . OPTIONAL {{ ?x <{RDFS.label}> ?label }} }} }}"""):
        if row["x"] in nodes:
            described[row["x"]] = row

    def name(iri: str) -> str:
        return iri.removeprefix(iris.DATA)

    def node(iri: str) -> dict:
        row = described.get(iri, {})
        type_ = row.get("type")
        kind = KIND_OF.get(type_) or ("response_dataset" if type_ == str(KS.ResponseDataset) else "source")
        return {"node": name(iri), "kind": kind, "label": row.get("label")}

    return {
        "structure": structure_id,
        "nodes": sorted((node(iri) for iri in nodes), key=lambda n: n["node"]),
        "edges": sorted(({"from": name(a), "to": name(b)} for a in nodes for b in edges.get(a, ())),
                        key=lambda e: (e["from"], e["to"])),
    }


def response_datasets(reader: Reader, *, sha256: str | None = None) -> list[dict]:
    """Response datasets, each with the structures derived from it, directly or through another structure.

    `sha256` finds the dataset of one response file: the hash of its bytes, which the KST
    platform records for the same file.
    """
    datasets: dict[str, dict] = {}
    for row in reader.select(f"""SELECT DISTINCT ?d ?label ?location ?sha256 ?respondents WHERE {{
            GRAPH ?g {{ ?d a <{KS.ResponseDataset}> .
                OPTIONAL {{ ?d <{RDFS.label}> ?label }} OPTIONAL {{ ?d <{KS.location}> ?location }}
                OPTIONAL {{ ?d <{KS.sha256}> ?sha256 }} OPTIONAL {{ ?d <{KS.respondentCount}> ?respondents }} }} }}"""):
        datasets.setdefault(row["d"], row)
    edges = _derivations(reader)
    ancestors = {s: _ancestors(edges, s) for s in edges}
    result = []
    for iri, row in datasets.items():
        if sha256 is not None and row.get("sha256") != sha256:
            continue
        result.append({
            "id": _id(iri, "source"), "label": row.get("label"), "location": row.get("location"),
            "sha256": row.get("sha256"), "respondents": int(row["respondents"]) if "respondents" in row else None,
            "structures": sorted(({"id": _id(s, "structure"), "derivation": "direct" if iri in edges[s] else "indirect"}
                                  for s, found in ancestors.items() if iri in found), key=lambda x: x["id"]),
        })
    return sorted(result, key=lambda d: d["id"])


# --------------------------------------------------------------------------- comparison (CQ2, CQ3)

def compare(reader: Reader, reference: str, candidates: list[str], *, mode: str = "closure") -> dict:
    """Each candidate against the reference: the measures of ksgraph/compare.py, and what differs.

    `mode` matters for prerequisite relations only (closure, hasse or lenient).
    """
    if not candidates:
        raise CatalogError("give at least one candidate")
    summaries = {sid: _described(reader, sid)[0] for sid in dict.fromkeys([reference, *candidates])}
    first = summaries[reference]
    kind = first["kind"]
    if kind not in COMPARABLE:
        raise CatalogError(f"{reference} is a {kind.replace('_', ' ')}; only Q-matrices, prerequisite relations "
                           f"and knowledge spaces can be compared")
    for sid, other in summaries.items():
        if other["kind"] != kind:
            raise CatalogError(f"{sid} is a {other['kind'].replace('_', ' ')} and {reference} a {kind.replace('_', ' ')}")
        # Ids of items and competencies are local to their test and scheme: "a" of one test is not "a" of another.
        for what in ("test", "scheme"):
            if other[what] != first[what]:
                raise CompareError(f"{reference} and {sid} belong to different {what}s "
                                   f"({first[what]}, {other[what]}); map them first")
    loaded = {sid: load_comparable(reader.select, sid, kind) for sid in summaries}
    results = []
    for sid in candidates:
        measures = compare_loaded(kind, loaded[reference], loaded[sid], mode).as_dict()
        measures.pop("mode", None)
        results.append({"candidate": sid, "measures": measures,
                        "differences": _differences(kind, loaded[reference], loaded[sid], mode)})
    return {"reference": reference, "kind": kind, "mode": mode if kind == "prerequisite_relation" else None,
            "results": results}


def _differences(kind: str, reference, candidate, mode: str) -> dict:
    """What the measures count as errors (fp and fn). Cells unknown in either Q-matrix are not compared."""
    if kind == "q_matrix":
        return {"cells": [{"item": i, "competency": c, "reference": v, "candidate": candidate[(i, c)]}
                          for (i, c), v in sorted(reference.items())
                          if None not in (v, candidate[(i, c)]) and v != candidate[(i, c)]]}
    if kind == "prerequisite_relation":
        sides = relation_differences(reference[1], candidate[1], mode)
        only_reference, only_candidate = ([[short(a), short(b)] for a, b in side] for side in sides)
    else:
        ref, cand = ({frozenset(state) for state in x[1]} for x in (reference, candidate))
        only_reference, only_candidate = ([sorted(state) for state in side] for side in (ref - cand, cand - ref))
    return {"only_reference": sorted(only_reference), "only_candidate": sorted(only_candidate)}


# --------------------------------------------------------------------------- tests and schemes

def tests(reader: Reader) -> list[dict]:
    """Every test, with the number of its items."""
    rows = reader.select(f"""SELECT ?x ?member WHERE {{ GRAPH ?x {{ ?x a <{KS.Test}> . ?x <{KS.hasItem}> ?member }} }}""")
    return _owners(reader, rows, "test", RDFS.label, KS.Test, "items")


def schemes(reader: Reader) -> list[dict]:
    """Every competency scheme, with the number of its competencies."""
    rows = reader.select(f"""SELECT ?x ?member WHERE {{
        GRAPH ?x {{ ?x a <{KS.CompetencyScheme}> . ?member <{SKOS.inScheme}> ?x }} }}""")
    return _owners(reader, rows, "scheme", SKOS.prefLabel, KS.CompetencyScheme, "competencies")


def _owners(reader: Reader, rows: list[dict], kind: str, label, cls, members: str) -> list[dict]:
    count: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        count[row["x"]].add(row["member"])
    labels: dict[str, str] = {}
    for row in reader.select(f"SELECT ?x ?label WHERE {{ GRAPH ?x {{ ?x a <{cls}> ; <{label}> ?label }} }}"):
        labels[row["x"]] = min(row["label"], labels.get(row["x"], row["label"]))
    return [{"id": _id(x, kind), "label": labels.get(x), members: len(count[x])} for x in sorted(count)]


def test(reader: Reader, test_id: str) -> dict:
    """A test with its items and their texts."""
    t = iris.test(iris.local(test_id, "test id"))
    g = reader.graph(t)
    if (t, RDF.type, KS.Test) not in g:
        raise NotFound(f"no test {test_id!r}")
    items = [{"id": short(i), "text": _text(g, i, KS.text)} for i in g.objects(t, KS.hasItem)]
    return {"id": test_id, "label": _text(g, t, RDFS.label), "items": sorted(items, key=lambda i: i["id"])}


def scheme(reader: Reader, scheme_id: str) -> dict:
    """A competency scheme with its competencies."""
    k = iris.scheme(iris.local(scheme_id, "scheme id"))
    g = reader.graph(k)
    if (k, RDF.type, KS.CompetencyScheme) not in g:
        raise NotFound(f"no competency scheme {scheme_id!r}")
    return {"id": scheme_id, "label": _text(g, k, SKOS.prefLabel),
            "competencies": sorted((_competency(g, c) for c in g.subjects(SKOS.inScheme, k)), key=lambda c: c["id"])}


def _competency(g: Graph, competency: URIRef) -> dict:
    return {
        "id": short(competency),
        "label": _text(g, competency, SKOS.prefLabel),
        "definition": _text(g, competency, SKOS.definition),
        "notation": _text(g, competency, SKOS.notation),
        "url": _text(g, competency, RDFS.seeAlso),
    }


# --------------------------------------------------------------------------- counterparts (CQ6)

def counterparts(reader: Reader, scheme_id: str) -> dict:
    """The scheme's competencies with their counterparts in other schemes, and how those are related there.

    Every competency is listed, also without a counterpart. `links` are the direct links of
    the counterpart in the structures over its own scheme (a learning progression or a
    prerequisite relation); `mapped_from` names this scheme's competencies that are mapped to
    the other end of the link, which shows the link in the scheme's own terms.
    """
    own = scheme(reader, scheme_id)
    everything = structures(reader, scheme=scheme_id)
    found: dict[str, list[dict]] = defaultdict(list)
    for mapping in (s for s in everything if s["kind"] == "competency_mapping" and s["from_scheme"] == scheme_id):
        target = mapping["to_scheme"]
        standards = {c["id"]: c for c in scheme(reader, target)["competencies"]}
        links = _mapping_links(reader.graph(iris.structure(mapping["id"])))
        mapped = defaultdict(set)
        for link in links:
            mapped[link["counterpart"]].add(link["competency"])
        neighbours = defaultdict(set)
        for s in structures(reader, scheme=target):
            if s["kind"] in ("learning_progression", "prerequisite_relation"):
                g = reader.graph(iris.structure(s["id"]))
                for p, (forward, backward) in LINKS.items():
                    for a, b in g.subject_objects(p):
                        neighbours[short(a)].add((forward, short(b), s["id"]))
                        neighbours[short(b)].add((backward, short(a), s["id"]))
        for link in links:
            found[link["competency"]].append({
                "mapping": mapping["id"], "scheme": target, "match": link["match"],
                "status": link["status"], "rationale": link["rationale"],
                "counterpart": standards.get(link["counterpart"], {"id": link["counterpart"]}),
                "links": [{"relation": relation, "competency": standards.get(other, {"id": other}),
                           "mapped_from": sorted(mapped[other]), "structure": sid}
                          for relation, other, sid in sorted(neighbours[link["counterpart"]])],
            })
    return {"scheme": scheme_id, "label": own["label"],
            "competencies": [{**c, "counterparts": found[c["id"]]} for c in own["competencies"]]}
