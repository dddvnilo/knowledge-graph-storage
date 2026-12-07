"""Check the handoff from the CSV importer to the graph with both demo inputs."""

import json

import pytest
from rdflib import Dataset, Graph
from rdflib.namespace import PROV, RDF, SKOS

from ingest.qmatrix_csv import main as prepare_csv
from ksgraph import iris
from ksgraph.checks import check
from ksgraph.content import graph_of_test, q_matrix_graph
from ksgraph.export import dataset_select
from ksgraph.provenance import Provenance, Structure, meta_graph
from ksgraph.qmatrix import QMatrix, from_graph, from_package, package_notes, package_source_labels
from ksgraph.store import REPO_ROOT
from ksgraph.trig import to_trig

EXAMPLES = REPO_ROOT / "examples" / "ingest" / "qmatrix"


@pytest.mark.parametrize(
    ("source", "structure_id", "agent_id", "cells"),
    [
        ("expert", "qm-demo-csv-expert-v1", "expert-demo-01", ((1, 0), (1, 1), (1, None))),
        ("llm", "qm-demo-csv-llm-r1", "llm-demo-01", ((1, 0), (1, 0), (1, 1))),
    ],
    ids=["expert", "llm"],
)
def test_csv_importer_package_reads_back_from_rdf(tmp_path, source, structure_id, agent_id, cells):
    package_path = tmp_path / f"{source}-package.json"
    assert prepare_csv([
        "--input", str(EXAMPLES / f"{source}.csv"),
        "--metadata", str(EXAMPLES / f"{source}.metadata.json"),
        "--output", str(package_path),
    ]) == 0

    package = json.loads(package_path.read_text(encoding="utf-8"))
    qm = from_package(package)
    item_labels, competency_labels = package_source_labels(package)
    content = q_matrix_graph(
        qm.structure_id, qm.test_id, qm.scheme_id, qm.items, qm.competencies, qm.cells,
        notes=package_notes(package), item_labels=item_labels, competency_labels=competency_labels, lang="sr",
    )
    info = package["structure"]
    structure = Structure(
        qm.structure_id, info["type"], test_id=qm.test_id, scheme_id=qm.scheme_id,
        version=info["version"], run=info["run"], revision_of=info["revision_of"],
    )
    metadata = meta_graph(structure, Provenance.from_package(package["provenance"], lang="sr"))

    # The RDF model expects the test and competency scheme to define the matrix's scope.
    test = graph_of_test(qm.test_id, qm.items)
    scheme = Graph(identifier=iris.scheme(qm.scheme_id))
    scheme.add((scheme.identifier, RDF.type, iris.KS.CompetencyScheme))
    for competency in qm.competencies:
        node = iris.competency(qm.scheme_id, competency)
        scheme.add((node, RDF.type, iris.KS.Competency))
        scheme.add((node, SKOS.inScheme, scheme.identifier))

    dataset = Dataset()
    dataset.parse(data=to_trig([test, scheme, content, metadata]), format="trig")
    assert check(dataset) == []
    assert from_graph(dataset_select(dataset), structure_id) == QMatrix(
        structure_id, "demo-fractions-csv", "demo-fractions-csv-skills",
        ("z1", "z2", "z3"), ("sabiranje", "skracivanje"), cells,
    )
    assert (iris.structure(structure_id), PROV.wasAttributedTo, iris.agent(agent_id)) in dataset.graph(
        iris.meta(structure_id)
    )
