"""Structures from the graph as the KST platform reads them (ksgraph/export.py), on the model example."""

import pytest

from ksgraph.export import ExportError, dataset_select, export, query, sparql_json_rows
from ksgraph.store import MANIFEST, load_dataset


@pytest.fixture(scope="module")
def select():
    return dataset_select(load_dataset(MANIFEST))


def test_relation_as_given(select):
    assert export(select, "pr-iita-T1") == {
        "items": ["z1", "z2", "z3", "z4"],
        "pairs": [["z1", "z2"], ["z1", "z3"], ["z2", "z4"]],
        "relation_form": "as_given",
    }


def test_knowledge_space_with_its_seven_states(select):
    payload = export(select, "ks-iita-T1")
    assert payload["items"] == ["z1", "z2", "z3", "z4"]
    assert payload["states"] == [[0, 0, 0, 0], [1, 0, 0, 0], [1, 0, 1, 0], [1, 1, 0, 0],
                                 [1, 1, 0, 1], [1, 1, 1, 0], [1, 1, 1, 1]]


def test_relation_between_competencies_is_not_a_platform_structure(select):
    with pytest.raises(ExportError, match="no relation with covered items"):
        export(select, "pr-expert-K-T1")


@pytest.mark.parametrize("structure, message", [
    ("qm-expert-T1-v1", "only prerequisite relations and knowledge spaces"),
    ("missing", "no such structure"),
])
def test_other_structures_are_rejected(select, structure, message):
    with pytest.raises(ExportError, match=message):
        export(select, structure)


def test_query_names_only_the_requested_structure():
    text = query("relation", "pr-x")
    assert "VALUES ?structure { <https://example.org/data/structure/pr-x> }" in text
    assert "pr-iita-T1" not in text


def test_virtuoso_json_rows():
    result = {"results": {"bindings": [{"state": {"type": "bnode", "value": "b1"},
                                        "member": {"type": "uri", "value": "urn:x"}}]}}
    assert sparql_json_rows(result) == [{"state": "_:b1", "member": "urn:x"}]
