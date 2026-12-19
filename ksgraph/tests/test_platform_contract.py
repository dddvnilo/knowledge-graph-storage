"""What the graph relies on in the KST platform (platform/core/ksplatform).

ksgraph reads platform runs (AnalysisRun.to_dict()) and recomputes the platform's content
hashes. If the platform changes either, these tests fail, and ksgraph/platform_run.py or
ksgraph/export.py has to follow. The platform's code is imported from platform/core
without installing it; it has no dependencies.
"""

import dataclasses
import sys

import pytest

from ksgraph.export import relation_hash, structure_hash
from ksgraph.platform_run import ANALYSES, RUN_FIELDS
from ksgraph.store import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT / "platform" / "core"))
ksplatform = pytest.importorskip("ksplatform")

OUTPUT_KINDS = {"prerequisite_relation": "prerequisite_relation", "knowledge_space": "knowledge_structure"}


def test_a_run_records_the_fields_the_adapter_reads():
    fields = {f.name for f in dataclasses.fields(ksplatform.AnalysisRun)}
    assert set(RUN_FIELDS) <= fields, f"AnalysisRun no longer has {sorted(set(RUN_FIELDS) - fields)}"


def test_content_hashes_are_the_platforms():
    relation = ksplatform.PrerequisiteRelation(["c", "a", "b"], [("b", "c"), ("a", "b")])
    assert relation_hash(relation.to_payload()) == relation.content_hash
    structure = ksplatform.KnowledgeStructure(["b", "a"], [[0, 0], [0, 1], [1, 1]])
    assert structure_hash(structure.to_payload()) == structure.content_hash


# Analyses of the platform's own repository (github.com/andro02/kst-platform) that the copy in platform/ lacks.
NOT_IN_THE_COPY = {"pks.ita"}


@pytest.mark.parametrize("analysis_id", sorted(ANALYSES))
def test_supported_analyses_exist_with_the_expected_input_and_output(analysis_id):
    if analysis_id in NOT_IN_THE_COPY and analysis_id not in {a.id for a in ksplatform.list_analyses()}:
        pytest.skip(f"the copy in platform/ is older than {analysis_id}")
    analysis = ksplatform.get_analysis(analysis_id)
    assert list(analysis.inputs) == [ANALYSES[analysis_id].input]
    assert analysis.output_kind == OUTPUT_KINDS[ANALYSES[analysis_id].kind]
