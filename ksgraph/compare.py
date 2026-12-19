"""Measures for comparing structures (task T2; README.md, section Evaluating and comparing structures).

Every function compares a *reference* with a *candidate* over the same items (or competencies);
for agreement between sources without ground truth, the symmetric measures (F1, Jaccard,
Hamming, SHD, kappa) do not depend on which one is called the reference. Rates whose
denominator is 0 are None (undefined), except F1 of two empty relations, which is 1.

Prerequisite relations: sets of links (a, b), "a is a prerequisite of b", without reflexive
links. Three modes decide which link sets are compared:

  closure   closure(candidate) vs closure(reference): what each structure implies.
            The default and fairest mode.
  hasse     the candidate as given vs the Hasse diagram of the reference: only direct links
            count, so redundant but correct links of the candidate are false positives.
  lenient   as in kst-transformer (src/util/metrics.py, metrics_lenient): TP = candidate links
            implied by the reference, FP = candidate links not implied by it, FN = direct
            (Hasse) reference links the candidate misses; implied-only reference links that
            the candidate does not state are not counted at all.

  tp, fp, fn, tn, precision, recall, f1 = 2tp / (2tp + fp + fn), hamming = fp + fn,
  hamming_normalised = hamming / n(n-1) (lenient: / (tp + tn + fp + fn), as kst-transformer),
  jaccard = tp / |union| and shd (closure and hasse modes only). SHD (structural Hamming
  distance) counts the pairs {a, b} whose links differ, so a reversed link is one error.

Q-matrices: cells (item, competency) -> 1, 0 or None (unknown). Cells unknown in either matrix
are left out and counted in `unknown`.

  tp (1 in both), tn (0 in both), fp (over-specified: candidate 1, reference 0),
  fn (under-specified: candidate 0, reference 1), accuracy (= Qval QRR), hamming = fp + fn,
  tpr = tp / (tp + fn), tnr = tn / (tn + fp), osr = fp / cells and usr = fn / cells (Qval zOSR,
  zUSR: over all compared cells), vrr (Qval zVRR: share of items whose whole row agrees,
  over items without unknown cells) and Cohen's kappa (as CQ2). Qval's zTPR / zTNR evaluate a
  corrected matrix against the original one and are not these rates.

Knowledge spaces: families of states (sets of items). precision and recall of the candidate's
states, the symmetric difference of the two families, and the mean distance from each state
of one family to the closest state of the other (distance = size of the symmetric difference).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from itertools import combinations
from typing import TypeVar

from . import iris
from .checks import closure
from .export import space_payload
from .iris import KS
from .qmatrix import QMatrixError, from_graph

MODES = ("closure", "hasse", "lenient")
Link = tuple[str, str]
Cells = Mapping[tuple[str, str], "int | None"]


class CompareError(ValueError):
    """The structures cannot be compared as they are (e.g. different items)."""


def _ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


# --------------------------------------------------------------------------- prerequisite relations

def hasse(links: Iterable[Link]) -> set[Link]:
    """The direct links of a relation: a Hasse diagram of its transitive closure.

    Equivalent items (a cycle such as a -> b -> a) have no unique reduction; they are kept as
    a cycle through the class in id order, and classes are linked through their smallest ids.
    The closure of the result is the closure of `links`.
    """
    closed = closure(set(links))
    nodes = {x for link in closed for x in link}
    cls = {x: frozenset({x} | {y for y in nodes if (x, y) in closed and (y, x) in closed}) for x in nodes}
    result = set()
    for members in set(cls.values()):
        ordered = sorted(members)
        if len(ordered) > 1:
            result |= set(zip(ordered, ordered[1:] + ordered[:1]))
    classes = set(cls.values())
    above = {(x, y) for x in classes for y in classes
             if x != y and (min(x), min(y)) in closed}
    for x, y in above:
        if not any((x, z) in above and (z, y) in above for z in classes):
            result.add((min(x), min(y)))
    return result


@dataclass(frozen=True)
class RelationComparison:
    mode: str
    n: int
    tp: int
    fp: int
    fn: int
    tn: int
    precision: float | None
    recall: float | None
    f1: float
    hamming: int
    hamming_normalised: float | None
    jaccard: float | None
    shd: int | None

    def as_dict(self) -> dict:
        return asdict(self)


def compare_relations(reference: Iterable[Link], candidate: Iterable[Link], nodes: Iterable[str],
                      mode: str = "closure") -> RelationComparison:
    """Compare two prerequisite relations over the same nodes (items or competencies)."""
    if mode not in MODES:
        raise CompareError(f"unknown mode {mode!r} (known: {', '.join(MODES)})")
    nodes = set(nodes)
    reference, candidate = set(map(tuple, reference)), set(map(tuple, candidate))
    for name, links in (("reference", reference), ("candidate", candidate)):
        outside = {x for link in links for x in link} - nodes
        if outside:
            raise CompareError(f"the {name} links nodes that are not compared: {sorted(outside)}")
        if any(a == b for a, b in links):
            raise CompareError(f"the {name} has reflexive links")
    n = len(nodes)
    pairs = n * (n - 1)
    ref_closed = closure(reference)

    if mode == "lenient":
        cand = candidate
        tp, fp = len(cand & ref_closed), len(cand - ref_closed)
        fn = len(hasse(reference) - cand)
        tn = pairs - len(cand | ref_closed)
        shd = jaccard = None
        hamming_normalised = _ratio(fp + fn, tp + tn + fp + fn)
    else:
        ref = ref_closed if mode == "closure" else hasse(reference)
        cand = closure(candidate) if mode == "closure" else candidate
        tp, fp, fn = len(cand & ref), len(cand - ref), len(ref - cand)
        tn = pairs - len(cand | ref)
        jaccard = _ratio(tp, len(cand | ref))
        shd = sum(1 for a, b in combinations(sorted(nodes), 2)
                  if ((a, b) in ref, (b, a) in ref) != ((a, b) in cand, (b, a) in cand))
        hamming_normalised = _ratio(fp + fn, pairs)
    return RelationComparison(
        mode=mode, n=n, tp=tp, fp=fp, fn=fn, tn=tn,
        precision=_ratio(tp, tp + fp), recall=_ratio(tp, tp + fn),
        f1=1.0 if 2 * tp + fp + fn == 0 else 2 * tp / (2 * tp + fp + fn),
        hamming=fp + fn, hamming_normalised=hamming_normalised, jaccard=jaccard, shd=shd)


def relation_differences(reference: Iterable[Link], candidate: Iterable[Link],
                         mode: str = "closure") -> tuple[set[Link], set[Link]]:
    """(links only in the reference, links only in the candidate): the fn and fp of `compare_relations`."""
    if mode not in MODES:
        raise CompareError(f"unknown mode {mode!r} (known: {', '.join(MODES)})")
    reference, candidate = set(map(tuple, reference)), set(map(tuple, candidate))
    if mode == "closure":
        candidate = closure(candidate)
    wanted = closure(reference) if mode == "closure" else hasse(reference)
    allowed = wanted if mode == "hasse" else closure(reference)
    return wanted - candidate, candidate - allowed


# --------------------------------------------------------------------------- Q-matrices

@dataclass(frozen=True)
class QMatrixComparison:
    cells: int          # compared cells: known in both matrices
    unknown: int        # cells left out: unknown in at least one matrix
    tp: int
    tn: int
    fp: int
    fn: int
    accuracy: float | None
    hamming: int
    tpr: float | None
    tnr: float | None
    osr: float | None
    usr: float | None
    vrr: float | None
    kappa: float | None

    def as_dict(self) -> dict:
        return asdict(self)


def cells_of(qm) -> dict[tuple[str, str], int | None]:
    """The cells of a ksgraph.qmatrix.QMatrix (or anything with items, competencies and cells)."""
    return {(i, c): v for i, row in zip(qm.items, qm.cells) for c, v in zip(qm.competencies, row)}


def _same_cells(matrices: Sequence[Cells]) -> None:
    keys = set(matrices[0])
    for m in matrices[1:]:
        if set(m) != keys:
            raise CompareError("Q-matrices can only be compared over the same items and competencies; "
                               f"cells only in one of them: {sorted(keys ^ set(m))[:5]}")


def compare_qmatrices(reference: Cells, candidate: Cells) -> QMatrixComparison:
    _same_cells([reference, candidate])
    known = [k for k in reference if reference[k] is not None and candidate[k] is not None]
    tp = sum(1 for k in known if reference[k] == 1 and candidate[k] == 1)
    tn = sum(1 for k in known if reference[k] == 0 and candidate[k] == 0)
    fp = sum(1 for k in known if reference[k] == 0 and candidate[k] == 1)
    fn = sum(1 for k in known if reference[k] == 1 and candidate[k] == 0)
    n = len(known)

    rows: dict[str, list[tuple[str, str]]] = {}
    for item, comp in reference:
        rows.setdefault(item, []).append((item, comp))
    complete = [cells for cells in rows.values()
                if all(reference[k] is not None and candidate[k] is not None for k in cells)]
    recovered = sum(1 for cells in complete if all(reference[k] == candidate[k] for k in cells))

    ones_ref, ones_cand = tp + fn, tp + fp
    chance = ones_ref * ones_cand + (n - ones_ref) * (n - ones_cand)
    kappa = (n * (tp + tn) - chance) / (n * n - chance) if n * n != chance else None
    return QMatrixComparison(
        cells=n, unknown=len(reference) - n, tp=tp, tn=tn, fp=fp, fn=fn,
        accuracy=_ratio(tp + tn, n), hamming=fp + fn,
        tpr=_ratio(tp, tp + fn), tnr=_ratio(tn, tn + fp), osr=_ratio(fp, n), usr=_ratio(fn, n),
        vrr=_ratio(recovered, len(complete)), kappa=kappa)


def fleiss_kappa(matrices: Sequence[Cells]) -> float | None:
    """Agreement of several Q-matrices on the cells known in all of them (Fleiss' kappa).

    Each cell is a subject, each matrix a rater, 1 and 0 the categories. None when all
    ratings fall in one category (agreement by chance is then complete).
    """
    if len(matrices) < 2:
        raise CompareError("Fleiss' kappa needs at least two Q-matrices")
    _same_cells(matrices)
    raters = len(matrices)
    subjects = [k for k in matrices[0] if all(m[k] is not None for m in matrices)]
    if not subjects:
        return None
    ones = [sum(m[k] for m in matrices) for k in subjects]
    agreement = sum(c * (c - 1) + (raters - c) * (raters - c - 1) for c in ones) / (raters * (raters - 1))
    p_bar = agreement / len(subjects)
    p1 = sum(ones) / (raters * len(subjects))
    p_e = p1 * p1 + (1 - p1) * (1 - p1)
    return (p_bar - p_e) / (1 - p_e) if p_e != 1 else None


# --------------------------------------------------------------------------- knowledge spaces

@dataclass(frozen=True)
class SpaceComparison:
    common: int
    only_reference: int
    only_candidate: int
    precision: float | None
    recall: float | None
    symmetric_difference: int
    distance_candidate_to_reference: float | None
    distance_reference_to_candidate: float | None

    def as_dict(self) -> dict:
        return asdict(self)


def compare_spaces(reference: Iterable[Iterable[str]], candidate: Iterable[Iterable[str]]) -> SpaceComparison:
    ref = {frozenset(s) for s in reference}
    cand = {frozenset(s) for s in candidate}

    def mean_distance(source, target):
        if not source or not target:
            return None
        return sum(min(len(k ^ m) for m in target) for k in source) / len(source)

    common = len(ref & cand)
    return SpaceComparison(
        common=common, only_reference=len(ref - cand), only_candidate=len(cand - ref),
        precision=_ratio(common, len(cand)), recall=_ratio(common, len(ref)),
        symmetric_difference=len(ref ^ cand),
        distance_candidate_to_reference=mean_distance(cand, ref),
        distance_reference_to_candidate=mean_distance(ref, cand))


# --------------------------------------------------------------------------- from the graph

def relation_from_graph(select, structure_id: str) -> tuple[set[str], set[Link]]:
    """Covered nodes (items or competencies, as IRIs) and links of a relation, as the source states them.

    `select` runs a SELECT query (ksgraph.export.dataset_select or Virtuoso).
    """
    s = iris.structure(iris.local(structure_id))
    rows = select(f"""SELECT ?node ?successor WHERE {{ GRAPH <{s}> {{
        {{ <{s}> <{KS.coversItem}> ?node }} UNION {{ <{s}> <{KS.coversCompetency}> ?node }}
        OPTIONAL {{ ?node <{KS.prerequisiteOf}> ?successor }} }} }}""")
    if not rows:
        raise CompareError(f"{structure_id}: no relation with covered items or competencies in the store")
    return {r["node"] for r in rows}, {(r["node"], r["successor"]) for r in rows if "successor" in r}


def short(iri: str) -> str:
    """An item or competency IRI as its local id, other IRIs unchanged."""
    parsed = iris.parse_item(iri) or iris.parse_competency(iri)
    return parsed[1] if parsed else iri


COMPARABLE = ("q_matrix", "prerequisite_relation", "knowledge_space")


def load_comparable(select, structure_id: str, what: str):
    """A structure of kind `what` (one of COMPARABLE) in the form `compare_loaded` takes."""
    if what == "prerequisite_relation":
        return relation_from_graph(select, structure_id)
    if what == "knowledge_space":
        payload = space_payload(select, structure_id)
        return payload["items"], [{i for i, v in zip(payload["items"], row) if v} for row in payload["states"]]
    try:
        return cells_of(from_graph(select, structure_id))
    except QMatrixError as e:
        raise CompareError(str(e)) from e


def compare_loaded(what: str, reference, candidate, mode: str = "closure"):
    """Compare two structures of kind `what`, both from `load_comparable`."""
    if what == "q_matrix":
        return compare_qmatrices(reference, candidate)
    if what == "knowledge_space":
        if reference[0] != candidate[0]:
            raise CompareError("the knowledge spaces cover different items; map them first")
        return compare_spaces(reference[1], candidate[1])
    (ref_nodes, ref_links), (cand_nodes, cand_links) = reference, candidate
    if ref_nodes != cand_nodes:
        raise CompareError("the relations cover different items or competencies; map them first")
    return compare_relations(ref_links, cand_links, ref_nodes, mode)


# --------------------------------------------------------------------------- several sources

T = TypeVar("T")
R = TypeVar("R")


def pairwise(structures: Mapping[str, T], compare: Callable[[T, T], R]) -> dict[tuple[str, str], R]:
    """`compare(a, b)` for every ordered pair of different structures: a source x source matrix."""
    return {(a, b): compare(structures[a], structures[b])
            for a in structures for b in structures if a != b}
