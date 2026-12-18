"""Compare the Virtuoso export and a flexpydcm model with the source Tatsuoka matrix."""

import argparse
import hashlib
from importlib.metadata import version
import json
from pathlib import Path

import pandas as pd
from flexpydcm import DINA, Model
from pandas.testing import assert_frame_equal


SOURCE = Path(__file__).resolve().parents[2] / "ingest/qmatrix/tatsuoka-1992"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path, help="Q-matrix CSV exported from Virtuoso")
    parser.add_argument("reference", type=Path, help="where to write the canonical source CSV for the R check")
    args = parser.parse_args()

    metadata = json.loads((SOURCE / "expert.metadata.json").read_text(encoding="utf-8"))
    item_ids = {row["source_label"]: row["id"] for row in metadata["items"]}
    skill_ids = {column["source_label"]: column["id"] for column in metadata["competencies"]}
    source = pd.read_csv(SOURCE / "expert.csv", dtype={"zadatak": str}).set_index("zadatak")
    source = source.rename(index=item_ids, columns=skill_ids, errors="raise").rename_axis("item")
    if source.shape != (19, 9) or not source.isin([0, 1]).to_numpy().all():
        raise ValueError("expected a binary source Q-matrix with 19 items and 9 attributes")

    exported = pd.read_csv(args.export, dtype={"item": str}).set_index("item")
    assert_frame_equal(exported, source, check_dtype=False, check_exact=True)

    model = Model.uniform(DINA(), q_matrix=exported)
    received = pd.DataFrame(model.q_matrix, index=pd.Index(model.item_names, name="item"),
                            columns=model.attribute_names)
    assert_frame_equal(received, source, check_dtype=False, check_exact=True)
    source.to_csv(args.reference, lineterminator="\n")
    fingerprint = hashlib.sha256(args.export.read_bytes()).hexdigest()
    print(f"flexpydcm {version('flexpydcm')}: {len(received.index)} item ids, "
          f"{len(received.columns)} attribute ids, {received.size} identical cells")
    print(f"Virtuoso export SHA-256: {fingerprint}")


if __name__ == "__main__":
    main()
