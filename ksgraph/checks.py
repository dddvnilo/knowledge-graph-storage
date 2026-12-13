"""Rules of the data model that a SPARQL store does not enforce (ontology/README.md).

`check` returns one message per violation; an empty list means the data follows the rules.
A structure is a named graph `{DATA}structure/{id}`; its metadata graph is `{DATA}meta/{id}`.

  closure     every closure graph (ks:closureGraph) is exactly the transitive closure,
              without reflexive links, of the prerequisite links in the structure's content graph
  scope       every requirement, prerequisite, progression link and ks:QEntry in a content graph
              stays inside the scope the structure declares (ks:coversItem, ks:coversCompetency)
  metadata    every structure has its metadata graph, which states exactly one structure type
              and one typed activity (prov:wasGeneratedBy); a prerequisite relation also names its
              closure graph. Only that graph states the structure's type.
  members     covered items are items of the structure's test (ks:forTest, ks:hasItem); covered
              competencies belong to its scheme (ks:usesScheme, skos:inScheme)
  cells       at most one ks:QEntry per Q-matrix cell, with one item, competency and value; the
              value agrees with ks:requires; confidence lies between 0 and 1
  revisions   prov:wasRevisionOf points to a structure of the same type, test and scheme, and is
              accompanied by prov:wasDerivedFrom (the store does no reasoning)
  shared      tests, items, schemes, competencies, agents, plans, activities and sources are
              described the same way in every graph that describes them: one type, one label per
              language, one software version, one plan text, one checksum, ...
"""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal, InvalidOperation

from rdflib import Dataset, Graph, Literal, URIRef
from rdflib.namespace import PROV, RDF, RDFS, SKOS

from . import iris
from .iris import KS

STRUCTURE_CLASSES = {KS.QMatrix, KS.PrerequisiteRelation, KS.KnowledgeSpace,
                     KS.CompetencyMapping, KS.LearningProgression}
CELL_VALUES = {KS.Required, KS.NotRequired, KS.Unknown}

# Namespaces whose resources several graphs describe, and the properties that must have
# one value (per language) across all of them.
SHARED_KINDS = ("test", "scheme", "agent", "plan", "activity", "source")
FUNCTIONAL = (RDF.type, RDFS.label, SKOS.prefLabel, SKOS.definition, SKOS.notation, KS.text,
              KS.softwareVersion, KS.planText, KS.sha256, KS.location, KS.respondentCount)


def closure(pairs: set[tuple]) -> set[tuple]:
    """Transitive closure of a set of (a, b) links, without reflexive links."""
    result = set(pairs)
    while True:
        new = {(a, d) for a, b in result for c, d in result if b == c and a != d} - result
        if not new:
            return result
        result |= new


def check(ds: Dataset) -> list[str]:
    graphs = {g.identifier: g for g in ds.graphs()}
    errors: list[str] = []
    for rule in (_closures, _scopes, _metadata, _members, _cells, _revisions, _shared):
        errors.extend(sorted(rule(ds, graphs)))
    return errors


# --------------------------------------------------------------------------- helpers

def _name(term) -> str:
    """Readable name of a vocabulary term, e.g. ks:Required or prov:wasDerivedFrom."""
    for prefix, ns in (("ks", str(KS)), ("prov", str(PROV)), ("skos", str(SKOS)),
                       ("rdfs", str(RDFS)), ("rdf", str(RDF))):
        if str(term).startswith(ns):
            return f"{prefix}:{str(term)[len(ns):]}"
    return f"<{term}>"


def _structures(graphs: dict) -> dict[URIRef, str]:
    """Content graphs of structures, with their local ids."""
    return {iri: sid for iri in graphs if (sid := iris.local_id(iri, "structure"))}


def _meta(graphs: dict, sid: str) -> Graph | None:
    return graphs.get(iris.meta(sid))


def _types(g: Graph | None, s) -> set:
    return set(g.objects(s, RDF.type)) & STRUCTURE_CLASSES if g is not None else set()


# --------------------------------------------------------------------------- rules

