"""Q-matrices in one shape (ksgraph/qmatrix.py) and in the graph (ksgraph/content.q_matrix_graph).

The model example holds hand-written Q-matrices that the CQ queries are tested on. The two
packages below carry the same Q-matrices in the shape of a Q-matrix package v0.1 (rows and
columns in source order, labels as in the source file). Turned into graphs, they must give
exactly the hand-written graphs, and read back from the graph, the same matrices: this is the
seam between preparing Q-matrices and everything that uses them.
"""

import copy
import dataclasses

import pytest
from rdflib.compare import graph_diff, isomorphic, to_isomorphic
from rdflib.namespace import RDF

from ksgraph import iris
from ksgraph.checks import check
from ksgraph.content import CellNote, ContentError, q_matrix_graph
from ksgraph.export import dataset_select
from ksgraph.provenance import Provenance, Structure, meta_graph
from ksgraph.qmatrix import (QMatrixError, from_csv, from_graph, from_package, package_notes,
                             package_source_labels, to_csv)
from ksgraph.store import MANIFEST, REPO_ROOT, load_dataset, parse_rdf_file

MODEL = dict(parse_rdf_file(REPO_ROOT / "examples" / "model-example.trig"))
KS = iris.KS

EXPERT_PACKAGE = {
    "schema_version": "0.1",
    "structure": {"id": "qm-expert-T1-v1", "type": "q_matrix", "test_id": "T1", "competency_scheme_id": "K-T1",
                  "version": "v1", "run": None, "revision_of": None},
    "items": [{"id": f"z{n}", "source_label": f"Zadatak {n}"} for n in (1, 2, 3, 4)],
    "competencies": [{"id": "add", "source_label": "K1"}, {"id": "reduce", "source_label": "K2"},
                     {"id": "expand", "source_label": "K3"}],
    "matrix": [[1, 0, 0], [1, 1, 0], [1, 0, 1], [1, 1, None]],
    "provenance": {"origin_type": "expert",
                   "agents": [{"id": "expert-01", "kind": "person", "name": "Expert 01", "version": None}],
                   "plan": None, "parameters": {},
                   "inputs": [{"id": "T1-item-texts", "description": "Item texts of test T1"}],
                   "generated_at": None},
}

LLM_PACKAGE = {
    "schema_version": "0.1",
    "structure": {"id": "qm-llm-T1-r1", "type": "q_matrix", "test_id": "T1", "competency_scheme_id": "K-T1",
                  "version": None, "run": "r1", "revision_of": None},
    "items": [{"id": f"z{n}"} for n in (1, 2, 3, 4)],
    "competencies": [{"id": "add"}, {"id": "reduce"}, {"id": "expand"}],
    "matrix": [[1, 0, 0], [1, 0, 0], [1, 0, 1], [1, 1, 1]],
    "cell_annotations": [{"item_id": "z2", "competency_id": "reduce", "confidence": 0.40,
                          "rationale": "4/6 se može ostaviti neskraćeno."}],
}


def content_of(package, *, lang=None, structure_id=None):
    qm = from_package(package)
    item_labels, competency_labels = package_source_labels(package)
    return q_matrix_graph(structure_id or qm.structure_id, qm.test_id, qm.scheme_id, qm.items, qm.competencies,
                          qm.cells, notes=package_notes(package), item_labels=item_labels,
                          competency_labels=competency_labels, lang=lang)


def expert_meta(structure_id="qm-expert-T1-v1"):
    structure = Structure(structure_id, "q_matrix", test_id="T1", scheme_id="K-T1", version="v1",
                          label="Expert Q-matrix for T1, v1", lang="en")
    return meta_graph(structure, Provenance.from_package(EXPERT_PACKAGE["provenance"], lang="en"))


def assert_matches_model(ours):
    expected = MODEL[str(ours.identifier)]
    if not isomorphic(ours, expected):
        _, only_ours, only_model = graph_diff(to_isomorphic(ours), to_isomorphic(expected))
        pytest.fail("only generated:\n" + only_ours.serialize(format="nt") +
                    "\nonly in model-example:\n" + only_model.serialize(format="nt"))


@pytest.fixture(scope="module")
def select():
    return dataset_select(load_dataset(MANIFEST))


