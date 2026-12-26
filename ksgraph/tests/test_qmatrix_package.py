"""Q-matrix packages v0.1 into the graph (ksgraph/qmatrix_package.py).

On the published fraction addition pair, the corrected expert matrix and the six pilot runs: the packages in
examples/ingest/qmatrix/tatsuoka-1992/ and their generated TriG files in data/tatsuoka-1992/.
"""

import csv
import json
import re

import pytest
from rdflib import Literal
from rdflib.namespace import PROV, RDFS, SKOS

from ksgraph import iris, qmatrix_package
from ksgraph.compare import cells_of, compare_qmatrices
from ksgraph.content import ContentError, competency_scheme_graph, graph_of_test
from ksgraph.export import dataset_select
from ksgraph.qmatrix import from_graph, from_package
from ksgraph.qmatrix_package import PackageError, build, graphs, main, read_labels, validate
from ksgraph.store import MANIFEST, REPO_ROOT, load_dataset

SOURCE = REPO_ROOT / "examples" / "ingest" / "qmatrix" / "tatsuoka-1992"
PACKAGES = [SOURCE / "generated" / f"{name}-package.json" for name in ("expert", "llm", "expert-v2")]
PILOT_PACKAGES = sorted((SOURCE / "runs" / "generated").glob("*-package.json"))
DATA = REPO_ROOT / "data" / "tatsuoka-1992"
EXPERT, LLM = "tatsuoka-1992-q-table2-items01-19", "tatsuoka-1992-q-llm-r1"
CORRECTED = f"{EXPERT}-v2"
TEST, SCHEME = "tatsuoka-1992-fraction-addition-items01-19", "tatsuoka-1992-fraction-addition-table2"


def package(n: int = 0) -> dict:
    return json.loads(PACKAGES[n].read_text(encoding="utf-8"))


def write(tmp_path, name: str, data: dict):
    path = tmp_path / name
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


@pytest.fixture(scope="module")
def select():
    return dataset_select(load_dataset(MANIFEST))


def test_the_files_in_data_are_regenerated_unchanged(tmp_path, monkeypatch):
    # Written to another folder, but compared with the store as when they replace the files in data/.
    monkeypatch.setattr(qmatrix_package, "load_dataset", lambda manifest, *, root, exclude: load_dataset(
        manifest, root=root, exclude=[*exclude, *DATA.glob("*.trig")]))
    package_paths = [*PACKAGES, *PILOT_PACKAGES]
    assert len(PILOT_PACKAGES) == 6
    assert main([*map(str, package_paths), "--out-dir", str(tmp_path), "--lang", "sr",
                 "--labels", str(SOURCE / "labels.json")]) == 0
    written = {p.name for p in tmp_path.iterdir()}
    assert written == {p.name for p in DATA.glob("*.trig")}
    for name in written:
        assert (tmp_path / name).read_bytes() == (DATA / name).read_bytes(), (
            f"data/tatsuoka-1992/{name} is out of date; see {SOURCE.relative_to(REPO_ROOT).as_posix()}/README.md")


def test_every_q_matrix_its_test_and_scheme_have_a_name(select):
    labels = read_labels(SOURCE / "labels.json")
    ids = {path.stem for path in DATA.glob("*.trig")}
    assert (set(labels["structures"]), set(labels["tests"]), set(labels["schemes"])) == (ids, {TEST}, {SCHEME})
    assert len(set(labels["structures"].values())) == len(ids)                    # nobody has to look at the ids
    meta = graphs(package(), lang="sr", labels=labels)[3]
    assert (iris.structure(EXPERT), RDFS.label, Literal(labels["structures"][EXPERT], lang="sr")) in meta


@pytest.mark.parametrize("content, message", [
    ("{", "cannot be read as JSON"), ("[]", "expected an object"), ('{"agents": {}}', "expected an object"),
    ('{"tests": {"T": ""}}', "tests must map ids to names")])
def test_a_broken_labels_file_is_rejected(tmp_path, content, message):
    path = tmp_path / "labels.json"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(PackageError, match=message):
        read_labels(path)


def test_the_store_gives_back_the_packages(select):
    for path in [*PACKAGES, *PILOT_PACKAGES]:
        matrix = from_package(json.loads(path.read_text(encoding="utf-8")))
        assert from_graph(select, matrix.structure_id).same_as(matrix)


