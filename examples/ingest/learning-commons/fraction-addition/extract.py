"""Extract the fraction-addition example from a Learning Commons JSONL export."""

import argparse
import csv
import json
from collections.abc import Iterator
from pathlib import Path

ANCHOR = "5.NF.A.1"
FRACTION_PREFIXES = ("3.NF.", "4.NF.", "5.NF.")
RELATIONSHIP_TYPES = {"buildsTowards", "relatesTo"}
STANDARD_COLUMNS = (
    "lc_id", "code", "description", "case_uri", "author", "license", "attribution",
)
RELATIONSHIP_COLUMNS = (
    "lc_id", "type", "source_id", "source_code", "target_id", "target_code",
    "author", "license", "attribution",
)


def jsonl_rows(path: Path, markers: tuple[bytes, ...]) -> Iterator[dict]:
    with path.open("rb") as source:
        for number, line in enumerate(source, start=1):
            if not any(marker in line for marker in markers):
                continue
            try:
                yield json.loads(line)
            except ValueError as exc:
                raise ValueError(f"{path}:{number}: invalid JSON") from exc


def extract(nodes: Path, relationships: Path) -> tuple[list[dict], list[dict]]:
    candidates = {}
    for node in jsonl_rows(nodes, (b".NF.",)):
        if "StandardsFrameworkItem" not in node.get("labels", ()):
            continue
        props = node["properties"]
        code = props.get("statementCode") or ""
        if props.get("jurisdiction") != "Multi-State" or props.get("academicSubject") != "Mathematics":
            continue
        if not code.startswith(FRACTION_PREFIXES):
            continue
        candidates[node["identifier"]] = {
            "lc_id": node["identifier"],
            "code": code,
            "description": props["description"],
            "case_uri": props["caseIdentifierURI"],
            "author": props["author"],
            "license": props["license"],
            "attribution": props["attributionStatement"],
        }

    anchors = [node_id for node_id, row in candidates.items() if row["code"] == ANCHOR]
    if len(anchors) != 1:
        raise ValueError(f"Expected one Multi-State {ANCHOR} standard, found {len(anchors)}")
    anchor = anchors[0]
    selected = {anchor}
    links = []
    for link in jsonl_rows(relationships, (b"buildsTowards", b"relatesTo")):
        if link.get("label") not in RELATIONSHIP_TYPES:
            continue
        props = link["properties"]
        if props.get("author") != "Student Achievement Partners":
            continue
        source, target = link["source_identifier"], link["target_identifier"]
        if source not in candidates or target not in candidates:
            continue
        if anchor in (source, target):
            selected.update((source, target))
        links.append({
            "lc_id": link["identifier"],
            "type": link["label"],
            "source_id": source,
            "source_code": candidates[source]["code"],
            "target_id": target,
            "target_code": candidates[target]["code"],
            "author": props["author"],
            "license": props["license"],
            "attribution": props["attributionStatement"],
        })

    standards = sorted((candidates[node_id] for node_id in selected), key=lambda row: row["code"])
    edges = [row for row in links if {row["source_id"], row["target_id"]} <= selected]
    edges.sort(key=lambda row: (row["source_code"], row["target_code"], row["type"], row["lc_id"]))
    if not any(row["type"] == "buildsTowards" and anchor in (row["source_id"], row["target_id"]) for row in edges):
        raise ValueError(f"No buildsTowards links for {ANCHOR} in the selected fraction standards")
    if len({row["code"] for row in standards}) != len(standards):
        raise ValueError("The selected standards include duplicate statement codes")
    if len({row["lc_id"] for row in edges}) != len(edges):
        raise ValueError("The selected links include duplicate relationship identifiers")
    return standards, edges


def write_csv(path: Path, columns: tuple[str, ...], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nodes", type=Path, required=True)
    parser.add_argument("--relationships", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()

    standards, links = extract(args.nodes, args.relationships)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_csv(args.output_dir / "standards.csv", STANDARD_COLUMNS, standards)
    write_csv(args.output_dir / "relationships.csv", RELATIONSHIP_COLUMNS, links)
    print(f"Wrote {len(standards)} standards and {len(links)} relationships")


if __name__ == "__main__":
    main()