class TestPackagesGiveTheModel:
    def test_expert_package_content_and_metadata(self):
        assert_matches_model(content_of(EXPERT_PACKAGE))
        assert_matches_model(expert_meta())

    def test_annotated_llm_cell(self):
        assert_matches_model(content_of(LLM_PACKAGE, lang="sr"))

    @pytest.mark.parametrize("package", [EXPERT_PACKAGE, LLM_PACKAGE], ids=["expert", "llm"])
    def test_graph_gives_back_the_package_matrix(self, select, package):
        assert from_graph(select, package["structure"]["id"]).same_as(from_package(package))

    def test_round_trip_through_a_store(self):
        """A new Q-matrix written from a package passes every rule and reads back unchanged."""
        ds = load_dataset(MANIFEST)
        for g in (content_of(EXPERT_PACKAGE, structure_id="qm-new"), expert_meta("qm-new")):
            target = ds.graph(g.identifier)
            for t in g:
                target.add(t)
        assert check(ds) == []
        qm = from_graph(dataset_select(ds), "qm-new")
        assert qm.same_as(dataclasses.replace(from_package(EXPERT_PACKAGE), structure_id="qm-new"))


class TestFromGraph:
    def test_rows_and_columns_in_id_order_with_unknown_as_none(self, select):
        qm = from_graph(select, "qm-expert-T1-v1")
        assert (qm.test_id, qm.scheme_id) == ("T1", "K-T1")
        assert qm.items == ("z1", "z2", "z3", "z4") and qm.competencies == ("add", "expand", "reduce")
        assert qm.value("z4", "expand") is None and qm.value("z2", "reduce") == 1

    @pytest.mark.parametrize("structure, message", [
        ("pr-iita-T1", "is a prerequisite relation, not a Q-matrix"),
        ("missing", "no such structure"),
    ])
    def test_other_structures_are_rejected(self, select, structure, message):
        with pytest.raises(QMatrixError, match=message):
            from_graph(select, structure)


class TestCsv:
    def test_unknown_cells_are_an_error_unless_written_as_na(self, select):
        qm = from_graph(select, "qm-expert-T1-v1")
        with pytest.raises(QMatrixError, match="unknown cells z4 / expand"):
            to_csv(qm)
        text = to_csv(qm, unknown="NA")
        assert text.splitlines()[0] == "item,add,expand,reduce"
        assert text.splitlines()[4] == "z4,1,NA,1"
        assert from_csv(text, "qm-expert-T1-v1", "T1", "K-T1") == qm

    def test_complete_matrix(self, select):
        assert to_csv(from_graph(select, "qm-llm-T1-r1")) == "item,add,expand,reduce\nz1,1,0,0\nz2,1,0,0\nz3,1,1,0\nz4,1,1,1\n"

    def test_unexpected_values_are_rejected(self):
        with pytest.raises(QMatrixError, match="cell value '2'"):
            from_csv("item,add\nz1,2\n", "q", "T1", "K-T1")


class TestRejects:
    @pytest.mark.parametrize("change, message", [
        (lambda p: p["matrix"].pop(), "must have 4 rows"),
        (lambda p: p["matrix"][0].__setitem__(0, True), "expected 1, 0 or None"),
        (lambda p: p["cell_annotations"].append({"item_id": "z9", "competency_id": "add", "confidence": 0.5}),
         "a note for z9 / add, which is not a cell"),
        (lambda p: p["cell_annotations"].append({"item_id": "z1", "competency_id": "add"}),
         "neither confidence nor rationale"),
        (lambda p: p["cell_annotations"][0].__setitem__("confidence", 1.5), "is not a number between 0 and 1"),
        (lambda p: p["items"][0].__setitem__("source_label", "Zadatak 1") or p["items"].append({"id": "z1"}),
         "item ids must be given, each once"),
    ])
    def test_content_the_model_does_not_allow(self, change, message):
        package = copy.deepcopy(LLM_PACKAGE)
        change(package)
        with pytest.raises((ContentError, QMatrixError), match=message):
            content_of(package)

    def test_two_annotations_for_one_cell(self):
        package = copy.deepcopy(LLM_PACKAGE)
        package["cell_annotations"].append({"item_id": "z2", "competency_id": "reduce", "confidence": 0.9})
        with pytest.raises(QMatrixError, match="two annotations for the cell z2 / reduce"):
            package_notes(package)

    def test_not_a_package(self):
        with pytest.raises(QMatrixError, match="not a Q-matrix package v0.1"):
            from_package({"structure": {"id": "x"}})

    def test_a_note_on_an_unknown_cell_joins_its_entry(self):
        g = q_matrix_graph("q", "T1", "K-T1", ["z1"], ["add"], [[None]], notes={("z1", "add"): CellNote(0.2)})
        [entry] = g.subjects(RDF.type, KS.QEntry)
        assert (entry, KS.value, KS.Unknown) in g and (entry, KS.confidence, None) in g
