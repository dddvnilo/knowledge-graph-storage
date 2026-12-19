"""ksgraph/catalog.py against the expected answers of the CQ queries (queries/expected/).

The catalogue answers CQ1 and CQ3-CQ6 without running the query files, so the same expected
results that tools/cq.py checks on Virtuoso show that both say the same.
"""

import csv
import json

import pytest

from ksgraph import catalog
from ksgraph.compare import CompareError
from ksgraph.provenance import STRUCTURE_CLASSES
from ksgraph.reader import FileReader
from ksgraph.store import IMPORTED, MANIFEST, REPO_ROOT, load_dataset

TATSUOKA = "tatsuoka-1992-fraction-addition-items01-19"
TATSUOKA_SCHEME = "tatsuoka-1992-fraction-addition-table2"
EXPERT = "tatsuoka-1992-q-table2-items01-19"


@pytest.fixture(scope="module")
def reader():
    return FileReader(load_dataset(MANIFEST, exclude=IMPORTED.glob("*.trig")))   # as in test_cq_offline.py


def expected(name: str) -> list[dict]:
    with (REPO_ROOT / "queries" / "expected" / f"{name}.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def local(value: str) -> str | None:
    """The id in a prefixed name of the expected files, e.g. struct:pr-1 -> pr-1."""
    return value.partition(":")[2] or None


# --- structures and provenance -----------------------------------------------------------

def test_q_matrices_of_a_test_are_the_cq1_answer(reader):
    rows = {(local(r["structure"]), local(r["agent"]), r["version"] or None, r["run"] or None,
             local(r["revisionOf"]), r["generatedAt"] or None) for r in expected("cq1-qmatrix-versions")}
    found = [s for t in ("T1", TATSUOKA) for s in catalog.structures(reader, kind="q_matrix", test=t)]
    assert {(s["id"], a["id"], s["version"], s["run"], s["revision_of"], s["generated_at"])
            for s in found for a in s["agents"]} == rows
    assert {s["activity"] for s in found} == {"expert", "llm"}


def test_a_scheme_finds_its_structures_and_the_mappings_to_it(reader):
    kinds = {s["kind"] for s in catalog.structures(reader, scheme="lc-mcm-fraction-addition")}
    assert kinds == {"learning_progression", "competency_mapping"}
    with pytest.raises(catalog.CatalogError, match="unknown kind"):
        catalog.structures(reader, kind="matrix")


def test_provenance_of_a_platform_run(reader):
    s = catalog.structure(reader, "pr-pisa-iita-v3")
    run = json.loads((REPO_ROOT / "examples/platform/runs/pr-pisa-iita-v3.run.json").read_text(encoding="utf-8"))
    assert s["attributed_to"] == ["r-daks-2.1.3"]
    p = s["provenance"]
    assert [(a["id"], a["kind"], a["version"]) for a in p["agents"]] == [
        ("r-4.4.2", "software", "4.4.2"), ("r-daks-2.1.3", "software", "2.1.3")]
    assert p["parameters"] == {"version": 3} and type(p["parameters"]["version"]) is int
    assert p["plan"]["id"] == "daks.iita"
    assert p["inputs"][0]["sha256"] == run["input_hashes"]["responses"]
    assert (p["inputs"][0]["response_dataset"], p["inputs"][0]["respondents"]) == (True, 340)


def test_content_hash_is_the_one_the_platform_recorded(reader):
    """The space's run names the relation it used by hash; the graph gives the same hash for that relation."""
    run = json.loads((REPO_ROOT / "examples/platform/runs/ks-pisa-iita-v2.run.json").read_text(encoding="utf-8"))
    assert catalog.structure(reader, "pr-pisa-iita-v2")["content_hash"] == run["input_hashes"]["relation"]
    assert catalog.structure(reader, "ks-pisa-iita-v2")["content_hash"]
    assert catalog.structure(reader, EXPERT)["content_hash"] is None
    assert catalog.structure(reader, "pr-expert-K-T1")["content_hash"] is None       # between competencies


# --- content -----------------------------------------------------------------------------

def test_every_structure_has_a_description_and_content(reader):
    seen = set()
    for summary in catalog.structures(reader):
        full = catalog.structure(reader, summary["id"])
        assert {k: full[k] for k in summary} == summary                 # the list and the detail agree
        assert catalog.content(reader, summary["id"])["kind"] == summary["kind"]
        seen.add(summary["kind"])
    assert seen == set(STRUCTURE_CLASSES)


def test_relation_content_has_the_links_to_draw(reader):
    c = catalog.content(reader, "pr-pisa-iita-v1")
    assert len(c["pairs"]) == 9
    assert c["direct"] == [["a", "b"], ["b", "c"], ["c", "d"], ["c", "e"]]
    assert catalog.content(reader, "pr-expert-K-T1")["level"] == "competency"


def test_unknown_cells_are_none(reader):
    c = catalog.content(reader, "qm-expert-T1-v1")
    assert (c["competencies"], c["cells"][3]) == (["add", "expand", "reduce"], [1, None, 1])


def test_mapping_content_has_status_and_rationale(reader):
    links = catalog.content(reader, "cm-tatsuoka-1992-lc-mcm-fractions-v1")["links"]
    assert len(links) == 7 and all(x["status"] == "proposed" and x["rationale"] for x in links)
    assert all(x["status"] is None for x in catalog.content(reader, "cm-K-T1-lc-mcm")["links"])


# --- provenance chains -------------------------------------------------------------------

def test_lineage_is_the_cq4_answer(reader):
    rows = {r["ancestor"].replace("struct:", "structure/").replace("source:", "source/")
            for r in expected("cq4-provenance-chain")}
    graph = catalog.lineage(reader, "pr-derived-T1")
    assert {n["node"] for n in graph["nodes"]} == rows | {"structure/pr-derived-T1"}
    assert {"from": "structure/qm-expert-T1-v2", "to": "structure/qm-expert-T1-v1"} in graph["edges"]


def test_response_datasets_are_the_cq5_answer(reader):
    rows = {(local(r["dataset"]), local(r["structure"]), r["derivation"]) for r in expected("cq5-same-response-data")}
    found = catalog.response_datasets(reader)
    assert {(d["id"], s["id"], s["derivation"]) for d in found for s in d["structures"]} == rows


def test_a_response_file_is_found_by_its_hash(reader):
    pisa = next(d for d in catalog.response_datasets(reader) if d["id"] == "responses-pisa-2003-daks")
    assert catalog.response_datasets(reader, sha256=pisa["sha256"]) == [pisa]
    assert catalog.response_datasets(reader, sha256="0" * 64) == []


# --- comparison --------------------------------------------------------------------------

def test_differences_are_the_cq3_answer(reader):
    rows = expected("cq3-prerequisite-differences")
    for a, b in sorted({(local(r["a"]), local(r["b"])) for r in rows}):
        d = catalog.compare(reader, a, [b])["results"][0]["differences"]
        for side, key in (("A", "only_reference"), ("B", "only_candidate")):
            assert {tuple(x) for x in d[key]} == {(local(r["from"]), local(r["to"])) for r in rows
                                                  if (local(r["a"]), local(r["b"]), r["onlyIn"]) == (a, b, side)}


def test_q_matrix_comparison_lists_the_cells_it_counts(reader):
    llm = "tatsuoka-1992-q-llm-r1"
    result = catalog.compare(reader, EXPERT, [llm])
    measures, cells = result["results"][0]["measures"], result["results"][0]["differences"]["cells"]
    assert round(measures["kappa"], 4) == 0.8048
    assert len(cells) == measures["hamming"] == 16
    assert sum(c["reference"] == 1 for c in cells) == measures["fn"] == 10
    with_unknown = catalog.compare(reader, "qm-expert-T1-v1", ["qm-llm-T1-r1"])["results"][0]
    assert with_unknown["measures"]["unknown"] == 1
    assert len(with_unknown["differences"]["cells"]) == with_unknown["measures"]["hamming"]


@pytest.mark.parametrize("reference, candidate, error, message", [
    (EXPERT, "pr-pisa-iita-v1", catalog.CatalogError, "is a prerequisite relation"),
    ("lc-mcm-fraction-addition-v1-17-0", "pr-lc-mcm", catalog.CatalogError, "can be compared"),
    ("ks-pisa-iita-v2", "ks-chain-iita-v2", CompareError, "different tests"),      # both name their items a, b, ...
    ("pr-pisa-iita-v1", "missing", catalog.NotFound, "no structure 'missing'"),
])
def test_what_cannot_be_compared(reader, reference, candidate, error, message):
    with pytest.raises(error, match=message):
        catalog.compare(reader, reference, [candidate])


# --- tests, schemes and counterparts --------------------------------------------------------

def test_items_and_competencies_with_their_texts(reader):
    assert {"id": "item-02", "text": "2/5 + 12/8 = ?"} in catalog.test(reader, TATSUOKA)["items"]
    assert {t["id"]: t["items"] for t in catalog.tests(reader)}[TATSUOKA] == 19
    standards = catalog.scheme(reader, "lc-mcm-fraction-addition")["competencies"]
    assert {c["notation"] for c in standards} >= {"4.NF.A.1", "5.NF.A.1"}
    assert {s["id"]: s["competencies"] for s in catalog.schemes(reader)}[TATSUOKA_SCHEME] == 9
    with pytest.raises(catalog.NotFound):
        catalog.test(reader, "missing")
    with pytest.raises(catalog.NotFound):
        catalog.scheme(reader, "missing")


def test_counterparts_are_the_cq6_answer(reader):
    rows = {(local(r["competency"]), r["match"].removeprefix("skos:"), local(r["counterpart"]), r["relation"],
             local(r["lcOther"]), local(r["ourOther"])) for r in expected("cq6-learning-commons")}
    found = set()
    for scheme_id in ("K-T1", TATSUOKA_SCHEME):
        for c in catalog.counterparts(reader, scheme_id)["competencies"]:
            for x in c["counterparts"]:
                for link in x["links"]:
                    for ours in link["mapped_from"] or [None]:
                        found.add((c["id"], x["match"], x["counterpart"]["id"], link["relation"],
                                   link["competency"]["id"], ours))
    assert found == rows


def test_a_competency_without_a_counterpart_is_listed(reader):
    competencies = {c["id"]: c for c in catalog.counterparts(reader, TATSUOKA_SCHEME)["competencies"]}
    assert len(competencies) == 9
    assert competencies["A6"]["counterparts"] == competencies["A8"]["counterparts"] == []
    assert competencies["A3"]["counterparts"][0]["counterpart"]["notation"] == "5.NF.A.1"
