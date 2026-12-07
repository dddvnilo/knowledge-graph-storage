"""IRIs of the data model (ksgraph/iris.py)."""

import pytest
from rdflib import URIRef

from ksgraph import iris
from ksgraph.iris import IdError


def d(path: str) -> URIRef:
    return URIRef("https://example.org/data/" + path)


def test_iri_patterns_of_ontology_readme():
    assert iris.test("T1") == d("test/T1")
    assert iris.item("T1", "z1") == d("test/T1/item/z1")
    assert iris.scheme("K-T1") == d("scheme/K-T1")
    assert iris.competency("K-T1", "add") == d("scheme/K-T1/competency/add")
    assert iris.structure("qm-expert-T1-v1") == d("structure/qm-expert-T1-v1")
    assert iris.meta("x") == d("meta/x") and iris.closure("x") == d("closure/x")
    assert iris.agent("daks") == d("agent/daks") and iris.plan("p") == d("plan/p")
    assert iris.activity("a") == d("activity/a") and iris.source("s") == d("source/s")


def test_items_are_scoped_by_their_test():
    assert iris.item("T1", "z1") != iris.item("T2", "z1")


@pytest.mark.parametrize("bad", ["", "a/b", "-x", ".x", "a b", "č", None])
def test_invalid_local_ids_are_rejected(bad):
    with pytest.raises(IdError):
        iris.item("T1", bad)


def test_local_id_reads_an_iri_back():
    assert iris.local_id(iris.structure("pr-iita-T1"), "structure") == "pr-iita-T1"
    assert iris.local_id(iris.meta("pr-iita-T1"), "structure") is None
    assert iris.local_id(d("structure/a/b"), "structure") is None
