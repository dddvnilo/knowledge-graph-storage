"""Deterministic TriG files (ksgraph/trig.py)."""

import os
import subprocess
import sys
import textwrap

import pytest
from rdflib.compare import isomorphic

from ksgraph.store import REPO_ROOT, parse_rdf_file
from ksgraph.trig import to_trig, write_trig

MODEL = parse_rdf_file(REPO_ROOT / "examples" / "model-example.trig")

# Builds metadata graphs with blank nodes and prints them as TriG; run in fresh processes.
SCRIPT = textwrap.dedent("""
    from ksgraph.provenance import Agent, Input, Plan, Provenance, Structure, meta_graph
    from ksgraph.trig import to_trig
    graphs = [meta_graph(Structure(f"s{n}", "prerequisite_relation", test_id="T"), Provenance(
        "data_driven", (Agent("daks", "software", "DAKS", "2.1.3"), Agent("r", "software", "R", "4.4.2")),
        plan=Plan("daks.iita", "IITA"), parameters={"version": n, "alpha": 0.5, "mode": "x"},
        inputs=(Input("responses", "Responses", sha256="0" * 64, response_dataset=True),),
        generated_at="2026-12-06T10:00:00Z")) for n in (1, 2, 3)]
    print(to_trig(graphs, header="# generated"), end="")
""")


def test_every_model_graph_survives_writing_and_reading(tmp_path):
    path = tmp_path / "model.trig"
    write_trig(path, (g for _, g in MODEL))
    written = dict(parse_rdf_file(path))
    assert set(written) == {iri for iri, _ in MODEL}
    for iri, g in MODEL:
        assert isomorphic(written[iri], g), iri


def test_same_graphs_give_the_same_bytes_in_any_process_and_order():
    outputs = set()
    for seed in ("1", "2"):
        env = {**os.environ, "PYTHONHASHSEED": seed}
        outputs.add(subprocess.run([sys.executable, "-c", SCRIPT], cwd=REPO_ROOT, env=env,
                                   capture_output=True, text=True, check=True).stdout)
    assert len(outputs) == 1
    [text] = outputs
    assert text.startswith("# generated\n\n@prefix ")
    assert "_:s1.association" in text and "_:s3.parameter.2" in text


def test_graph_order_does_not_matter():
    graphs = [g for _, g in MODEL if "meta/" in str(g.identifier) and "iita" not in str(g.identifier)]
    assert to_trig(graphs) == to_trig(list(reversed(graphs)))


def test_header_must_be_comments_and_failure_keeps_the_old_file(tmp_path):
    path = tmp_path / "x.trig"
    path.write_text("old", encoding="utf-8")
    with pytest.raises(ValueError, match="comments"):
        write_trig(path, [g for _, g in MODEL], header="not a comment")
    assert path.read_text(encoding="utf-8") == "old"
    assert list(tmp_path.iterdir()) == [path]