def _closures(ds: Dataset, graphs: dict) -> list[str]:
    errors = []
    empty = Graph()
    for structure, _, closure_iri, _ in ds.quads((None, KS.closureGraph, None, None)):
        stated = {(s, o) for s, o in graphs.get(structure, empty).subject_objects(KS.prerequisiteOf)}
        stored = {(s, o) for s, o in graphs.get(closure_iri, empty).subject_objects(KS.prerequisiteOf)}
        expected = closure(stated)
        if stored != expected:
            def show(pairs):
                return ", ".join(f"<{a}> -> <{b}>" for a, b in sorted(pairs)) or "none"
            errors.append(f"closure of <{structure}>: missing {show(expected - stored)}; "
                          f"unexpected {show(stored - expected)}")
    return errors


def _scopes(ds: Dataset, graphs: dict) -> list[str]:
    errors = []
    structures = {s for s, _, _, _ in ds.quads((None, KS.coversItem, None, None))} | \
                 {s for s, _, _, _ in ds.quads((None, KS.coversCompetency, None, None))}
    for structure in structures:
        g = graphs.get(structure, Graph())
        scope = set(g.objects(structure, KS.coversItem)) | set(g.objects(structure, KS.coversCompetency))
        scoped_links = (KS.requires, KS.prerequisiteOf, KS.buildsTowards)
        sid = iris.local_id(structure, "structure")
        if sid and KS.LearningProgression in _types(_meta(graphs, sid), structure):
            scoped_links += (SKOS.related,)
        links = [(s, p, o) for p in scoped_links for s, o in g.subject_objects(p)]
        for s, p, o in links:
            outside = [x for x in (s, o) if x not in scope]
            if outside:
                errors.append(f"<{structure}>: <{s}> {p.n3()} <{o}> uses "
                              f"{', '.join(f'<{x}>' for x in outside)} outside the declared scope")
        for entry in g.subjects(RDF.type, KS.QEntry):
            outside = [x for p in (KS.item, KS.competency) for x in g.objects(entry, p) if x not in scope]
            if outside:
                errors.append(f"<{structure}>: a ks:QEntry uses "
                              f"{', '.join(f'<{x}>' for x in outside)} outside the declared scope")
    return errors


def _metadata(ds: Dataset, graphs: dict) -> list[str]:
    errors = []
    structures = _structures(graphs)
    for s, sid in structures.items():
        m = _meta(graphs, sid)
        if m is None:
            errors.append(f"<{s}> has no metadata graph <{iris.meta(sid)}>")
            continue
        types = _types(m, s)
        if len(types) != 1:
            found = ", ".join(sorted(_name(t) for t in types)) or "none"
            errors.append(f"<{s}>: its metadata graph must state exactly one structure type; found {found}")
        activities = set(m.objects(s, PROV.wasGeneratedBy))
        if len(activities) != 1:
            errors.append(f"<{s}>: its metadata graph must state exactly one prov:wasGeneratedBy; "
                          f"found {len(activities)}")
        for a in activities:
            if not set(m.objects(a, RDF.type)):
                errors.append(f"<{s}>: activity <{a}> has no type in <{m.identifier}>")
        if KS.PrerequisiteRelation in types and (s, KS.closureGraph, iris.closure(sid)) not in m:
            errors.append(f"<{s}>: a prerequisite relation must name its closure graph "
                          f"<{iris.closure(sid)}> with ks:closureGraph")

    for s, _, t, g in ds.quads((None, RDF.type, None, None)):
        if t not in STRUCTURE_CLASSES:
            continue
        sid = iris.local_id(s, "structure")
        if sid is None or g != iris.meta(sid):
            errors.append(f"<{s}> is typed {_name(t)} in <{g}>; only the structure's own metadata "
                          f"graph states its type")
        elif s not in structures:
            errors.append(f"<{g}> describes <{s}>, which has no content graph")
    return errors


