"""IRIs of the data model (ontology/README.md, section IRIs).

The base https://example.org/ is a placeholder until the real namespace is chosen
(docs/decisions.md); in Python code it appears only here. Local ids match
[A-Za-z0-9][A-Za-z0-9._-]* and never contain '/', so the hierarchical IRIs below cannot
collide: `z1` of test T1 and `z1` of test T2 are different items.

Use the functions through the module (`iris.test("T1")`): a function named `test`
imported into a test module would look like a test to pytest.
"""

from __future__ import annotations

import re

from rdflib import Namespace, URIRef

BASE = "https://example.org/"
KS = Namespace(BASE + "ks#")
DATA = BASE + "data/"

ID = r"[A-Za-z0-9][A-Za-z0-9._-]*"
LOCAL_ID = re.compile(rf"^{ID}$")
ITEM = re.compile(rf"^{re.escape(DATA)}test/({ID})/item/({ID})$")
COMPETENCY = re.compile(rf"^{re.escape(DATA)}scheme/({ID})/competency/({ID})$")

# Kinds of IRI that are `{DATA}{kind}/{id}`.
FLAT_KINDS = ("structure", "meta", "closure", "agent", "plan", "activity", "source")


class IdError(ValueError):
    """A local id that cannot be used in an IRI."""


def local(value: str, what: str = "id") -> str:
    """Return `value` if it is a valid local id, otherwise raise IdError."""
    if not isinstance(value, str) or not LOCAL_ID.match(value):
        raise IdError(f"{what} {value!r} is not a valid local id ([A-Za-z0-9][A-Za-z0-9._-]*)")
    return value


def _flat(kind: str, id: str) -> URIRef:
    return URIRef(f"{DATA}{kind}/{local(id, f'{kind} id')}")


def test(test_id: str) -> URIRef:
    return _flat("test", test_id)


def item(test_id: str, item_id: str) -> URIRef:
    return URIRef(f"{test(test_id)}/item/{local(item_id, 'item id')}")


def scheme(scheme_id: str) -> URIRef:
    return _flat("scheme", scheme_id)


def competency(scheme_id: str, competency_id: str) -> URIRef:
    return URIRef(f"{scheme(scheme_id)}/competency/{local(competency_id, 'competency id')}")


def structure(id: str) -> URIRef:
    """The structure, which is also the IRI of its content graph."""
    return _flat("structure", id)


def meta(id: str) -> URIRef:
    return _flat("meta", id)


def closure(id: str) -> URIRef:
    return _flat("closure", id)


def agent(id: str) -> URIRef:
    return _flat("agent", id)


def plan(id: str) -> URIRef:
    return _flat("plan", id)


def activity(id: str) -> URIRef:
    return _flat("activity", id)


def source(id: str) -> URIRef:
    return _flat("source", id)


def local_id(iri: str, kind: str) -> str | None:
    """The local id of `iri` if it is a `{DATA}{kind}/{id}` IRI, e.g. ("…/structure/qm-1", "structure")."""
    prefix = f"{DATA}{kind}/"
    if not str(iri).startswith(prefix):
        return None
    rest = str(iri)[len(prefix):]
    return rest if LOCAL_ID.match(rest) else None


def parse_item(iri: str) -> tuple[str, str] | None:
    """(test id, item id) of an item IRI, or None if `iri` is not one."""
    match = ITEM.match(str(iri))
    return (match.group(1), match.group(2)) if match else None


def parse_competency(iri: str) -> tuple[str, str] | None:
    """(scheme id, competency id) of a competency IRI, or None if `iri` is not one."""
    match = COMPETENCY.match(str(iri))
    return (match.group(1), match.group(2)) if match else None
