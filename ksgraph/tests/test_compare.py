"""Measures for comparing structures (ksgraph/compare.py), on the structures of the model example.

Relations (links as the sources state them; closures in the comments):
  QUERY        z1->z2, z1->z3, z2->z4, z3->z4          closure adds z1->z4
  IITA         z1->z2, z1->z3, z2->z4                  closure adds z1->z4
  TRANSFORMER  z1->z2, z1->z3, z2->z3, z3->z4          closure adds z1->z4, z2->z4
Q-matrices (columns add, reduce, expand), as in examples/model-example.trig.
"""

import csv
import subprocess
import sys

import pytest

from ksgraph.compare import (CompareError, cells_of, compare_qmatrices, compare_relations, compare_spaces,
                             fleiss_kappa, hasse, pairwise, relation_differences, relation_from_graph, short)
from ksgraph.export import dataset_select
from ksgraph.qmatrix import from_graph
from ksgraph.store import MANIFEST, REPO_ROOT, load_dataset

ITEMS = ["z1", "z2", "z3", "z4"]
QUERY = {("z1", "z2"), ("z1", "z3"), ("z2", "z4"), ("z3", "z4")}
IITA = {("z1", "z2"), ("z1", "z3"), ("z2", "z4")}
TRANSFORMER = {("z1", "z2"), ("z1", "z3"), ("z2", "z3"), ("z3", "z4")}


def q(rows):
    return {(item, comp): v for item, row in zip(ITEMS, rows) for comp, v in zip(["add", "reduce", "expand"], row)}


Q = {
    "qm-expert-T1-v1": q([[1, 0, 0], [1, 1, 0], [1, 0, 1], [1, 1, None]]),
    "qm-expert-T1-v2": q([[1, 0, 0], [1, 1, 0], [1, 0, 1], [1, 1, 1]]),
    "qm-llm-T1-r1": q([[1, 0, 0], [1, 0, 0], [1, 0, 1], [1, 1, 1]]),
    "qm-llm-T1-r2": q([[1, 0, 0], [1, 1, 0], [1, 0, 1], [1, 1, 0]]),
}


class TestRelations:
    def test_closure_mode(self):
        r = compare_relations(QUERY, IITA, ITEMS)              # IITA misses z3->z4 of QUERY
        assert (r.tp, r.fp, r.fn, r.tn) == (4, 0, 1, 7)
        assert (r.precision, r.recall, r.hamming, r.shd) == (1.0, 0.8, 1, 1)
        assert r.f1 == pytest.approx(8 / 9) and r.jaccard == pytest.approx(0.8)
        assert r.hamming_normalised == pytest.approx(1 / 12)

        r = compare_relations(IITA, TRANSFORMER, ITEMS)        # TRANSFORMER adds z2->z3, z3->z4
        assert (r.tp, r.fp, r.fn, r.tn, r.shd) == (4, 2, 0, 6, 2)
        assert r.precision == pytest.approx(2 / 3) and r.f1 == pytest.approx(0.8)

    def test_hasse_mode_counts_only_direct_links(self):
        r = compare_relations(IITA, TRANSFORMER, ITEMS, mode="hasse")
        assert (r.tp, r.fp, r.fn) == (2, 2, 1)                 # direct links of IITA: z1->z2, z1->z3, z2->z4
        redundant = compare_relations(QUERY, QUERY | {("z1", "z4")}, ITEMS, mode="hasse")
        assert (redundant.fp, redundant.fn) == (1, 0)          # a correct but implied link is a false positive
        assert compare_relations(QUERY, QUERY | {("z1", "z4")}, ITEMS).fp == 0

    def test_lenient_mode_as_in_kst_transformer(self):
        r = compare_relations(QUERY, TRANSFORMER, ITEMS, mode="lenient")
        assert (r.tp, r.fp, r.fn, r.tn) == (3, 1, 1, 6)        # z3->z4 found, z2->z3 wrong, z2->z4 missed
        assert r.hamming_normalised == pytest.approx(2 / 11)
        assert (r.jaccard, r.shd) == (None, None)
        implied = compare_relations(QUERY, QUERY | {("z1", "z4")}, ITEMS, mode="lenient")
        assert (implied.fp, implied.fn) == (0, 0)              # stating an implied link is not an error
        assert compare_relations(QUERY, QUERY - {("z3", "z4")}, ITEMS, mode="lenient").fn == 1

    def test_symmetric_measures_do_not_depend_on_the_reference(self):
        ab, ba = compare_relations(QUERY, IITA, ITEMS), compare_relations(IITA, QUERY, ITEMS)
        assert (ab.f1, ab.jaccard, ab.hamming, ab.shd) == (ba.f1, ba.jaccard, ba.hamming, ba.shd)
        assert (ab.precision, ab.recall) == (ba.recall, ba.precision)
        r = compare_relations(set(), set(), ITEMS)
        assert (r.f1, r.precision, r.recall) == (1.0, None, None)

    def test_a_reversed_link_is_one_structural_error(self):
        r = compare_relations({("z1", "z2")}, {("z2", "z1")}, ITEMS)
        assert (r.hamming, r.shd) == (2, 1)

    def test_hasse_of_equivalent_items(self):
        links = {("a", "b"), ("b", "a"), ("b", "c")}               # a and b are equivalent, both below c
        assert hasse(links) == {("a", "b"), ("b", "a"), ("a", "c")}
        assert hasse({("a", "b"), ("b", "c"), ("a", "c")}) == {("a", "b"), ("b", "c")}

    @pytest.mark.parametrize("ref, cand, mode, message", [
        (QUERY, IITA, "strict", "unknown mode"),
        (QUERY, {("z1", "z9")}, "closure", "nodes that are not compared"),
        ({("z1", "z1")}, IITA, "closure", "reflexive"),
    ])
    def test_rejects(self, ref, cand, mode, message):
        with pytest.raises(CompareError, match=message):
            compare_relations(ref, cand, ITEMS, mode)


