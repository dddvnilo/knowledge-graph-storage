"""Content graphs of tests, competency schemes and structures (ontology/README.md, sections Named
graphs and Structures).

Every function checks its input and raises ContentError instead of writing a structure the
model does not allow. Blank nodes (knowledge states) get ids derived from the structure id,
in a fixed order, so that the TriG written from them does not change between runs.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from rdflib import BNode, Graph, Literal
from rdflib.namespace import RDF, RDFS, SKOS

from . import iris
from .checks import closure
from .iris import KS


class ContentError(ValueError):
    """The structure is not what its type requires."""


def _items(structure_id: str, items: Sequence[str]) -> list[str]:
    if not items:
        raise ContentError(f"{structure_id}: a structure needs at least one item")
    if len(set(items)) != len(items):
        raise ContentError(f"{structure_id}: item ids repeat")
    for item in items:
        iris.local(item, "item id")
    return list(items)


def _per_id(owner: str, what: str, values: Mapping[str, str] | None, known: Sequence[str],
            lang: str | None) -> dict[str, str]:
    values = {k: v for k, v in (values or {}).items() if v}
    unknown = sorted(set(values) - set(known))
    if unknown:
        raise ContentError(f"{owner}: {what} for unknown ids {unknown}")
    if values and not lang:
        raise ContentError(f"{owner}: {what} need a language")
    return values


def graph_of_test(test_id: str, items: Sequence[str], *, label: str | None = None, lang: str | None = None,
                  texts: Mapping[str, str] | None = None, labels: Mapping[str, str] | None = None) -> Graph:
    """The graph `test:{id}` with the given items. Each item's rdfs:label is its id.

    `texts` (ks:text) and `labels` (an rdfs:label besides the id) map item ids to text in
    `lang`. A test graph may be written by several files, each with the items it needs; the
    store merges them and check_rdf makes sure the descriptions agree.
    """
    items = _items(test_id, items)
    texts = _per_id(test_id, "item texts", texts, items, lang)
    labels = _per_id(test_id, "item labels", labels, items, lang)
    t = iris.test(test_id)
    g = Graph(identifier=t)
    g.add((t, RDF.type, KS.Test))
    if label:
        g.add((t, RDFS.label, Literal(label, lang=lang)))
    for item in items:
        i = iris.item(test_id, item)
        g.add((t, KS.hasItem, i))
        g.add((i, RDF.type, KS.Item))
        g.add((i, RDFS.label, Literal(item)))
        if item in labels:
            g.add((i, RDFS.label, Literal(labels[item], lang=lang)))
        if item in texts:
            g.add((i, KS.text, Literal(texts[item], lang=lang)))
    return g


def competency_scheme_graph(scheme_id: str, competencies: Sequence[str], *, label: str | None = None,
                            labels: Mapping[str, str] | None = None,
                            definitions: Mapping[str, str] | None = None, lang: str | None = None) -> Graph:
    """The graph `scheme:{id}` with the given competencies (SKOS, as in ontology/README.md).

    `labels` (skos:prefLabel) and `definitions` (skos:definition) map competency ids to
    text in `lang`. Like a test graph, a scheme graph may be written by several files.
    """
    if not competencies or len(set(competencies)) != len(competencies):
        raise ContentError(f"{scheme_id}: competency ids must be given, each once")
    for c in competencies:
        iris.local(c, "competency id")
    labels = _per_id(scheme_id, "competency labels", labels, competencies, lang)
    definitions = _per_id(scheme_id, "competency definitions", definitions, competencies, lang)
    s = iris.scheme(scheme_id)
    g = Graph(identifier=s)
    g.add((s, RDF.type, KS.CompetencyScheme))
    if label:
        g.add((s, SKOS.prefLabel, Literal(label, lang=lang)))
    for c in competencies:
        node = iris.competency(scheme_id, c)
        g.add((node, RDF.type, KS.Competency))
        g.add((node, SKOS.inScheme, s))
        if c in labels:
            g.add((node, SKOS.prefLabel, Literal(labels[c], lang=lang)))
        if c in definitions:
            g.add((node, SKOS.definition, Literal(definitions[c], lang=lang)))
    return g


def prerequisite_relation_graphs(structure_id: str, test_id: str, items: Sequence[str],
                                 pairs: Sequence[Sequence[str]]) -> tuple[Graph, Graph]:
    """Content graph `struct:{id}` (links as given) and closure graph `closure:{id}`.

    A pair (a, b) means a is a prerequisite of b: whoever masters b also masters a.
    """
    items = _items(structure_id, items)
    known = set(items)
    links = set()
    for pair in pairs:
        if len(pair) != 2:
            raise ContentError(f"{structure_id}: a pair needs two items, got {list(pair)}")
        a, b = pair
        if a not in known or b not in known:
            raise ContentError(f"{structure_id}: pair ({a}, {b}) refers to an item that is not covered")
        if a == b:
            raise ContentError(f"{structure_id}: reflexive pair ({a}, {a}); the model stores no reflexive links")
        links.add((a, b))

    s = iris.structure(structure_id)
    content = Graph(identifier=s)
    for item in items:
        content.add((s, KS.coversItem, iris.item(test_id, item)))
    for a, b in links:
        content.add((iris.item(test_id, a), KS.prerequisiteOf, iris.item(test_id, b)))
    closed = Graph(identifier=iris.closure(structure_id))
    for a, b in closure(links):
        closed.add((iris.item(test_id, a), KS.prerequisiteOf, iris.item(test_id, b)))
    return content, closed


@dataclass(frozen=True)
class CellNote:
    """What a source says about one Q-matrix cell besides its value."""

    confidence: float | Decimal | None = None   # between 0 and 1
    rationale: str | None = None


def q_matrix_graph(structure_id: str, test_id: str, scheme_id: str, items: Sequence[str],
                   competencies: Sequence[str], cells: Sequence[Sequence[int | None]], *,
                   notes: Mapping[tuple[str, str], CellNote] | None = None,
                   item_labels: Mapping[str, str] | None = None,
                   competency_labels: Mapping[str, str] | None = None,
                   lang: str | None = None) -> Graph:
    """Content graph `struct:{id}` of a Q-matrix.

    `cells` has one row per item and one column per competency: 1, 0, or None for unknown.
    A cell with value 1 is `item ks:requires competency`; a cell with 0 is the absence of that
    triple inside the declared scope; an unknown cell, and a cell with a note (keyed by
    (item, competency)), is one ks:QEntry. `item_labels` / `competency_labels` are the labels
    used in the source (ks:sourceLabel); `lang` is the language of the rationales.
    """
    items = _items(structure_id, items)
    if not competencies or len(set(competencies)) != len(competencies):
        raise ContentError(f"{structure_id}: competency ids must be given, each once")
    for c in competencies:
        iris.local(c, "competency id")
    if len(cells) != len(items) or any(len(row) != len(competencies) for row in cells):
        raise ContentError(f"{structure_id}: the matrix must have {len(items)} rows of {len(competencies)} cells")
    value = {}
    for item, row in zip(items, cells):
        for c, v in zip(competencies, row):
            if v not in (0, 1, None) or isinstance(v, bool):
                raise ContentError(f"{structure_id}: cell {item} / {c} is {v!r}; expected 1, 0 or None")
            value[(item, c)] = v
    notes = dict(notes or {})
    for (item, c), note in notes.items():
        if (item, c) not in value:
            raise ContentError(f"{structure_id}: a note for {item} / {c}, which is not a cell of the matrix")
        if note.confidence is None and not note.rationale:
            raise ContentError(f"{structure_id}: the note for {item} / {c} has neither confidence nor rationale")
        if note.confidence is not None:
            try:
                ok = 0 <= Decimal(str(note.confidence)) <= 1
            except InvalidOperation:
                ok = False
            if not ok:
                raise ContentError(f"{structure_id}: confidence {note.confidence!r} for {item} / {c} "
                                   f"is not a number between 0 and 1")
    for kind, labels, known in (("item", item_labels, set(items)), ("competency", competency_labels,
                                                                     set(competencies))):
        unknown = set(labels or {}) - known
        if unknown:
            raise ContentError(f"{structure_id}: source labels for unknown {kind} ids {sorted(unknown)}")

    s = iris.structure(structure_id)
    item_iri = {i: iris.item(test_id, i) for i in items}
    comp_iri = {c: iris.competency(scheme_id, c) for c in competencies}
    g = Graph(identifier=s)
    for i in items:
        g.add((s, KS.coversItem, item_iri[i]))
    for c in competencies:
        g.add((s, KS.coversCompetency, comp_iri[c]))
    for (i, c), v in value.items():
        if v == 1:
            g.add((item_iri[i], KS.requires, comp_iri[c]))
    entries = sorted(cell for cell, v in value.items() if v is None or cell in notes)
    for n, (i, c) in enumerate(entries):
        entry = BNode(f"{structure_id}.entry.{n}")
        g.add((entry, RDF.type, KS.QEntry))
        g.add((entry, KS.item, item_iri[i]))
        g.add((entry, KS.competency, comp_iri[c]))
        g.add((entry, KS.value, {1: KS.Required, 0: KS.NotRequired, None: KS.Unknown}[value[(i, c)]]))
        note = notes.get((i, c))
        if note and note.confidence is not None:
            g.add((entry, KS.confidence, Literal(Decimal(str(note.confidence)))))
        if note and note.rationale:
            g.add((entry, KS.rationale, Literal(note.rationale, lang=lang)))
    for labels, iri_of in ((item_labels, item_iri), (competency_labels, comp_iri)):
        for key, label in (labels or {}).items():
            g.add((iri_of[key], KS.sourceLabel, Literal(label)))
    return g


def knowledge_space_graph(structure_id: str, test_id: str, items: Sequence[str],
                          states: Sequence[Sequence[int]]) -> Graph:
    """Content graph `struct:{id}` of a knowledge space, its states listed explicitly.

    `states` are 0/1 rows over `items`. A knowledge space contains the empty and the full
    state and is closed under union; anything else is rejected.
    """
    items = _items(structure_id, items)
    family = set()
    for row in states:
        if len(row) != len(items) or any(v not in (0, 1) for v in row):
            raise ContentError(f"{structure_id}: state {list(row)} is not a 0/1 row over {len(items)} items")
        state = frozenset(item for item, v in zip(items, row) if v == 1)
        if state in family:
            raise ContentError(f"{structure_id}: state {sorted(state)} is listed twice")
        family.add(state)
    if frozenset() not in family or frozenset(items) not in family:
        raise ContentError(f"{structure_id}: a knowledge space contains the empty and the full state")
    for k in family:
        for m in family:
            if k | m not in family:
                raise ContentError(f"{structure_id}: not closed under union: {sorted(k)} ∪ {sorted(m)} "
                                   f"is not a state, so this is not a knowledge space")

    s = iris.structure(structure_id)
    g = Graph(identifier=s)
    for item in items:
        g.add((s, KS.coversItem, iris.item(test_id, item)))
    for n, state in enumerate(sorted(family, key=lambda k: (len(k), sorted(k)))):
        node = BNode(f"{structure_id}.state.{n}")
        g.add((s, KS.hasState, node))
        g.add((node, RDF.type, KS.KnowledgeState))
        for item in sorted(state):
            g.add((node, KS.containsItem, iris.item(test_id, item)))
    return g
