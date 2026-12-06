"""Platform runs as structures in the graph (ksgraph/platform_run.py), without R or Docker.

The runs here are written by hand in the shape of AnalysisRun.to_dict(): an IITA run over a
small response file (a -> b -> c, d independent) and a kst.space run over its relation.
"""

import copy
import hashlib
import json

import pytest
from rdflib import Literal
from rdflib.namespace import PROV, RDF

from ksgraph import iris
from ksgraph.checks import check
from ksgraph.export import dataset_select, export, relation_hash, structure_hash
from ksgraph.platform_run import RunError, build, convert, main
from ksgraph.store import load_dataset

KS = iris.KS
RESPONSES = b"a,b,c,d\n1,1,0,0\n0,0,0,0\n1,1,1,1\n1,0,0,1\n"

RELATION_RESULT = {"items": ["a", "b", "c", "d"], "pairs": [["a", "b"], ["a", "c"], ["b", "c"]],
                   "relation_form": "transitive_closure", "diff": [0.1], "error_rate": 0.05,
                   "selection_set_index": 1}
# The knowledge space of a -> b -> c with d independent: 4 chain states, each with or without d.
STATES = [[int(x in s) for x in "abcd"] for chain in ("", "a", "ab", "abc") for s in (chain, chain + "d")]


def iita_run(**changes) -> dict:
    run = {
        "analysis_id": "daks.iita", "package": "DAKS", "function": "iita", "output_kind": "prerequisite_relation",
        "params": {"version": 2}, "input_hashes": {"responses": hashlib.sha256(RESPONSES).hexdigest()},
        "started_at": "2026-12-06T10:00:00+00:00", "finished_at": "2026-12-06T10:00:02+00:00",
        "environment": {"platform_python": "3.11.6", "r_version": "4.4.2", "packages": {"DAKS": "2.1.3"}},
        "result": copy.deepcopy(RELATION_RESULT),
    }
    run.update(changes)
    return run


def space_run(**changes) -> dict:
    run = {
        "analysis_id": "kst.space", "package": "kst", "function": "kspace", "output_kind": "knowledge_structure",
        "params": {}, "input_hashes": {"relation": relation_hash(RELATION_RESULT)},
        "started_at": "2026-12-06T10:01:00+00:00", "finished_at": "2026-12-06T10:01:01+00:00",
        "environment": {"platform_python": "3.11.6", "r_version": "4.4.2",
                        "packages": {"kst": "0.5.4", "sets": "1.0.25", "relations": "0.6.15"}},
        "result": {"items": ["a", "b", "c", "d"], "states": STATES},
    }
    run.update(changes)
    return run


IITA_SPEC = {"lang": "en", "structure": {"id": "pr-x-iita-v2", "label": "IITA on X"},
             "test": {"id": "x", "label": "Test X"},
             "responses": {"id": "responses-x", "file": "data/x.csv", "label": "Responses to X"}}
SPACE_SPEC = {"lang": "en", "structure": {"id": "ks-x-iita-v2"}, "test": {"id": "x"}, "relation": "pr-x-iita-v2"}


@pytest.fixture
def root(tmp_path):
    """A repository with a response file and a store that loads out/*.trig."""
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "x.csv").write_bytes(RESPONSES)
    (tmp_path / "store.toml").write_text('[[load]]\nfiles = "out/*.trig"\n', encoding="utf-8")
    return tmp_path


def write_run(root, name, run, spec):
    runs = root / "runs"
    runs.mkdir(exist_ok=True)
    (runs / f"{name}.run.json").write_text(json.dumps(run), encoding="utf-8")
    (runs / f"{name}.spec.json").write_text(json.dumps(spec), encoding="utf-8")
    return runs / f"{name}.run.json"


def store_with(root, *graphs):
    ds = load_dataset(root / "store.toml", root=root)
    for g in graphs:
        target = ds.graph(g.identifier)
        for t in g:
            target.add(t)
    return ds


def graphs_by_iri(graphs):
    return {str(g.identifier): g for g in graphs}