class TestQMatrices:
    def expected_cq2(self):
        """queries/expected/cq2-qmatrix-agreement.csv, the hand-computed answers of CQ2."""
        with (REPO_ROOT / "queries" / "expected" / "cq2-qmatrix-agreement.csv").open(encoding="utf-8") as f:
            return list(csv.DictReader(f))

    def test_agrees_with_the_cq2_query(self, select):
        rows = self.expected_cq2()
        assert len(rows) >= 4                               # the example and the published pair in data/
        for row in rows:
            a, b = (cells_of(from_graph(select, row[k].removeprefix("struct:"))) for k in ("a", "b"))
            for k, cells in (("a", a), ("b", b)):
                if row[k].removeprefix("struct:") in Q:
                    assert cells == Q[row[k].removeprefix("struct:")]
            r = compare_qmatrices(a, b)
            assert (r.cells, r.tp, r.tn, r.fn, r.fp) == tuple(int(row[k]) for k in
                                                              ("cells", "both1", "both0", "onlyA", "onlyB"))
            assert r.accuracy == pytest.approx(float(row["accuracy"]), abs=1e-4)
            assert r.kappa == pytest.approx(float(row["kappa"]), abs=1e-4)

    def test_recovery_rates(self):
        r = compare_qmatrices(Q["qm-expert-T1-v2"], Q["qm-llm-T1-r1"])   # the LLM leaves out z2 / reduce
        assert (r.tpr, r.tnr) == (7 / 8, 1.0)
        assert (r.osr, r.usr) == (0.0, 1 / 12)                          # Qval: over all compared cells
        assert r.vrr == 3 / 4                                            # z2 is the only wrong row

    def test_unknown_cells_are_left_out(self):
        r = compare_qmatrices(Q["qm-expert-T1-v1"], Q["qm-llm-T1-r1"])
        assert (r.cells, r.unknown) == (11, 1)
        assert r.vrr == 2 / 3                                            # z4 has an unknown cell: 2 of 3 rows

    def test_fleiss_kappa(self):
        assert fleiss_kappa([Q["qm-llm-T1-r1"], Q["qm-llm-T1-r2"]]) == pytest.approx(0.6571, abs=1e-4)
        assert fleiss_kappa([Q["qm-expert-T1-v2"]] * 3) == pytest.approx(1.0)
        three = fleiss_kappa([Q["qm-expert-T1-v1"], Q["qm-llm-T1-r1"], Q["qm-llm-T1-r2"]])
        assert 0 < three < 1
        assert fleiss_kappa([q([[1, 1, 1]] * 4)] * 2) is None           # one category only

    def test_matrices_over_different_cells(self):
        smaller = {k: v for k, v in Q["qm-expert-T1-v2"].items() if k[0] != "z4"}
        with pytest.raises(CompareError, match="same items and competencies"):
            compare_qmatrices(Q["qm-expert-T1-v2"], smaller)


