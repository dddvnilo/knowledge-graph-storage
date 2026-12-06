#!/usr/bin/env python3
"""
platform_run.py - runs one analysis of the KST platform and saves the run as JSON
(AnalysisRun.to_dict()), the input of `python -m ksgraph.platform_run`.

It needs the platform and R, so it runs in the platform's Docker image, with the repository
mounted at /repo. Nothing in platform/ is changed. From the repository root:

  docker compose -f platform/docker-compose.yml run --rm --no-deps -v "<repository>:/repo" -w /repo app \
      python3 tools/platform_run.py daks.iita --responses examples/platform/data/pisa.csv \
          --param version=2 --out examples/platform/runs/pr-pisa-iita-v2.run.json

where <repository> is "$PWD" in bash and "${PWD}" in PowerShell. An analysis of a relation
in the graph takes the relation exported from the graph (outside Docker) as input:

  python tools/export.py pr-pisa-iita-v2 --out relation.json
  docker compose ... python3 tools/platform_run.py kst.space --relation relation.json --out ...

Parameters are name=value; a value is read as JSON (2, 0.5, true) or else as text.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from ksplatform import PrerequisiteRelation, ResponseDataset, run_analysis


def parameter(text: str) -> tuple[str, object]:
    name, sep, value = text.partition("=")
    if not sep or not name:
        raise argparse.ArgumentTypeError(f"expected name=value, got {text!r}")
    try:
        return name, json.loads(value)
    except json.JSONDecodeError:
        return name, value


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Run one KST platform analysis and save the run as JSON.")
    parser.add_argument("analysis", help="analysis id, e.g. daks.iita or kst.space")
    parser.add_argument("--responses", type=Path, help="response CSV (input 'responses')")
    parser.add_argument("--relation", type=Path, help="prerequisite relation as JSON (input 'relation')")
    parser.add_argument("--param", type=parameter, action="append", default=[], help="parameter name=value")
    parser.add_argument("--out", type=Path, required=True, help="where the run is written")
    args = parser.parse_args(argv)

    inputs = {}
    if args.responses:
        inputs["responses"] = ResponseDataset.from_csv_file(args.responses)
    if args.relation:
        inputs["relation"] = PrerequisiteRelation.from_payload(json.loads(args.relation.read_text(encoding="utf-8")))
    run = run_analysis(args.analysis, inputs, dict(args.param))

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(run.to_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {args.out}: {run.analysis_id}, inputs {run.input_hashes}")


if __name__ == "__main__":
    main()
