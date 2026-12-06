"""Rules of the data model that the store does not enforce (ksgraph/checks.py).

Each rule is tested on a small valid store (VALID) changed in one place: the change must
produce exactly the expected message, and nothing else.
"""

import pytest
from rdflib import Dataset

from ksgraph.checks import check, closure
from ksgraph.store import MANIFEST, load_dataset

PREFIXES = """
@prefix ks:       <https://example.org/ks#> .
@prefix prov:     <http://www.w3.org/ns/prov#> .
@prefix skos:     <http://www.w3.org/2004/02/skos/core#> .
@prefix rdfs:     <http://www.w3.org/2000/01/rdf-schema#> .
@prefix test:     <https://example.org/data/test/> .
@prefix scheme:   <https://example.org/data/scheme/> .
@prefix struct:   <https://example.org/data/structure/> .
@prefix meta:     <https://example.org/data/meta/> .
@prefix closure:  <https://example.org/data/closure/> .
@prefix agent:    <https://example.org/data/agent/> .
@prefix activity: <https://example.org/data/activity/> .
@prefix t:        <https://example.org/data/test/T/item/> .
@prefix k:        <https://example.org/data/scheme/K/competency/> .
@prefix ex:       <urn:ex:> .
"""

# A test with two items, a scheme with two competencies, a Q-matrix with one unknown
# cell and a prerequisite relation, each with its metadata.
VALID = """
test:T   { test:T a ks:Test ; ks:hasItem t:a , t:b .  t:a a ks:Item .  t:b a ks:Item . }
scheme:K { scheme:K a ks:CompetencyScheme .
           k:x a ks:Competency ; skos:inScheme scheme:K .
           k:y a ks:Competency ; skos:inScheme scheme:K . }

struct:qm { struct:qm ks:coversItem t:a , t:b ; ks:coversCompetency k:x , k:y .
            t:a ks:requires k:x .  t:b ks:requires k:x , k:y .
            [] a ks:QEntry ; ks:item t:a ; ks:competency k:y ; ks:value ks:Unknown . }
meta:qm   { struct:qm a ks:QMatrix ; ks:forTest test:T ; ks:usesScheme scheme:K ;
                prov:wasGeneratedBy activity:qm ; prov:wasAttributedTo agent:e .
            activity:qm a ks:ExpertElicitation ; prov:wasAssociatedWith agent:e .
            agent:e a prov:Person ; rdfs:label "Expert" . }

struct:pr  { struct:pr ks:coversItem t:a , t:b .  t:a ks:prerequisiteOf t:b . }
closure:pr { t:a ks:prerequisiteOf t:b . }
meta:pr    { struct:pr a ks:PrerequisiteRelation ; ks:forTest test:T ; ks:closureGraph closure:pr ;
                 prov:wasGeneratedBy activity:pr .
             activity:pr a ks:ExpertElicitation ; prov:wasAssociatedWith agent:e .
             agent:e a prov:Person ; rdfs:label "Expert" . }
"""

REVISION = """
struct:qm2 { struct:qm2 ks:coversItem t:a , t:b ; ks:coversCompetency k:x , k:y .  t:a ks:requires k:x . }
meta:qm2   { struct:qm2 a ks:QMatrix ; ks:forTest test:T ; ks:usesScheme scheme:K ;
                 prov:wasRevisionOf struct:qm ; prov:wasDerivedFrom struct:qm ;
                 prov:wasGeneratedBy activity:qm2 .
             activity:qm2 a ks:ExpertElicitation . }
"""


def dataset(trig: str) -> Dataset:
    ds = Dataset()
    ds.parse(data=PREFIXES + trig, format="trig")
    return ds


def errors(extra: str = "", replace: tuple = (), base: str = VALID) -> list[str]:
    """Errors of the valid store with `extra` added and each (old, new) replaced."""
    for old, new in replace:
        assert old in base, f"test setup: {old!r} not found"
        base = base.replace(old, new)
    return check(dataset(base + extra))


def one_error(*args, **kwargs) -> str:
    found = errors(*args, **kwargs)
    assert len(found) == 1, found
    return found[0]


def test_closure_adds_implied_links_without_reflexive_ones():
    assert closure({(1, 2), (2, 3)}) == {(1, 2), (2, 3), (1, 3)}
    assert closure({(1, 2), (2, 1)}) == {(1, 2), (2, 1)}


def test_repository_store_follows_the_rules():
    assert check(load_dataset(MANIFEST)) == []


def test_valid_store_and_valid_revision_pass():
    assert errors() == []
    assert errors(REVISION) == []


class TestClosureAndScope:
    def test_closure_graph_must_match_the_stated_links(self):
        ds = dataset("""
            ex:s   { ex:s ks:coversItem ex:a, ex:b, ex:c .
                     ex:a ks:prerequisiteOf ex:b .  ex:b ks:prerequisiteOf ex:c . }
            ex:c-s { ex:a ks:prerequisiteOf ex:b .  ex:b ks:prerequisiteOf ex:c . }
            ex:m-s { ex:s ks:closureGraph ex:c-s . }
        """)
        [error] = check(ds)
        assert error.startswith("closure of <urn:ex:s>: missing <urn:ex:a> -> <urn:ex:c>")

    def test_links_must_stay_inside_the_declared_scope(self):
        [error] = check(dataset("ex:s { ex:s ks:coversItem ex:a, ex:b .  ex:a ks:prerequisiteOf ex:x . }"))
        assert error.endswith("uses <urn:ex:x> outside the declared scope")

    def test_q_entries_must_stay_inside_the_declared_scope(self):
        error = one_error("struct:qm { [] a ks:QEntry ; ks:item t:a ; ks:competency k:z ; ks:value ks:Unknown . }")
        assert error.endswith("a ks:QEntry uses <https://example.org/data/scheme/K/competency/z> "
                              "outside the declared scope")