@pytest.mark.parametrize("mode", ["closure", "hasse", "lenient"])
@pytest.mark.parametrize("candidate", [IITA, TRANSFORMER, {(b, a) for a, b in QUERY}, set()],
                         ids=["iita", "transformer", "reversed", "empty"])
def test_relation_differences_are_the_links_counted_as_errors(candidate, mode):
    r = compare_relations(QUERY, candidate, ITEMS, mode=mode)
    only_reference, only_candidate = relation_differences(QUERY, candidate, mode)
    assert (len(only_reference), len(only_candidate)) == (r.fn, r.fp)


class TestSpaces:
    def test_states_and_distances(self):
        r = compare_spaces([set(), {"a"}, {"a", "b"}], [set(), {"a"}, {"b"}, {"a", "b"}])
        assert (r.common, r.only_reference, r.only_candidate, r.symmetric_difference) == (3, 0, 1, 1)
        assert (r.precision, r.recall) == (3 / 4, 1.0)
        assert (r.distance_candidate_to_reference, r.distance_reference_to_candidate) == (1 / 4, 0.0)


@pytest.fixture(scope="module")
def select():
    return dataset_select(load_dataset(MANIFEST))


class TestFromTheGraph:
    def test_relation_between_items_as_stated(self, select):
        nodes, links = relation_from_graph(select, "pr-query-T1")
        assert sorted(map(short, nodes)) == ITEMS
        assert {(short(a), short(b)) for a, b in links} == QUERY

    def test_relation_between_competencies(self, select):
        nodes, links = relation_from_graph(select, "pr-expert-K-T1")
        assert sorted(map(short, nodes)) == ["add", "expand", "reduce"]
        assert {(short(a), short(b)) for a, b in links} == {("add", "expand")}

    def test_command_line_on_relations(self):
        out = command("pr-query-T1", "pr-iita-T1", "--csv")
        assert out.returncode == 0, out.stderr
        assert out.stdout.splitlines()[1] == "pr-iita-T1,4,4,0,1,7,1.0000,0.8000,0.8889,1,0.0833,0.8000,1"
        matrix = command("pr-query-T1", "pr-iita-T1", "pr-transformer-T1", "--pairwise", "shd", "--csv")
        assert matrix.stdout.splitlines()[1] == "pr-query-T1,,1,1"
        different = command("pr-expert-K-T1", "pr-lc-mcm")
        assert different.returncode != 0 and "map them first" in different.stderr

    def test_command_line_on_qmatrices(self):
        out = command("qm-expert-T1-v1", "qm-llm-T1-r1", "--csv")
        assert out.returncode == 0, out.stderr
        assert out.stdout.splitlines() == [
            "candidate,cells,unknown,tp,tn,fp,fn,accuracy,hamming,tpr,tnr,osr,usr,vrr,kappa",
            "qm-llm-T1-r1,11,1,6,4,0,1,0.9091,1,0.8571,1.0000,0.0000,0.0909,0.6667,0.8136"]
        matrix = command("qm-expert-T1-v2", "qm-llm-T1-r1", "qm-llm-T1-r2", "--pairwise", "kappa", "--csv")
        assert matrix.stdout.splitlines()[2] == "qm-llm-T1-r1,0.8235,,0.6571"
        assert command("qm-llm-T1-r1", "qm-llm-T1-r2", "--fleiss").stdout.strip() == "0.6571"
        spaces = command("ks-pisa-iita-v2", "ks-chain-iita-v2")
        assert spaces.returncode != 0 and "different items" in spaces.stderr
        mixed = command("qm-expert-T1-v2", "pr-query-T1")
        assert mixed.returncode != 0 and "one kind" in mixed.stderr
        relations = command("pr-query-T1", "pr-iita-T1", "--fleiss")
        assert relations.returncode != 0 and "for Q-matrices" in relations.stderr


def command(*args):
    return subprocess.run([sys.executable, "tools/compare.py", *args], cwd=REPO_ROOT, capture_output=True, text=True)


def test_pairwise_gives_a_source_by_source_matrix():
    matrix = pairwise({"query": QUERY, "iita": IITA, "transformer": TRANSFORMER},
                      lambda a, b: compare_relations(a, b, ITEMS).f1)
    assert len(matrix) == 6
    assert matrix[("query", "iita")] == matrix[("iita", "query")] == pytest.approx(8 / 9)