class TestConvert:
    def test_iita_run(self, root):
        graphs = graphs_by_iri(convert(iita_run(), IITA_SPEC, store_with(root), root=root))
        s, a, t = iris.structure("pr-x-iita-v2"), iris.activity("pr-x-iita-v2"), iris.test("x")
        assert set(graphs) == {str(t), str(s), str(iris.closure("pr-x-iita-v2")), str(iris.meta("pr-x-iita-v2"))}
        assert len(graphs[str(t)]) == 1 + 1 + 3 * 4        # type, label, and per item: hasItem, type, label

        content, closed = graphs[str(s)], graphs[str(iris.closure("pr-x-iita-v2"))]
        item = lambda x: iris.item("x", x)                 # noqa: E731
        assert set(content.subject_objects(KS.prerequisiteOf)) == {(item("a"), item("b")), (item("a"), item("c")),
                                                                   (item("b"), item("c"))}
        assert set(closed) == set(content.triples((None, KS.prerequisiteOf, None)))

        meta = graphs[str(iris.meta("pr-x-iita-v2"))]
        daks, r = iris.agent("r-daks-2.1.3"), iris.agent("r-4.4.2")
        source = iris.source("responses-x")
        assert (a, RDF.type, KS.DataDrivenDerivation) in meta
        assert set(meta.objects(s, PROV.wasAttributedTo)) == {daks}
        assert set(meta.objects(a, PROV.wasAssociatedWith)) == {daks, r}
        assert (s, PROV.wasDerivedFrom, source) in meta and (a, PROV.used, source) in meta
        assert (source, RDF.type, KS.ResponseDataset) in meta
        assert (source, KS.sha256, Literal(hashlib.sha256(RESPONSES).hexdigest())) in meta
        assert (source, KS.respondentCount, Literal(4)) in meta
        assert (source, KS.location, Literal("data/x.csv")) in meta
        assert (iris.plan("daks.iita"), RDF.type, PROV.Plan) in meta
        assert (None, KS.parameterValue, Literal(2)) in meta

    def test_space_run_uses_the_relation_in_the_graph(self, root):
        relation = convert(iita_run(), IITA_SPEC, store_with(root), root=root)
        graphs = graphs_by_iri(convert(space_run(), SPACE_SPEC, store_with(root, *relation), root=root))
        s, a = iris.structure("ks-x-iita-v2"), iris.activity("ks-x-iita-v2")
        meta = graphs[str(iris.meta("ks-x-iita-v2"))]
        assert (s, RDF.type, KS.KnowledgeSpace) in meta
        assert (a, RDF.type, KS.Transformation) in meta
        assert (s, PROV.wasDerivedFrom, iris.structure("pr-x-iita-v2")) in meta
        assert set(meta.objects(s, PROV.wasAttributedTo)) == set()
        assert len(set(meta.objects(a, PROV.wasAssociatedWith))) == 4      # kst, relations, sets, R
        assert len(set(graphs[str(s)].objects(s, KS.hasState))) == 8

    def test_both_structures_come_back_unchanged(self, root):
        """Round trip: run result -> graph -> export has the hash the platform recorded."""
        relation = convert(iita_run(), IITA_SPEC, store_with(root), root=root)
        space = convert(space_run(), SPACE_SPEC, store_with(root, *relation), root=root)
        ds = store_with(root, *relation, *space)
        assert check(ds) == []
        select = dataset_select(ds)
        assert relation_hash(export(select, "pr-x-iita-v2")) == relation_hash(RELATION_RESULT)
        assert structure_hash(export(select, "ks-x-iita-v2")) == structure_hash(space_run()["result"])


