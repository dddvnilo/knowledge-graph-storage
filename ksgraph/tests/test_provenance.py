"""Metadata graphs written from code must match the hand-written model (ksgraph/provenance.py).

examples/model-example.trig is the model the CQ queries are tested on. Rebuilding four of
its metadata graphs from `Structure` + `Provenance` shows that generated data has exactly
the shape the queries expect.
"""

import json

import pytest
from rdflib import Literal, URIRef
from rdflib.compare import graph_diff, isomorphic, to_isomorphic

from ksgraph import iris
from ksgraph.iris import IdError
from ksgraph.provenance import Agent, Input, Plan, Provenance, ProvenanceError, Structure, meta_graph
from ksgraph.store import REPO_ROOT, parse_rdf_file

MODEL = dict(parse_rdf_file(REPO_ROOT / "examples" / "model-example.trig"))

# The provenance block of a Q-matrix package v0.1, as a package would carry it.
LLM_BLOCK = json.loads("""{
  "origin_type": "llm",
  "agents": [{"id": "llm-model-a", "kind": "software", "name": "model-a", "version": "model-a-2026-01-15"}],
  "plan": {"id": "prompt-qm-v1", "description": "Q-matrix prompt, version 1",
           "text": "Za svaki zadatak navedi koje od datih kompetencija zahteva ..."},
  "parameters": {"temperature": 0.0},
  "inputs": [{"id": "T1-item-texts", "description": "Item texts of test T1"},
             {"id": "K-T1-descriptions", "description": "Descriptions of the competencies in K-T1"}],
  "generated_at": "2026-05-02T10:14:00Z"
}""")

EXPERT = Agent("expert-01", "person", "Expert 01")


def xsd(name: str) -> URIRef:
    return URIRef("http://www.w3.org/2001/XMLSchema#" + name)


def assert_matches_model(ours):
    expected = MODEL[str(ours.identifier)]
    if not isomorphic(ours, expected):
        _, only_ours, only_model = graph_diff(to_isomorphic(ours), to_isomorphic(expected))
        pytest.fail("only generated:\n" + only_ours.serialize(format="nt") +
                    "\nonly in model-example:\n" + only_model.serialize(format="nt"))


class TestReproducesTheModel:
    def test_llm_q_matrix_from_a_package_block(self):
        structure = Structure("qm-llm-T1-r1", "q_matrix", test_id="T1", scheme_id="K-T1", run="r1",
                              label="LLM Q-matrix for T1, run 1", lang="en")
        assert_matches_model(meta_graph(structure, Provenance.from_package(LLM_BLOCK, lang="en")))

    def test_expert_revision(self):
        structure = Structure("qm-expert-T1-v2", "q_matrix", test_id="T1", scheme_id="K-T1", version="v2",
                              revision_of="qm-expert-T1-v1", label="Expert Q-matrix for T1, v2", lang="en")
        provenance = Provenance("expert", (EXPERT,), generated_at="2026-10-05T09:00:00Z")
        assert_matches_model(meta_graph(structure, provenance))

    def test_iita_relation_from_response_data(self):
        structure = Structure("pr-iita-T1", "prerequisite_relation", test_id="T1",
                              label="IITA prerequisite relation for T1", lang="en")
        responses = Input("responses-T1-2026", "Responses to T1, 2026", location="podaci/T1/odgovori-2026.csv",
                          sha256="5" * 64, response_dataset=True, respondent_count=200)
        provenance = Provenance(
            "data_driven", (Agent("daks", "software", "R package DAKS", "2.1.3"),),
            plan=Plan("daks-iita", "DAKS iita(): inductive item tree analysis"),
            parameters={"version": 2}, inputs=(responses,), generated_at="2026-11-01T11:00:00Z", lang="en")
        assert_matches_model(meta_graph(structure, provenance))

    def test_transformation_without_attribution(self):
        structure = Structure("ks-iita-T1", "knowledge_space", test_id="T1",
                              label="Knowledge space of the IITA relation for T1", lang="en")
        provenance = Provenance(
            "transformation", (Agent("kst", "software", "R package kst", "0.5-4"),),
            plan=Plan("kst-kspace", "kst kspace(): knowledge space of a surmise relation"),
            derived_from=("pr-iita-T1",), generated_at="2026-11-01T11:05:00Z", attributed_to=(), lang="en")
        assert_matches_model(meta_graph(structure, provenance))


class TestValues:
    def value_of(self, value):
        g = meta_graph(Structure("s", "q_matrix"), Provenance("expert", (EXPERT,), parameters={"p": value}))
        [literal] = g.objects(None, iris.KS.parameterValue)
        return literal

    def test_parameter_literals(self):
        assert self.value_of(0.5) == Literal("0.5", datatype=xsd("decimal"))
        assert self.value_of(2) == Literal("2", datatype=xsd("integer"))
        assert self.value_of(True) == Literal("true", datatype=xsd("boolean"))
        assert self.value_of("cosine") == Literal("cosine")

    def test_times_are_written_in_utc(self):
        g = meta_graph(Structure("s", "q_matrix"),
                       Provenance("expert", (EXPERT,), generated_at="2026-05-02T12:14:00+02:00"))
        assert Literal("2026-05-02T10:14:00Z", datatype=xsd("dateTime")) in set(g.objects(iris.structure("s"), None))


class TestRejects:
    @pytest.mark.parametrize("structure, provenance, message", [
        (Structure("s", "q_matrix"), Provenance("expert", (EXPERT,), parameters={"seed": None}), "has no value"),
        (Structure("s", "q_matrix"), Provenance("expert", (EXPERT,), generated_at="2026-05-02T10:14"),
         "has no time zone"),
        (Structure("s", "q_matrix"), Provenance("expert", (Agent("e", "person", version="1"),)),
         "only software agents have a version"),
        (Structure("s", "q_matrix"), Provenance("expert", (EXPERT,), attributed_to=("other",)),
         "attributed_to names agents that are not listed"),
        (Structure("s", "q_matrix"), Provenance("expert", ()), "at least one agent"),
        (Structure("s", "q_matrix"), Provenance("expert", (EXPERT, EXPERT)), "agent ids repeat"),
        (Structure("s", "q_matrix"), Provenance("guess", (EXPERT,)), "unknown activity"),
        (Structure("s", "table"), Provenance("expert", (EXPERT,)), "unknown structure kind"),
        (Structure("s", "q_matrix", revision_of="s"), Provenance("expert", (EXPERT,)), "revision of itself"),
        (Structure("s", "q_matrix"), Provenance("expert", (EXPERT,), inputs=(Input("i", sha256="ABC"),)),
         "64 lowercase hex"),
    ])
    def test_incomplete_or_ambiguous_data(self, structure, provenance, message):
        with pytest.raises(ProvenanceError, match=message):
            meta_graph(structure, provenance)

    def test_ids_that_cannot_be_iris(self):
        with pytest.raises(IdError, match="structure id 'a/b'"):
            meta_graph(Structure("a/b", "q_matrix"), Provenance("expert", (EXPERT,)))
        with pytest.raises(IdError, match="agent id"):
            meta_graph(Structure("s", "q_matrix"), Provenance("expert", (Agent("expert 01", "person"),)))
