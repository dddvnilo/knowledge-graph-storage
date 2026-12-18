import hashlib

import pytest
from rdflib import Literal
from rdflib.namespace import PROV, RDF

from ksgraph import iris, query_run
from ksgraph.export import dataset_select, export
from ksgraph.iris import KS
from ksgraph.store import MANIFEST, REPO_ROOT, load_dataset
from ksgraph.trig import to_trig


SOURCES = REPO_ROOT / "examples/ingest/query"
DATA = REPO_ROOT / "data/query"


@pytest.mark.parametrize("source,prefix,filename", [
    ("falmagne-1990", "", "falmagne-1990.trig"),
    ("falmagne-1990", "figure-1.", "falmagne-1990-figure-1.trig"),
    ("fractions", "", "tatsuoka-codex-r1.trig"),
])
def test_saved_query_runs_can_be_regenerated(source, prefix, filename):
    package = SOURCES / source
    output = DATA / filename
    graphs = query_run.build(package / f"{prefix}spec.json", package / f"{prefix}answers.csv", output, MANIFEST)
    assert to_trig(graphs, header=query_run.HEADER).encode("utf-8") == output.read_bytes()


def test_published_replay_has_the_expected_relation_space_and_provenance():
    dataset = load_dataset()
    select = dataset_select(dataset)
    run = "query-falmagne-1990"
    relation = export(select, f"{run}-relation")
    assert relation["items"] == list("12345")
    assert {tuple(pair) for pair in relation["pairs"]} == {("1", "5"), ("2", "5"), ("3", "5")}
    space = export(select, f"{run}-space")
    states = {"".join(i for i, present in zip(space["items"], row) if present) for row in space["states"]}
    assert states == {"", "1", "3", "12", "13", "14", "23", "34", "123", "124", "134", "234",
                      "1234", "1235", "12345"}
    metadata = dataset.graph(iris.meta(f"{run}-relation"))
    activity = iris.activity(f"{run}-relation")
    source = iris.source(f"{run}-answers")
    fingerprint = hashlib.sha256((SOURCES / "falmagne-1990/answers.csv").read_bytes()).hexdigest()
    assert (activity, RDF.type, KS.QueryProcedure) in metadata
    assert (activity, PROV.used, source) in metadata
    assert (source, KS.sha256, Literal(fingerprint)) in metadata


def test_inferred_negative_and_positive_answers_skip_questions():
    spec = {"items": dict.fromkeys("abc"), "mode": "pairs"}
    answers = query_run.read_answers(b"failed,target,answer\na,b,yes\na,c,no\nb,a,no\nc,a,no\nc,b,no\n",
                                     set("abc"), "pairs")
    interview = query_run.Interview(spec, answers)
    assert list(interview.unresolved()) == []  # b -> c would contradict a -> c being no
    assert interview.pairs() == [("a", "b")]
    answers[(frozenset({"b"}), "c")] = True
    with pytest.raises(query_run.QueryError, match="contradicts"):
        query_run.Interview(spec, answers)


def test_incomplete_answers_leave_output_unwritten(tmp_path, capsys):
    spec = SOURCES / "fractions/spec.json"
    answers = tmp_path / "incomplete.csv"
    answers.write_text("failed,target,answer\nitem-10,item-03,yes\n", encoding="utf-8")
    output = tmp_path / "out.trig"
    args = ["ingest", str(spec), str(answers), "--out", str(output)]
    assert query_run.main(args) == 1
    assert "undecided question" in capsys.readouterr().err
    assert not output.exists()
