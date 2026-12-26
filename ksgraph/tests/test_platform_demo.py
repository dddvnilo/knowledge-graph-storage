"""The demo runs of the KST platform (examples/platform/) and the graphs made from them (data/).

The runs were made with the platform's Docker image (tools/platform_run.py): IITA v1, v2, v3,
the knowledge space of v2, and ITA, over two response files. These tests need neither Docker nor R:
they regenerate the TriG files from the saved runs and check what the graph gives back.
"""

import csv
import hashlib
import json
import math

import pytest

from ksgraph.compare import compare_relations, relation_from_graph
from ksgraph.export import dataset_select, export, relation_hash, structure_hash
from ksgraph.platform_run import main
from ksgraph.store import MANIFEST, REPO_ROOT, load_dataset

RUNS = REPO_ROOT / "examples" / "platform" / "runs"
DATASETS = {"chain-sim": "chain", "pisa": "pisa"}      # folder in data/ -> name in the run files


def run(name: str) -> dict:
    return json.loads((RUNS / f"{name}.run.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def select():
    return dataset_select(load_dataset(MANIFEST))


@pytest.mark.parametrize("folder, name", DATASETS.items())
def test_the_files_in_data_are_regenerated_unchanged(tmp_path, folder, name):
    runs = sorted(RUNS.glob(f"*-{name}-*.run.json"))
    assert len(runs) == 5
    assert main([*map(str, runs), "--out-dir", str(tmp_path)]) == 0
    data = REPO_ROOT / "data" / folder
    written = sorted(p.name for p in tmp_path.iterdir())
    assert written == sorted(p.name for p in data.glob("*.trig"))
    for file in written:
        assert (tmp_path / file).read_bytes() == (data / file).read_bytes(), (
            f"data/{folder}/{file} is out of date: python -m ksgraph.platform_run "
            f"examples/platform/runs/*-{name}-*.run.json --out-dir data/{folder}")


@pytest.mark.parametrize("name", DATASETS.values())
def test_the_graph_gives_back_what_the_platform_computed(select, name):
    """Round trip (T11): what the graph exports has the platform's content hashes."""
    space = run(f"ks-{name}-iita-v2")
    # The relation the platform built the space from, recorded by its hash in the space run.
    assert relation_hash(export(select, f"pr-{name}-iita-v2")) == space["input_hashes"]["relation"]
    assert structure_hash(export(select, f"ks-{name}-iita-v2")) == structure_hash(space["result"])
    for relation in ("iita-v1", "iita-v2", "iita-v3", "ita"):
        result = run(f"pr-{name}-{relation}")["result"]
        assert relation_hash(export(select, f"pr-{name}-{relation}")) == relation_hash(result)


def test_iita_versions_differ_on_the_pisa_data(select):
    nodes, v1 = relation_from_graph(select, "pr-pisa-iita-v1")
    _, v2 = relation_from_graph(select, "pr-pisa-iita-v2")
    _, v3 = relation_from_graph(select, "pr-pisa-iita-v3")
    assert v1 == v2 and len(v1) == 9
    r = compare_relations(v1, v3, nodes)                  # v3 keeps only {a, b} -> {d, e}
    assert (r.tp, r.fp, r.fn, r.shd) == (4, 0, 5, 5)
    assert r.f1 == pytest.approx(8 / 13)


def test_two_methods_over_the_same_responses(select):
    """T9: ITA accepts a link with at most L counterexamples, so its links can be counted from the responses."""
    for name in DATASETS.values():
        ita, iita = run(f"pr-{name}-ita"), run(f"pr-{name}-iita-v2")
        assert ita["input_hashes"] == iita["input_hashes"]
        with (REPO_ROOT / "examples" / "platform" / "data" / f"{name}.csv").open(encoding="utf-8", newline="") as f:
            items, *rows = list(csv.reader(f))
        limit = ita["result"]["threshold"]
        counted = {(a, b) for i, a in enumerate(items) for j, b in enumerate(items)
                   if i != j and sum(row[i] == "0" and row[j] == "1" for row in rows) <= limit}
        assert {tuple(p) for p in ita["result"]["pairs"]} == counted

    nodes, iita = relation_from_graph(select, "pr-pisa-iita-v2")
    _, ita = relation_from_graph(select, "pr-pisa-ita")
    assert ita < iita                                     # every ITA link is also an IITA link
    r = compare_relations(iita, ita, nodes)
    assert (r.tp, r.fp, r.fn) == (5, 0, 4)
    assert relation_from_graph(select, "pr-chain-ita") == relation_from_graph(select, "pr-chain-iita-v2")


def test_the_fit_was_measured_on_the_relations_in_the_graph(select):
    """examples/platform/fit/: same responses, same relations, and the BIC the README gives."""
    folder = REPO_ROOT / "examples" / "platform"
    steps = json.loads((folder / "fit" / "pisa.result.json").read_text(encoding="utf-8"))["steps"]
    responses = hashlib.sha256((folder / "data" / "pisa.csv").read_bytes()).hexdigest()
    readme = (folder / "README.md").read_text(encoding="utf-8")
    for relation in ("iita-v2", "iita-v3", "ita"):
        assert steps[relation]["input_hashes"]["responses"] == responses
        assert steps[f"{relation}-space"]["input_hashes"]["relation"] == relation_hash(export(select, f"pr-pisa-{relation}"))
        fit, blim = steps[f"{relation}-fit"]["result"], steps[f"{relation}-blim"]["result"]
        bic = -2 * blim["loglik"] + blim["npar"] * math.log(340)
        for value in (f"{fit['gamma']:.3f}", f"{fit['di']:.3f}", f"{fit['da']:.3f}", f"{blim['aic']:.1f}", f"{bic:.1f}"):
            assert value in readme
