"""Results of the KST platform (platform/) as structures in the graph.

The platform records every analysis it runs as an AnalysisRun
(platform/core/ksplatform/analyses/_base.py). Saved as JSON with `AnalysisRun.to_dict()`
(tools/platform_run.py does this), it is the input here: a *run file* `<name>.run.json`.
What the run does not know, namely which structure it becomes, which test its items belong
to and where the response file lives, comes from a *spec file* `<name>.spec.json` next to it:

    {
      "lang": "en",
      "structure": {"id": "pr-pisa-iita-v2", "label": "..."},
      "test": {"id": "pisa-2003", "label": "..."},
      "responses": {"id": "responses-pisa-2003", "file": "examples/platform/data/pisa.csv", "label": "..."}
    }

An analysis of a relation names it with "relation": "<structure id>" instead of "responses".

Nothing is taken on trust: the response file must have the hash the run recorded and the
run's items as its columns, and a relation used as input must be in the graph with the hash
the run recorded. Only the analyses in ANALYSES are converted; others are rejected.

    python -m ksgraph.platform_run RUN.json [RUN.json ...] --out-dir DIR

writes DIR/<structure id>.trig for every run, after checking the new graphs together with
everything in store.toml (ksgraph/checks.py). If anything fails, no file is written. Paths
in spec files are relative to the folder of the manifest, i.e. the repository root.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
from dataclasses import dataclass
from pathlib import Path

from rdflib import Dataset, Graph

from . import iris
from .checks import check, closure
from .content import ContentError, graph_of_test, knowledge_space_graph, prerequisite_relation_graphs
from .export import ExportError, dataset_select, kind, relation_hash, relation_payload
from .iris import KS
from .provenance import Agent, Input, Plan, Provenance, ProvenanceError, Structure, meta_graph
from .store import MANIFEST, REPO_ROOT, StoreFileError, load_dataset
from .trig import write_trig

# Fields of AnalysisRun.to_dict() read here (test_platform_contract.py checks they exist).
RUN_FIELDS = ("analysis_id", "package", "params", "input_hashes", "started_at", "finished_at",
              "environment", "result")


@dataclass(frozen=True)
class Analysis:
    kind: str           # structure kind written to the graph
    activity: str       # provenance activity (ksgraph/provenance.py)
    plan: str           # label of the plan, i.e. of the platform analysis
    input: str          # the analysis's only input: "responses" or "relation"
    attributed: bool    # whether the structure is attributed to the package (not for computations)


ANALYSES = {
    "daks.iita": Analysis("prerequisite_relation", "data_driven",
                          "DAKS iita(): inductive item tree analysis", "responses", True),
    "pks.ita": Analysis("prerequisite_relation", "data_driven",
                        "pks ita(): item tree analysis", "responses", True),
    "kst.space": Analysis("knowledge_space", "transformation",
                          "kst kspace(): knowledge space spanned by a prerequisite relation", "relation", False),
}

SPEC_KEYS = {"lang": None, "structure": {"id", "label"}, "test": {"id", "label"},
             "responses": {"id", "file", "label"}, "relation": None}


class RunError(ValueError):
    """The run cannot be converted without guessing."""


def convert(run: dict, spec: dict, store: Dataset, *, root: Path = REPO_ROOT,
            responses: bytes | None = None) -> list[Graph]:
    """Graphs of one run: the test with its items, the content (and closure), the metadata.

    `store` holds the graph as it is, to find relations the run used. `responses` is the content
    of the response file when it is not under `root`; the spec's `file` is then only recorded.
    """
    missing = [f for f in RUN_FIELDS if f not in run]
    if missing:
        raise RunError(f"the run lacks {', '.join(missing)}; is it AnalysisRun.to_dict()?")
    analysis_id = run["analysis_id"]
    analysis = ANALYSES.get(analysis_id)
    if analysis is None:
        raise RunError(f"analysis {analysis_id!r} is not supported (supported: {', '.join(ANALYSES)})")
    _check_spec(spec, analysis_id, analysis)
    sid, test_id, lang = spec["structure"]["id"], spec["test"]["id"], spec.get("lang")
    if set(run["input_hashes"]) != {analysis.input}:
        raise RunError(f"{sid}: a {analysis_id} run has one input, {analysis.input!r}; "
                       f"this one has {sorted(run['input_hashes'])}")
    used_hash = run["input_hashes"][analysis.input]
    result = run["result"]
    items = list(result.get("items", []))

    inputs, derived_from = (), ()
    if analysis.input == "responses":
        inputs = (_responses(spec["responses"], used_hash, items, sid, root, responses),)
    else:
        derived_from = (_relation(spec["relation"], used_hash, items, test_id, sid, store),)
    agents = _agents(run, sid)

    try:
        if analysis.kind == "prerequisite_relation":
            pairs = [tuple(p) for p in result.get("pairs", [])]
            if result.get("relation_form") == "transitive_closure" and closure(set(pairs)) != set(pairs):
                raise RunError(f"{sid}: the run says its relation is transitively closed, but it is not")
            content = prerequisite_relation_graphs(sid, test_id, items, pairs)
        else:
            content = (knowledge_space_graph(sid, test_id, items, result.get("states", [])),)
        test = graph_of_test(test_id, items, label=spec["test"].get("label"), lang=lang)
        structure = Structure(sid, analysis.kind, test_id=test_id, label=spec["structure"].get("label"), lang=lang)
        provenance = Provenance(
            analysis.activity, agents,
            plan=Plan(analysis_id, analysis.plan),
            parameters=dict(run["params"]),
            inputs=inputs,
            derived_from=derived_from,
            generated_at=run["finished_at"],
            started_at=run["started_at"],
            ended_at=run["finished_at"],
            attributed_to=(agents[0].id,) if analysis.attributed else (),
            lang=lang,
        )
        meta = meta_graph(structure, provenance)
    except (ContentError, ProvenanceError, iris.IdError) as e:
        raise RunError(str(e)) from e
    return [test, *content, meta]


def _check_spec(spec: dict, analysis_id: str, analysis: Analysis) -> None:
    if not isinstance(spec, dict):
        raise RunError("the spec must be a JSON object")
    unknown = set(spec) - set(SPEC_KEYS)
    if unknown:
        raise RunError(f"the spec has unknown fields: {', '.join(sorted(unknown))}")
    other = "relation" if analysis.input == "responses" else "responses"
    for key in ("structure", "test", analysis.input):
        if key not in spec:
            raise RunError(f"the spec of a {analysis_id} run needs {key!r}")
    if other in spec:
        raise RunError(f"the spec has {other!r}, which a {analysis_id} run does not use")
    for key, fields in SPEC_KEYS.items():
        if fields is None or key not in spec:
            continue
        value = spec[key]
        if not isinstance(value, dict) or "id" not in value:
            raise RunError(f"spec field {key!r} must be an object with an 'id'")
        if set(value) - fields:
            raise RunError(f"spec field {key!r} has unknown fields: {', '.join(sorted(set(value) - fields))}")
    if analysis.input == "responses" and "file" not in spec["responses"]:
        raise RunError("spec field 'responses' needs 'file', the response file the run used")


def _responses(desc: dict, used_hash: str, items: list[str], sid: str, root: Path, data: bytes | None) -> Input:
    """The response file, checked against what the run recorded."""
    if data is None:
        try:
            data = (root / desc["file"]).read_bytes()
        except OSError as e:
            raise RunError(f"{sid}: cannot read the response file {desc['file']}: {e}") from e
    actual = hashlib.sha256(data).hexdigest()
    if actual != used_hash:
        raise RunError(f"{sid}: {desc['file']} has SHA-256 {actual[:12]}…, but the run used a file with "
                       f"{used_hash[:12]}…; the file changed after the run (line endings?) or the spec names "
                       f"another file")
    rows = [row for row in csv.reader(io.StringIO(data.decode("utf-8-sig"))) if any(c.strip() for c in row)]
    header = [c.strip() for c in rows[0]] if rows else []
    if header != items:
        raise RunError(f"{sid}: the columns of {desc['file']} {header} are not the run's items {items}")
    return Input(desc["id"], desc.get("label"), location=desc["file"], sha256=actual,
                 response_dataset=True, respondent_count=len(rows) - 1)


def _relation(relation_id: str, used_hash: str, items: list[str], test_id: str, sid: str, store: Dataset) -> str:
    """The relation the run used, which must be in the graph unchanged."""
    select = dataset_select(store)
    try:
        found = kind(select, relation_id)
        if found != "prerequisite_relation":
            raise ExportError(f"{relation_id} is a {found.replace('_', ' ')}, not a prerequisite relation")
        payload = relation_payload(select, relation_id)
    except (ExportError, iris.IdError) as e:
        raise RunError(f"{sid}: input relation: {e}") from e
    if relation_hash(payload) != used_hash:
        raise RunError(f"{sid}: the relation {relation_id} in the graph is not the one the run used "
                       f"(its content hash differs)")
    if sorted(payload["items"]) != sorted(items):
        raise RunError(f"{sid}: the run's items {items} are not those of {relation_id} {payload['items']}")
    tests = set(store.graph(iris.meta(relation_id)).objects(iris.structure(relation_id), KS.forTest))
    if tests != {iris.test(test_id)}:
        raise RunError(f"{sid}: {relation_id} is not a relation of test {test_id}")
    return relation_id


def _agents(run: dict, sid: str) -> tuple[Agent, ...]:
    """The analysis package first (it follows the plan), then the other packages, then R."""
    environment = run["environment"]
    packages = environment.get("packages") or {}
    main = run["package"]
    if main not in packages:
        raise RunError(f"{sid}: the run's environment does not record the version of {main}")
    order = [main] + sorted(p for p in packages if p != main)
    agents = [Agent(f"r-{p.lower()}-{packages[p]}", "software", f"R package {p}", str(packages[p])) for p in order]
    if environment.get("r_version"):
        agents.append(Agent(f"r-{environment['r_version']}", "software", "R", str(environment["r_version"])))
    return tuple(agents)


# --------------------------------------------------------------------------- files

def spec_path(run_path: Path) -> Path:
    if not run_path.name.endswith(".run.json"):
        raise RunError(f"{run_path}: run files are named <name>.run.json")
    return run_path.with_name(run_path.name[: -len(".run.json")] + ".spec.json")


def _read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise RunError(f"{path}: {e}") from e


def build(run_paths: list[Path], out_dir: Path, *, manifest: Path = MANIFEST,
          root: Path = REPO_ROOT) -> dict[Path, tuple[Path, list[Graph], str]]:
    """Convert the runs and check them with the store: {output file: (run file, graphs, test id)}."""
    jobs = []
    for run_path in run_paths:
        run, spec = _read_json(run_path), _read_json(spec_path(run_path))
        structure = spec.get("structure") if isinstance(spec, dict) else None
        sid = structure.get("id") if isinstance(structure, dict) else None
        if not isinstance(sid, str):
            raise RunError(f"{spec_path(run_path)}: needs structure.id")
        jobs.append((run_path, run, spec, out_dir / f"{iris.local(sid, 'structure id')}.trig"))
    outputs = [job[3] for job in jobs]
    if len(set(outputs)) != len(outputs):
        raise RunError("two runs have the same structure id")

    store = load_dataset(manifest, root=root, exclude=outputs)
    jobs.sort(key=lambda job: ("relation" in job[2], str(job[0])))   # relations before their analyses
    built = {}
    for run_path, run, spec, out in jobs:
        try:
            graphs = convert(run, spec, store, root=root)
        except RunError as e:
            raise RunError(f"{run_path.name}: {e}") from e
        for g in graphs:
            target = store.graph(g.identifier)
            for t in g:
                target.add(t)
        built[out] = (run_path, graphs, spec["test"]["id"])

    errors = check(store)
    if errors:
        raise RunError("the new graphs break rules of the data model:\n  " + "\n  ".join(errors))
    return built


def _header(run_path: Path, root: Path) -> str:
    try:
        name = run_path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        name = run_path.name
    return (f"# Generated by `python -m ksgraph.platform_run` from {name} and its .spec.json.\n"
            f"# Do not edit by hand: change the run or the spec and regenerate.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Convert KST platform runs into TriG files of the graph.")
    parser.add_argument("runs", nargs="+", type=Path, help="run files <name>.run.json, each with <name>.spec.json")
    parser.add_argument("--out-dir", required=True, type=Path, help="where <structure id>.trig files are written")
    parser.add_argument("--manifest", type=Path, default=MANIFEST, help="the store the new data is checked with")
    args = parser.parse_args(argv)
    root = args.manifest.resolve().parent
    try:
        built = build(args.runs, args.out_dir, manifest=args.manifest, root=root)
    except (RunError, StoreFileError, iris.IdError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    for out, (run_path, graphs, test_id) in built.items():
        write_trig(out, graphs, prefixes={"t": f"{iris.test(test_id)}/item/"}, header=_header(run_path, root))
        print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