def _members(ds: Dataset, graphs: dict) -> list[str]:
    errors = []
    checks = (
        (KS.coversItem, KS.forTest, "items", "test", lambda x, t: (t, KS.hasItem, x)),
        (KS.coversCompetency, KS.usesScheme, "competencies", "scheme", lambda x, k: (x, SKOS.inScheme, k)),
    )
    for s, sid in _structures(graphs).items():
        m = _meta(graphs, sid)
        if m is None:
            continue                                   # reported by the metadata rule
        content = graphs[s]
        for covers, names, what, owner, membership in checks:
            members = set(content.objects(s, covers))
            if not members:
                continue
            owners = set(m.objects(s, names))
            if len(owners) != 1:
                errors.append(f"<{s}> covers {what}, so its metadata must name exactly one {owner} "
                              f"({_name(names)}); found {len(owners)}")
                continue
            o = owners.pop()
            og = graphs.get(o, Graph())
            missing = sorted(x for x in members if membership(x, o) not in og)
            if missing:
                errors.append(f"<{s}> covers {what} that are not in the {owner} graph <{o}>: "
                              f"{', '.join(f'<{x}>' for x in missing)}")
    return errors


def _cells(ds: Dataset, graphs: dict) -> list[str]:
    errors = []
    for g in graphs.values():
        cells = defaultdict(int)
        for entry in g.subjects(RDF.type, KS.QEntry):
            item, comp, value = (list(g.objects(entry, p)) for p in (KS.item, KS.competency, KS.value))
            if not (len(item) == len(comp) == len(value) == 1):
                errors.append(f"<{g.identifier}>: a ks:QEntry needs exactly one ks:item, ks:competency "
                              f"and ks:value; found {len(item)}, {len(comp)}, {len(value)}")
                continue
            i, c, v = item[0], comp[0], value[0]
            cell = f"<{g.identifier}>: cell <{i}> / <{c}>"
            cells[(i, c)] += 1
            required = (i, KS.requires, c) in g
            if v not in CELL_VALUES:
                errors.append(f"{cell} has value <{v}>; expected ks:Required, ks:NotRequired or ks:Unknown")
            elif (v == KS.Required) != required:
                link = "a" if required else "no"
                errors.append(f"{cell} has {_name(v)} but {link} ks:requires link")
            for confidence in g.objects(entry, KS.confidence):
                try:
                    ok = isinstance(confidence, Literal) and 0 <= Decimal(str(confidence)) <= 1
                except InvalidOperation:
                    ok = False
                if not ok:
                    errors.append(f"{cell} has confidence {confidence}; expected a number between 0 and 1")
        for (i, c), n in cells.items():
            if n > 1:
                errors.append(f"<{g.identifier}>: {n} ks:QEntry nodes for the cell <{i}> / <{c}>; "
                              f"at most one is allowed")
    return errors


def _revisions(ds: Dataset, graphs: dict) -> list[str]:
    errors = []
    for s, _, r, g in ds.quads((None, PROV.wasRevisionOf, None, None)):
        own = graphs[g]
        if (s, PROV.wasDerivedFrom, r) not in own:
            errors.append(f"<{s}> prov:wasRevisionOf <{r}> in <{g}> needs prov:wasDerivedFrom <{r}> "
                          f"as well (the store does no reasoning)")
        rid = iris.local_id(r, "structure")
        previous = _meta(graphs, rid) if rid else None
        if not _types(previous, r):
            errors.append(f"<{s}> is a revision of <{r}>, which is not a structure in the store")
            continue
        for p in (RDF.type, KS.forTest, KS.usesScheme):
            mine, theirs = set(own.objects(s, p)), set(previous.objects(r, p))
            if p == RDF.type:
                mine, theirs = mine & STRUCTURE_CLASSES, theirs & STRUCTURE_CLASSES
            if mine != theirs:
                errors.append(f"<{s}> is a revision of <{r}> but differs in {_name(p)}")
    return errors


def _shared(ds: Dataset, graphs: dict) -> list[str]:
    errors = []
    prefixes = tuple(f"{iris.DATA}{kind}/" for kind in SHARED_KINDS)
    values = defaultdict(set)
    for p in FUNCTIONAL:
        for s, _, o, _ in ds.quads((None, p, None, None)):
            if isinstance(s, URIRef) and str(s).startswith(prefixes):
                values[(s, p, o.language if isinstance(o, Literal) else None)].add(o)
    for (s, p, lang), objects in values.items():
        if len(objects) > 1:
            shown = ", ".join(sorted(o.n3() for o in objects))
            where = f" @{lang}" if lang else ""
            errors.append(f"<{s}> has {len(objects)} different values for {_name(p)}{where}: {shown}; "
                          f"the same IRI must mean the same thing in every graph")
    return errors
