"""Description and provenance of a structure, written as its metadata graph.

`Provenance` holds what PROV-O records about how a structure came about, in the shape of
the `provenance` block of the Q-matrix package v0.1, so that every source (a package, a
platform run, ...) only has to fill it in. `meta_graph` writes it, together with the
description of the structure (`Structure`), as the graph `meta:{id}`, following
ontology/README.md:

- the structure: its type, label, test and scheme, version or run, prov:wasGeneratedBy,
  prov:wasAttributedTo, prov:wasDerivedFrom (every input and structure it was made from,
  including the one it revises), prov:wasRevisionOf, prov:generatedAtTime;
- the activity `activity:{id}`: its class, prov:wasAssociatedWith every agent,
  prov:used every input, the plan through a prov:Association with the first agent,
  parameters, start and end time;
- every agent, plan and input it mentions, so that the graph is self-contained.

Blank nodes get ids derived from the structure id, so writing the same data twice gives
the same TriG file.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal

from rdflib import BNode, Graph, Literal
from rdflib.namespace import PROV, RDF, RDFS, XSD

from . import iris
from .iris import KS

STRUCTURE_CLASSES = {
    "q_matrix": KS.QMatrix,
    "prerequisite_relation": KS.PrerequisiteRelation,
    "knowledge_space": KS.KnowledgeSpace,
    "learning_progression": KS.LearningProgression,
    "competency_mapping": KS.CompetencyMapping,
}
ACTIVITY_CLASSES = {
    "expert": KS.ExpertElicitation,
    "query": KS.QueryProcedure,
    "llm": KS.LLMElicitation,
    "data_driven": KS.DataDrivenDerivation,
    "transformation": KS.Transformation,
    "import": KS.Import,
    "competency_alignment": KS.CompetencyAlignment,
}
AGENT_CLASSES = {"person": PROV.Person, "software": PROV.SoftwareAgent, "organization": PROV.Organization}
SHA256 = re.compile(r"^[0-9a-f]{64}$")


class ProvenanceError(ValueError):
    """The description cannot be written without guessing."""


@dataclass(frozen=True)
class Agent:
    id: str
    kind: str                       # "person", "software" or "organization"
    name: str | None = None         # rdfs:label, without a language
    version: str | None = None      # software only: exact version or model identifier


@dataclass(frozen=True)
class Plan:
    id: str
    label: str | None = None        # what the plan is, e.g. "Q-matrix prompt, version 1"
    text: str | None = None         # the plan itself, e.g. the full prompt


@dataclass(frozen=True)
class Input:
    """Something the activity used that is not a structure in the store."""

    id: str
    label: str | None = None
    location: str | None = None     # path, URL or DOI
    sha256: str | None = None
    response_dataset: bool = False  # ks:ResponseDataset instead of prov:Entity
    respondent_count: int | None = None


@dataclass(frozen=True)
class Provenance:
    activity: str                   # a key of ACTIVITY_CLASSES
    agents: tuple[Agent, ...]
    plan: Plan | None = None        # followed by the first agent
    parameters: dict = field(default_factory=dict)
    inputs: tuple[Input, ...] = ()
    derived_from: tuple[str, ...] = ()            # ids of structures it was made from
    generated_at: str | None = None               # ISO 8601 with time zone; None if unknown
    started_at: str | None = None
    ended_at: str | None = None
    attributed_to: tuple[str, ...] | None = None  # agent ids; None means every agent
    lang: str | None = None                       # language of plan and input labels

    @classmethod
    def from_package(cls, block: dict, *, lang: str | None) -> "Provenance":
        """The `provenance` block of a Q-matrix package v0.1 (already validated)."""
        plan = block.get("plan")
        return cls(
            activity=block["origin_type"],
            agents=tuple(Agent(a["id"], a["kind"], a.get("name"), a.get("version")) for a in block["agents"]),
            plan=Plan(plan["id"], plan.get("description"), plan.get("text")) if plan else None,
            parameters=dict(block.get("parameters", {})),
            inputs=tuple(Input(i["id"], i.get("description"), i.get("location"), i.get("sha256"))
                         for i in block.get("inputs", [])),
            generated_at=block.get("generated_at"),
            lang=lang,
        )


@dataclass(frozen=True)
class Structure:
    id: str
    kind: str                       # a key of STRUCTURE_CLASSES
    test_id: str | None = None
    scheme_id: str | None = None
    version: str | None = None      # deliberate version of the same source (v1, v2)
    run: str | None = None          # independent repeated run (r1, r2)
    revision_of: str | None = None  # id of the structure this version replaces
    label: str | None = None
    lang: str | None = None         # language of the label


def meta_graph(structure: Structure, provenance: Provenance) -> Graph:
    """The metadata graph of `structure`. Raises ProvenanceError for incomplete or ambiguous data."""
    sid = iris.local(structure.id, "structure id")
    _validate(structure, provenance)
    s, a = iris.structure(sid), iris.activity(sid)
    g = Graph(identifier=iris.meta(sid))

    # The structure.
    g.add((s, RDF.type, STRUCTURE_CLASSES[structure.kind]))
    if structure.label:
        g.add((s, RDFS.label, Literal(structure.label, lang=structure.lang)))
    if structure.test_id:
        g.add((s, KS.forTest, iris.test(structure.test_id)))
    if structure.scheme_id:
        g.add((s, KS.usesScheme, iris.scheme(structure.scheme_id)))
    if structure.kind == "prerequisite_relation":
        g.add((s, KS.closureGraph, iris.closure(sid)))
    if structure.version:
        g.add((s, KS.versionLabel, Literal(structure.version)))
    if structure.run:
        g.add((s, KS.runLabel, Literal(structure.run)))
    g.add((s, PROV.wasGeneratedBy, a))
    attributed = [x.id for x in provenance.agents] if provenance.attributed_to is None else provenance.attributed_to
    for agent_id in attributed:
        g.add((s, PROV.wasAttributedTo, iris.agent(agent_id)))
    used = [iris.source(i.id) for i in provenance.inputs]
    used += [iris.structure(x) for x in provenance.derived_from]
    if structure.revision_of:
        previous = iris.structure(structure.revision_of)
        g.add((s, PROV.wasRevisionOf, previous))
        used.append(previous)
    for entity in used:
        g.add((s, PROV.wasDerivedFrom, entity))
        g.add((a, PROV.used, entity))
    if provenance.generated_at:
        g.add((s, PROV.generatedAtTime, _datetime(provenance.generated_at, "generated_at")))

    # The activity.
    g.add((a, RDF.type, ACTIVITY_CLASSES[provenance.activity]))
    for agent in provenance.agents:
        g.add((a, PROV.wasAssociatedWith, iris.agent(agent.id)))
    if provenance.plan:
        association = BNode(f"{sid}.association")
        g.add((a, PROV.qualifiedAssociation, association))
        g.add((association, RDF.type, PROV.Association))
        g.add((association, PROV.agent, iris.agent(provenance.agents[0].id)))
        g.add((association, PROV.hadPlan, iris.plan(provenance.plan.id)))
    for n, (name, value) in enumerate(sorted(provenance.parameters.items())):
        parameter = BNode(f"{sid}.parameter.{n}")
        g.add((a, KS.hasParameter, parameter))
        g.add((parameter, RDF.type, KS.Parameter))
        g.add((parameter, KS.parameterName, Literal(name)))
        g.add((parameter, KS.parameterValue, _value(name, value)))
    if provenance.started_at:
        g.add((a, PROV.startedAtTime, _datetime(provenance.started_at, "started_at")))
    if provenance.ended_at:
        g.add((a, PROV.endedAtTime, _datetime(provenance.ended_at, "ended_at")))

    # Everything it mentions, described in full (the graph is self-contained).
    for agent in provenance.agents:
        ag = iris.agent(agent.id)
        g.add((ag, RDF.type, AGENT_CLASSES[agent.kind]))
        if agent.name:
            g.add((ag, RDFS.label, Literal(agent.name)))
        if agent.version:
            g.add((ag, KS.softwareVersion, Literal(agent.version)))
    if provenance.plan:
        p = iris.plan(provenance.plan.id)
        g.add((p, RDF.type, PROV.Plan))
        if provenance.plan.label:
            g.add((p, RDFS.label, Literal(provenance.plan.label, lang=provenance.lang)))
        if provenance.plan.text:
            g.add((p, KS.planText, Literal(provenance.plan.text)))
    for i in provenance.inputs:
        e = iris.source(i.id)
        g.add((e, RDF.type, KS.ResponseDataset if i.response_dataset else PROV.Entity))
        if i.label:
            g.add((e, RDFS.label, Literal(i.label, lang=provenance.lang)))
        if i.respondent_count is not None:
            g.add((e, KS.respondentCount, Literal(i.respondent_count)))
        if i.location:
            g.add((e, KS.location, Literal(i.location)))
        if i.sha256:
            g.add((e, KS.sha256, Literal(i.sha256)))
    return g


def _validate(structure: Structure, provenance: Provenance) -> None:
    def fail(message: str):
        raise ProvenanceError(f"{structure.id}: {message}")

    if structure.kind not in STRUCTURE_CLASSES:
        fail(f"unknown structure kind {structure.kind!r} (known: {', '.join(STRUCTURE_CLASSES)})")
    if provenance.activity not in ACTIVITY_CLASSES:
        fail(f"unknown activity {provenance.activity!r} (known: {', '.join(ACTIVITY_CLASSES)})")
    if structure.revision_of == structure.id:
        fail("a structure cannot be a revision of itself")
    if not provenance.agents:
        fail("provenance needs at least one agent")
    ids = [x.id for x in provenance.agents]
    if len(set(ids)) != len(ids):
        fail(f"agent ids repeat: {ids}")
    for agent in provenance.agents:
        iris.local(agent.id, "agent id")
        if agent.kind not in AGENT_CLASSES:
            fail(f"agent {agent.id}: unknown kind {agent.kind!r} (known: {', '.join(AGENT_CLASSES)})")
        if agent.version is not None and agent.kind != "software":
            fail(f"agent {agent.id}: only software agents have a version")
    if provenance.attributed_to is not None and not set(provenance.attributed_to) <= set(ids):
        fail(f"attributed_to names agents that are not listed: {sorted(set(provenance.attributed_to) - set(ids))}")
    if provenance.plan:
        iris.local(provenance.plan.id, "plan id")
    input_ids = [i.id for i in provenance.inputs]
    if len(set(input_ids)) != len(input_ids):
        fail(f"input ids repeat: {input_ids}")
    for i in provenance.inputs:
        iris.local(i.id, "input id")
        if i.sha256 is not None and not SHA256.match(i.sha256):
            fail(f"input {i.id}: sha256 must be 64 lowercase hex digits")
    for x in provenance.derived_from:
        iris.local(x, "structure id")
    for name, value in provenance.parameters.items():
        if not isinstance(name, str) or not name:
            fail(f"parameter names must be non-empty strings, got {name!r}")
        if value is None:
            fail(f"parameter {name!r} has no value; leave it out or give its value")


def _value(name: str, value) -> Literal:
    """A parameter value as a literal. Numbers become xsd:integer or xsd:decimal, as in Turtle."""
    if isinstance(value, bool) or isinstance(value, (int, Decimal, str)):
        return Literal(value)
    if isinstance(value, float):
        return Literal(Decimal(repr(value)))
    raise ProvenanceError(f"parameter {name!r}: unsupported value {value!r}")


def _datetime(value: str, what: str) -> Literal:
    """An xsd:dateTime in UTC. A time without a time zone is ambiguous and rejected."""
    try:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        raise ProvenanceError(f"{what}: {value!r} is not an ISO 8601 date and time") from None
    if moment.tzinfo is None:
        raise ProvenanceError(f"{what}: {value!r} has no time zone")
    text = moment.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    return Literal(text, datatype=XSD.dateTime)
