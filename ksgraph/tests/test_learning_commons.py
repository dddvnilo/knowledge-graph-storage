import csv
import shutil

import pytest
from rdflib import Literal, URIRef
from rdflib.namespace import DC, DCTERMS, PROV, RDF, RDFS, SKOS

from ksgraph import iris, learning_commons
from ksgraph.iris import KS
from ksgraph.store import REPO_ROOT, load_dataset

PACKAGE = REPO_ROOT / "examples" / "ingest" / "learning-commons" / "fraction-addition"
OUTPUT = REPO_ROOT / "data" / "learning-commons" / "fraction-addition.trig"
PROGRESSION = "lc-mcm-fraction-addition-v1-17-0"
MAPPING = "cm-tatsuoka-1992-lc-mcm-fractions-v1"
SCHEME = "lc-mcm-fraction-addition"
LOCAL = "tatsuoka-1992-fraction-addition-table2"


def records(name):
    with (PACKAGE / name).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def test_package_regenerates_the_store_file(tmp_path):
    generated = tmp_path / "fraction-addition.trig"
    assert learning_commons.main([str(PACKAGE), "--out", str(generated)]) == 0
    assert generated.read_bytes() == OUTPUT.read_bytes()


def test_loaded_graph_preserves_source_links_and_mapping_status():
    store = load_dataset()
    standards = store.graph(iris.scheme(SCHEME))
    links = store.graph(iris.structure(PROGRESSION))
    mappings = store.graph(iris.structure(MAPPING))
    meta = store.graph(iris.meta(PROGRESSION))
    assert (links.identifier, RDF.type, KS.LearningProgression) in meta
    assert (links.identifier, PROV.wasGeneratedBy, iris.activity(PROGRESSION)) in meta
    for row in records("standards.csv"):
        node = iris.competency(SCHEME, row["lc_id"])
        assert (node, SKOS.notation, Literal(row["code"])) in standards
        assert (node, RDFS.seeAlso, URIRef(row["case_uri"])) in standards
        assert (links.identifier, KS.coversCompetency, node) in links
        assert (node, DCTERMS.license, URIRef(row["license"])) in standards
        assert (node, DC.rights, Literal(row["attribution"])) in standards

    expected_links = set()
    for row in records("relationships.csv"):
        source = iris.competency(SCHEME, row["source_id"])
        target = iris.competency(SCHEME, row["target_id"])
        expected_links.add((source, target))
        evidence = URIRef(f"{links.identifier}/statement/{row['lc_id']}")
        assert (evidence, RDF.subject, source) in links
        assert (evidence, RDF.object, target) in links
        assert (evidence, DCTERMS.license, URIRef(row["license"])) in links
    assert set(links.subject_objects(KS.buildsTowards)) == expected_links
    assert not list(links.triples((None, KS.prerequisiteOf, None)))
    assert (links.identifier, KS.closureGraph, None) not in meta

    for row in records("mappings.csv"):
        source = iris.competency(LOCAL, row["competency_id"])
        if row["status"] == "no_match":
            assert not list(mappings.triples((source, None, None)))
            continue
        target = iris.competency(SCHEME, row["standard_id"])
        assert (source, SKOS[row["match"]], target) in mappings
        evidence = URIRef(f"{mappings.identifier}/statement/{row['competency_id']}/{row['standard_id']}")
        assert (evidence, KS.reviewStatus, Literal(row["status"])) in mappings
        assert (evidence, SKOS.note, Literal(row["rationale"], lang="sr")) in mappings


def test_cq6_returns_one_thematic_link_even_if_the_source_lists_both_directions():
    store = load_dataset()
    links = store.graph(iris.structure(PROGRESSION))
    equivalence = iris.competency(SCHEME, "6189b37a-9eff-5aed-bad5-9e59619fd396")
    addition = iris.competency(SCHEME, "d968d12f-9a8c-5cd8-aee3-f87f496b49cd")
    links.add((equivalence, SKOS.related, addition))
    links.add((addition, SKOS.related, equivalence))
    query = (REPO_ROOT / "queries" / "cq6-learning-commons.rq").read_text(encoding="utf-8")
    a3 = iris.competency(LOCAL, "A3")
    thematic = [row.lcOther for row in store.query(query)
                if row.competency == a3 and row.relation == Literal("relatesTo")]
    assert thematic == [equivalence]


@pytest.mark.parametrize(("name", "old", "new", "error"), [
    ("mappings.csv", "\nA3,", "\nmissing,", "unknown local competency"),
    ("relationships.csv", ",4.NF.A.1,", ",wrong-code,", "mismatched code"),
])
def test_invalid_reference_leaves_the_output_intact(tmp_path, capsys, name, old, new, error):
    package = tmp_path / "input"
    shutil.copytree(PACKAGE, package)
    source = package / name
    original = source.read_text(encoding="utf-8")
    assert old in original
    source.write_text(original.replace(old, new, 1), encoding="utf-8")
    output = tmp_path / OUTPUT.name
    output.write_bytes(b"existing output")
    assert learning_commons.main([str(package), "--out", str(output)]) == 1
    assert error in capsys.readouterr().err
    assert output.read_bytes() == b"existing output"