class TestRejects:
    @pytest.mark.parametrize("run, spec, message", [
        (iita_run(analysis_id="pks.blim"), IITA_SPEC, "'pks.blim' is not supported"),
        ({"analysis_id": "daks.iita"}, IITA_SPEC, "the run lacks package"),
        (iita_run(input_hashes={"responses": "0" * 64}), IITA_SPEC, "the file changed after the run"),
        (iita_run(result={**RELATION_RESULT, "items": ["b", "a", "c", "d"]}), IITA_SPEC,
         "are not the run's items"),
        (iita_run(result={**RELATION_RESULT, "pairs": [["a", "b"], ["b", "c"]]}), IITA_SPEC,
         "says its relation is transitively closed, but it is not"),
        (iita_run(result={**RELATION_RESULT, "pairs": [["a", "a"]], "relation_form": "as_given"}), IITA_SPEC,
         "reflexive pair"),
        (iita_run(environment={"r_version": "4.4.2", "packages": {}}), IITA_SPEC, "version of DAKS"),
        (iita_run(), {**IITA_SPEC, "comment": "x"}, "unknown fields: comment"),
        (iita_run(), {**IITA_SPEC, "relation": "pr-y"}, "has 'relation', which a daks.iita run does not use"),
        (iita_run(), {k: v for k, v in IITA_SPEC.items() if k != "responses"}, "needs 'responses'"),
        (iita_run(), {**IITA_SPEC, "structure": {"id": "pr/x"}}, "not a valid local id"),
    ])
    def test_iita_runs(self, root, run, spec, message):
        with pytest.raises(RunError, match=message):
            convert(run, spec, store_with(root), root=root)

    @pytest.mark.parametrize("run, spec, message", [
        (space_run(input_hashes={"relation": "0" * 64}), SPACE_SPEC, "is not the one the run used"),
        (space_run(), {**SPACE_SPEC, "relation": "pr-missing"}, "no such structure"),
        (space_run(), {**SPACE_SPEC, "test": {"id": "other"}}, "is not a relation of test other"),
        (space_run(result={"items": ["a", "b", "c", "d"], "states": STATES[:-1]}), SPACE_SPEC,
         "empty and the full state"),
        (space_run(result={"items": ["a", "b", "c", "d"], "states": [s for s in STATES if s != [1, 0, 0, 1]]}),
         SPACE_SPEC, "not closed under union"),                          # {a} ∪ {d} = {a, d} is missing
        (space_run(), {**SPACE_SPEC, "relation": "ks-x-iita-v2"}, "no such structure"),
    ])
    def test_space_runs(self, root, run, spec, message):
        relation = convert(iita_run(), IITA_SPEC, store_with(root), root=root)
        with pytest.raises(RunError, match=message):
            convert(run, spec, store_with(root, *relation), root=root)


class TestFiles:
    def test_writes_every_run_and_regenerates_the_same_bytes(self, root, monkeypatch):
        monkeypatch.chdir(root)
        runs = [write_run(root, "space", space_run(), SPACE_SPEC), write_run(root, "iita", iita_run(), IITA_SPEC)]
        args = [str(r) for r in runs] + ["--out-dir", str(root / "out"), "--manifest", str(root / "store.toml")]
        assert main(args) == 0
        written = {p.name: p.read_bytes() for p in (root / "out").iterdir()}
        assert set(written) == {"pr-x-iita-v2.trig", "ks-x-iita-v2.trig"}
        assert main(args) == 0                            # the old files are in the store: they are left out
        assert {p.name: p.read_bytes() for p in (root / "out").iterdir()} == written
        assert check(load_dataset(root / "store.toml", root=root)) == []

    def test_nothing_is_written_when_one_run_fails(self, root, capsys):
        runs = [write_run(root, "iita", iita_run(), IITA_SPEC),
                write_run(root, "space", space_run(input_hashes={"relation": "0" * 64}), SPACE_SPEC)]
        args = [str(r) for r in runs] + ["--out-dir", str(root / "out"), "--manifest", str(root / "store.toml")]
        assert main(args) == 1
        assert "space.run.json" in capsys.readouterr().err
        assert not (root / "out").exists()

    def test_build_checks_the_new_graphs_with_the_store(self, root):
        # A test graph in the store that gives item a another label: the shared rule must fire.
        (root / "out").mkdir()
        (root / "out" / "old.trig").write_text(
            f'<{iris.test("x")}> {{ <{iris.item("x", "a")}> <http://www.w3.org/2000/01/rdf-schema#label> "A" . }}\n',
            encoding="utf-8")
        run = write_run(root, "iita", iita_run(), IITA_SPEC)
        with pytest.raises(RunError, match="different values for rdfs:label"):
            build([run], root / "out", manifest=root / "store.toml", root=root)