def test_texts_and_labels_reach_the_test_and_the_scheme():
    test, scheme, content, meta = graphs(package(), lang="sr")
    item, a1 = iris.item(TEST, "item-01"), iris.competency(SCHEME, "A1")
    assert (item, iris.KS.text, Literal("2 (8/6) + 3 (10/6) = ?", lang="sr")) in test
    assert (a1, SKOS.prefLabel, Literal("Odvajanje celog i razlomačkog dela kada bar jedan sabirak ima ceo deo.",
                                        lang="sr")) in scheme
    assert (a1, SKOS.inScheme, iris.scheme(SCHEME)) in scheme
    assert (item, iris.KS.sourceLabel, Literal("1")) in content
    assert (iris.structure(EXPERT), PROV.wasAttributedTo, iris.agent("kikumi-k-tatsuoka")) in meta


def test_the_comparison_gives_the_published_numbers(select):
    """The numbers in examples/ingest/qmatrix/tatsuoka-1992/README.md and generated/differences.csv."""
    expert, llm = (cells_of(from_graph(select, s)) for s in (EXPERT, LLM))
    r = compare_qmatrices(expert, llm)
    assert (r.cells, r.tp + r.tn, r.fn, r.fp) == (171, 155, 10, 6)
    assert r.vrr == 9 / 19
    assert r.kappa == pytest.approx(0.805, abs=5e-4)
    with (SOURCE / "generated" / "differences.csv").open(encoding="utf-8") as f:
        published = {(f"item-{int(row['zadatak']):02d}", row["atribut"], int(row["ekspert"]), int(row["ai"]))
                     for row in csv.DictReader(f)}
    found = {(i, c, v, llm[(i, c)]) for (i, c), v in expert.items() if v != llm[(i, c)]}
    assert found == published and len(found) == 16


def test_the_corrected_expert_matrix_follows_its_own_attributes(select):
    """A1: at least one addend has a whole part; A2: both have. Checked on the expressions of the items."""
    published, corrected = (cells_of(from_graph(select, s)) for s in (EXPERT, CORRECTED))
    whole_parts = {i["id"]: len(re.findall(r"\d+ \(", i["text"])) for i in package()["items"]}
    rule = {(i, c): int(n >= least) for i, n in whole_parts.items() for c, least in (("A1", 1), ("A2", 2))}
    assert {k: corrected[k] for k in rule} == rule
    different = {k for k, v in published.items() if v != corrected[k]}
    assert different == {k for k, v in rule.items() if v != published[k]}         # nothing else was touched
    assert different == {(i, c) for i in ("item-05", "item-16") for c in ("A1", "A2")}


def test_a_revision_of_a_structure_in_the_store(tmp_path):
    revision = package(0)
    revision["structure"].update(id="tatsuoka-1992-q-table2-other", version="v2", revision_of=EXPERT)
    built = build([write(tmp_path, "v2.json", revision)], tmp_path / "out", lang="sr")
    (_, new, _), = built.values()
    meta = next(g for g in new if g.identifier == iris.meta("tatsuoka-1992-q-table2-other"))
    assert (iris.structure("tatsuoka-1992-q-table2-other"), PROV.wasRevisionOf, iris.structure(EXPERT)) in meta


def test_an_invalid_package_is_rejected_by_its_contract():
    without = package()
    del without["provenance"]
    with pytest.raises(PackageError, match="provenance"):
        validate(without)
    short = package()
    short["matrix"] = short["matrix"][:-1]
    with pytest.raises(PackageError, match="matrix"):
        validate(short)


def test_a_package_that_contradicts_the_store_writes_nothing(tmp_path, capsys):
    other = package(1)
    other["structure"].update(id="tatsuoka-1992-q-llm-r2", run="r2")
    other["items"][0]["text"] = "1/2 + 1/2 = ?"           # the same item with another text
    out = tmp_path / "out"
    assert main([str(write(tmp_path, "r2.json", other)), "--out-dir", str(out), "--lang", "sr"]) == 1
    error = capsys.readouterr().err
    assert "item-01" in error and "same IRI must mean the same thing" in error
    assert not out.exists()


@pytest.mark.parametrize("make, message", [
    (lambda: graph_of_test("T", ["z1"], texts={"z1": "1/2 + 1/2"}), "need a language"),
    (lambda: graph_of_test("T", ["z1"], texts={"z9": "1/2 + 1/2"}, lang="sr"), r"unknown ids \['z9'\]"),
    (lambda: competency_scheme_graph("K", ["add"], definitions={"add": "..."}), "need a language"),
    (lambda: competency_scheme_graph("K", ["add", "add"]), "each once"),
])
def test_texts_need_a_language_and_known_ids(make, message):
    with pytest.raises(ContentError, match=message):
        make()


@pytest.mark.parametrize("paths, lang, message", [
    (PACKAGES, "", "language"),
    ([PACKAGES[0], PACKAGES[0]], "sr", "same structure id"),
])
def test_rejects(tmp_path, paths, lang, message):
    with pytest.raises(PackageError, match=message):
        build(paths, tmp_path, lang=lang)
