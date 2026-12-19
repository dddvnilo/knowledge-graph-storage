"""The CQ queries in queries/ on the files in store.toml, without Virtuoso.

tools/cq.py runs the queries on Virtuoso and compares the results with queries/expected/.
This test runs the same queries with rdflib on the same data and compares them with the same
files, normalised by the same code (tools/cq.py), so that queries and expected results can be
checked without Docker. Virtuoso stays the reference: `python tools/cq.py` must pass there too.

Numbers are compared as numbers: the engines choose different types for the same value
(rdflib sums integers to xsd:decimal, Virtuoso to xsd:integer).
"""

import csv
import sys
from collections import Counter

import pytest
from rdflib import BNode, URIRef

from ksgraph import iris
from ksgraph.store import IMPORTED, MANIFEST, REPO_ROOT, load_dataset

sys.path.insert(0, str(REPO_ROOT / "tools"))
import cq  # noqa: E402

QUERIES = sorted((REPO_ROOT / "queries").glob("*.rq"))


@pytest.fixture(scope="module")
def dataset():
    ds = load_dataset(MANIFEST, exclude=IMPORTED.glob("*.trig"))   # local imports are not in the expected results
    ds.default_union = True        # a pattern outside GRAPH sees every graph, as on Virtuoso
    return ds


def binding(term) -> dict | None:
    """An rdflib term as a binding of a SPARQL JSON result, which tools/cq.py reads."""
    if term is None:
        return None
    if isinstance(term, URIRef):
        return {"type": "uri", "value": str(term)}
    if isinstance(term, BNode):
        return {"type": "bnode", "value": str(term)}
    return {"type": "literal", "value": str(term), "datatype": str(term.datatype or "")}


def number_as_number(value: str) -> str:
    """A value normalised as tools/cq.py does, with every number written as x.xxxx."""
    value = cq.normalise(value)
    return f"{float(value):.4f}" if cq.INTEGER.match(value) or cq.DECIMAL.match(value) else value


@pytest.mark.parametrize("path", QUERIES, ids=lambda p: p.stem)
def test_query_gives_the_expected_answer(dataset, path):
    expected = cq.EXPECTED / f"{path.stem}.csv"
    if not expected.exists():
        pytest.skip(f"no {expected.name}")
    result = dataset.query(path.read_text(encoding="utf-8"))
    got = Counter(tuple(number_as_number(cq.cell(binding(row[v]))) for v in result.vars) for row in result)
    with expected.open(encoding="utf-8", newline="") as f:
        header, *rows = [row for row in csv.reader(f) if row]
    want = Counter(tuple(number_as_number(v) for v in row) for row in rows)
    assert [str(v) for v in result.vars] == header
    assert got == want, f"missing {sorted(want - got)}; unexpected {sorted(got - want)}"


def test_cq6_keeps_neighbors_without_a_local_mapping():
    ds = load_dataset(MANIFEST)
    mapping = ds.graph(iris.structure("cm-K-T1-lc-mcm"))
    mapping.remove((iris.competency("K-T1", "reduce"), None, None))

    query = (REPO_ROOT / "queries" / "cq6-learning-commons.rq").read_text(encoding="utf-8")
    expand = iris.competency("K-T1", "expand")
    neighbors = {(str(row.relation), row.lcOther, row.ourOther) for row in ds.query(query) if row.competency == expand}
    assert neighbors == {
        ("hasPrerequisite", iris.competency("lc-mcm", "4.NF.A.1"), None),
        ("hasPrerequisite", iris.competency("lc-mcm", "4.NF.B.3"), iris.competency("K-T1", "add")),
    }