class TestMetadata:
    def test_structure_needs_a_metadata_graph(self):
        assert "has no metadata graph" in one_error("struct:orphan { struct:orphan ks:coversItem t:a . }")

    def test_exactly_one_structure_type(self):
        error = one_error("meta:qm { struct:qm a ks:KnowledgeSpace . }")
        assert "exactly one structure type; found ks:KnowledgeSpace, ks:QMatrix" in error

    def test_type_only_in_the_own_metadata_graph(self):
        error = one_error("meta:pr { struct:qm a ks:QMatrix . }")
        assert "is typed ks:QMatrix in <https://example.org/data/meta/pr>" in error

    def test_metadata_without_content(self):
        error = one_error("meta:ghost { struct:ghost a ks:QMatrix ; prov:wasGeneratedBy activity:qm . }")
        assert "describes <https://example.org/data/structure/ghost>, which has no content graph" in error

    def test_activity_must_be_typed(self):
        error = one_error(replace=[("activity:qm a ks:ExpertElicitation ;", "activity:qm")])
        assert "activity <https://example.org/data/activity/qm> has no type" in error

    def test_prerequisite_relation_names_its_closure_graph(self):
        error = one_error(replace=[("ks:closureGraph closure:pr ;", "")])
        assert "must name its closure graph <https://example.org/data/closure/pr>" in error


class TestMembers:
    def test_covered_items_belong_to_the_test(self):
        found = errors(replace=[("ks:hasItem t:a , t:b", "ks:hasItem t:a")])
        assert len(found) == 2                     # both structures cover t:b
        assert all("covers items that are not in the test graph" in e for e in found)

    def test_covered_items_need_one_test(self):
        error = one_error(replace=[("struct:pr a ks:PrerequisiteRelation ; ks:forTest test:T ;",
                                    "struct:pr a ks:PrerequisiteRelation ;")])
        assert "covers items, so its metadata must name exactly one test (ks:forTest); found 0" in error

    def test_covered_competencies_belong_to_the_scheme(self):
        error = one_error(replace=[("k:y a ks:Competency ; skos:inScheme scheme:K .", "k:y a ks:Competency .")])
        assert "covers competencies that are not in the scheme graph" in error


class TestCells:
    def test_one_q_entry_per_cell(self):
        error = one_error("struct:qm { [] a ks:QEntry ; ks:item t:a ; ks:competency k:y ; ks:value ks:Unknown . }")
        assert "2 ks:QEntry nodes for the cell" in error

    @pytest.mark.parametrize("extra, replace, message", [
        ("", [("ks:value ks:Unknown", "ks:value ks:Required")], "has ks:Required but no ks:requires link"),
        ("struct:qm { [] a ks:QEntry ; ks:item t:b ; ks:competency k:y ; ks:value ks:NotRequired . }", [],
         "has ks:NotRequired but a ks:requires link"),
        ("struct:qm { [] a ks:QEntry ; ks:item t:b ; ks:competency k:x ; ks:value ks:Unknown . }", [],
         "has ks:Unknown but a ks:requires link"),
    ])
    def test_value_agrees_with_the_requires_link(self, extra, replace, message):
        assert message in one_error(extra, replace=replace)

    def test_entry_needs_item_competency_and_value(self):
        error = one_error(replace=[("; ks:value ks:Unknown", "")])
        assert "needs exactly one ks:item, ks:competency and ks:value; found 1, 1, 0" in error

    def test_confidence_between_0_and_1(self):
        error = one_error(replace=[("ks:value ks:Unknown .", "ks:value ks:Unknown ; ks:confidence 1.5 .")])
        assert "has confidence 1.5" in error


class TestRevisions:
    def test_revision_needs_was_derived_from(self):
        error = one_error(REVISION.replace("prov:wasDerivedFrom struct:qm ;", ""))
        assert "needs prov:wasDerivedFrom" in error

    def test_revision_of_an_unknown_structure(self):
        error = one_error(REVISION.replace("struct:qm ;", "struct:missing ;"))
        assert "is a revision of <https://example.org/data/structure/missing>, which is not a structure" in error

    def test_revision_of_a_different_kind_of_structure(self):
        found = errors(REVISION.replace("struct:qm ;", "struct:pr ;"))
        assert any("differs in rdf:type" in e for e in found)
        assert any("differs in ks:usesScheme" in e for e in found)


class TestSharedDescriptions:
    def test_agent_is_described_the_same_everywhere(self):
        error = one_error(replace=[('rdfs:label "Expert" . }\n\nstruct:pr', 'rdfs:label "Other" . }\n\nstruct:pr')])
        assert error.startswith("<https://example.org/data/agent/e> has 2 different values for rdfs:label")

    def test_one_text_per_language(self):
        assert errors('test:T { t:a ks:text "Prvi"@sr , "First"@en . }') == []
        error = one_error('test:T { t:a ks:text "Prvi"@sr . }  struct:pr { t:a ks:text "Drugi"@sr . }')
        assert "has 2 different values for ks:text @sr" in error

    def test_one_software_version_per_agent(self):
        error = one_error('meta:qm { agent:e ks:softwareVersion "1.0" . }  meta:pr { agent:e ks:softwareVersion "2.0" . }')
        assert "different values for ks:softwareVersion" in error
