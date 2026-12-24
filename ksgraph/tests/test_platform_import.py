"""Import of platform steps (ksgraph/platform_import.py), with a stand-in for the platform's API.

The stand-in answers as github.com/andro02/kst-platform does, with the saved runs of
examples/platform/. Each test has a small store of its own, copied from data/.
"""

import json
import shutil

import pytest
import requests
from rdflib import Literal
from rdflib.namespace import RDFS

from ksgraph import catalog, iris
from ksgraph.checks import check
from ksgraph.iris import KS
from ksgraph.platform_import import AlreadyExists, Importer, Platform, PlatformError, Request
from ksgraph.platform_run import RunError
from ksgraph.reader import FileStore, StoreUnavailable
from ksgraph.store import REPO_ROOT, load_dataset

EXAMPLES = REPO_ROOT / "examples" / "platform"
RUN = "3843f20a-c1ab-4ee8-881c-4714fcc1e03e"
DATASET = "75c6dc44-4ba9-4601-90c7-30177438c361"
URL = "http://platform:8000"


def saved(name: str) -> dict:
    return json.loads((EXAMPLES / "runs" / f"{name}.run.json").read_text(encoding="utf-8"))


def detail(dataset: str = "pisa", **changes) -> dict:
    """GET /api/runs/{id} for a pipeline that derives two relations, builds a space and checks its fit."""
    return {
        "id": RUN, "status": "succeeded", "error": None, "failed_step": None, "data": {"answers": DATASET},
        "spec": {"steps": [
            {"id": "derive", "analysis": "daks.iita", "inputs": {"responses": "data.answers"}},
            {"id": "ita", "analysis": "pks.ita", "inputs": {"responses": "data.answers"}},
            {"id": "space", "analysis": "kst.space", "inputs": {"relation": "derive"}},
            {"id": "fit", "analysis": "kst.validate", "inputs": {"structure": "space", "responses": "data.answers"}}]},
        "results": {"derive": saved(f"pr-{dataset}-iita-v2"), "ita": saved(f"pr-{dataset}-ita"),
                    "space": saved(f"ks-{dataset}-iita-v2"), "fit": {"analysis_id": "kst.validate"}},
        **changes,
    }


@pytest.fixture
def platform(monkeypatch):
    """Answers of the platform by path; a test changes them to change what the platform says."""
    sent = []
    answers = {
        "headers sent": sent,
        f"/api/runs/{RUN}": detail(),
        f"/api/datasets/{DATASET}": {"id": DATASET, "name": "pisa.csv"},
        f"/api/datasets/{DATASET}/content": (EXAMPLES / "data" / "pisa.csv").read_bytes(),
    }

    def get(url, headers, timeout):
        sent.append(headers)
        answer = answers.get(url.removeprefix(URL), 404)
        if isinstance(answer, Exception):
            raise answer
        response = requests.Response()
        response.status_code = answer if isinstance(answer, int) else 200
        response._content = (b"" if isinstance(answer, int) else answer if isinstance(answer, bytes)
                             else json.dumps(answer).encode("utf-8"))
        return response

    monkeypatch.setattr(requests, "get", get)
    return answers


def importer(root, *files: str, store=None) -> Importer:
    """An importer over a store with the given files of data/."""
    for file in files:
        target = root / "data" / file
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO_ROOT / "data" / file, target)
    manifest = root / "store.toml"
    manifest.write_text('[[load]]\nfiles = "data/**/*.trig"\n', encoding="utf-8")
    return Importer(Platform(URL, public_url="https://kst.example"),
                    store or FileStore(load_dataset(manifest, root=root)), manifest=manifest)


def request(step="derive", structure_id="pr-new", **more) -> Request:
    return Request(run=RUN, step=step, structure_id=structure_id, **more)


# --- the platform's key ----------------------------------------------------------------------

def test_the_key_goes_with_every_request(tmp_path, platform):
    im = importer(tmp_path, "chain-sim/pr-chain-iita-v1.trig")
    im.platform = Platform(URL, token="secret")
    im.platform_step(request(test_id="math-1"))               # reads the run, the dataset and its file
    assert len(platform["headers sent"]) >= 3
    assert all(h == {"Authorization": "Token secret"} for h in platform["headers sent"])


@pytest.mark.parametrize("token, message", [(None, "needs a key: set KG_PLATFORM_TOKEN"),
                                            ("wrong", "refused the key in KG_PLATFORM_TOKEN")])
def test_a_missing_or_wrong_key_is_named(tmp_path, platform, token, message):
    platform[f"/api/runs/{RUN}"] = 401
    im = importer(tmp_path, "pisa/pr-pisa-iita-v3.trig")
    im.platform = Platform(URL, token=token)
    with pytest.raises(PlatformError, match=message):
        im.platform_step(request())


# --- what is imported ------------------------------------------------------------------------

def test_responses_the_graph_knows_keep_their_description_and_test(tmp_path, platform):
    im = importer(tmp_path, "pisa/pr-pisa-iita-v3.trig")
    assert im.platform_step(request("ita", label="ITA from the platform")) == "pr-new"
    old, new = (catalog.structure(im.store, s) for s in ("pr-pisa-iita-v3", "pr-new"))
    assert (new["label"], new["test"]) == ("ITA from the platform", "pisa-2003-daks")
    assert new["provenance"]["inputs"] == old["provenance"]["inputs"]         # one dataset, not a second one
    assert len(catalog.content(im.store, "pr-new")["pairs"]) == 5


def test_the_file_alone_gives_the_same_structure_after_a_rebuild(tmp_path, platform):
    im = importer(tmp_path, "pisa/pr-pisa-iita-v3.trig")
    im.platform_step(request())
    file = tmp_path / "data" / "imported" / "pr-new.trig"
    assert file.read_text(encoding="utf-8").startswith(f"# Imported through the HTTP API from run {RUN}, step derive,")
    rebuilt = load_dataset(im.manifest, root=tmp_path)
    assert check(rebuilt) == []
    assert catalog.structure(FileStore(rebuilt), "pr-new") == catalog.structure(im.store, "pr-new")

    # The file describes its test and responses itself, also without the file they came from.
    (tmp_path / "data" / "pisa" / "pr-pisa-iita-v3.trig").unlink()
    alone = load_dataset(im.manifest, root=tmp_path)
    assert check(alone) == []
    for subject in (iris.test("pisa-2003-daks"), iris.source("responses-pisa-2003-daks")):
        assert list(alone.quads((subject, RDFS.label, None, None)))


def test_new_responses_need_a_test_and_point_to_the_platform(tmp_path, platform):
    im = importer(tmp_path, "chain-sim/pr-chain-iita-v1.trig")
    with pytest.raises(RunError, match="say which test"):
        im.platform_step(request())
    im.platform_step(request(test_id="math-1", test_label="Mathematics 1"))
    [source] = catalog.structure(im.store, "pr-new")["provenance"]["inputs"]
    assert source["id"] == f"responses-math-1-{source['sha256'][:8]}"
    assert source["label"] == "pisa.csv" and source["respondents"] == 340
    assert source["location"] == f"https://kst.example/api/datasets/{DATASET}/content"
    assert catalog.test(im.store, "math-1")["label"] == "Mathematics 1"

    im.platform_step(request("ita", "pr-new-2"))                              # known from now on
    assert catalog.structure(im.store, "pr-new-2")["test"] == "math-1"


def test_a_space_is_linked_to_the_relation_it_was_made_from(tmp_path, platform):
    im = importer(tmp_path, "pisa/pr-pisa-iita-v3.trig")
    with pytest.raises(RunError, match="import the step that made it first"):
        im.platform_step(request("space", "ks-new"))
    im.platform_step(request("derive", "pr-new"))
    im.platform_step(request("space", "ks-new"))
    assert catalog.structure(im.store, "ks-new")["provenance"]["derived_from"] == ["pr-new"]

    im.platform_step(request("derive", "pr-same"))                            # now two relations are equal
    with pytest.raises(RunError, match="pr-new, pr-same; say which one"):
        im.platform_step(request("space", "ks-new-2"))
    with pytest.raises(RunError, match="is not the one this step used"):
        im.platform_step(request("space", "ks-new-2", relation="pr-pisa-iita-v3"))
    im.platform_step(request("space", "ks-new-2", relation="pr-same"))
    assert catalog.structure(im.store, "ks-new-2")["provenance"]["derived_from"] == ["pr-same"]


# --- what is refused ---------------------------------------------------------------------------

@pytest.mark.parametrize("wanted, error, message", [
    (request(structure_id="pr-pisa-iita-v3"), AlreadyExists, "already has a structure"),
    (request(structure_id="a/b"), iris.IdError, "not a valid local id"),
    (request("fit"), RunError, "'kst.validate' cannot be imported"),
    (request("other"), catalog.NotFound, "no finished step 'other'"),
    (request(test_id="chain-sim"), RunError, "under test 'pisa-2003-daks', not 'chain-sim'"),
    (Request(RUN.replace("3", "4"), "derive", "pr-new"), catalog.NotFound, "has no run"),
    (Request("../datasets", "derive", "pr-new"), RunError, "is not an id of the KST platform"),
])
def test_refused_requests_write_nothing(tmp_path, platform, wanted, error, message):
    im = importer(tmp_path, "pisa/pr-pisa-iita-v3.trig")
    with pytest.raises(error, match=message):
        im.platform_step(wanted)
    assert not (tmp_path / "data" / "imported").exists()
    assert [s["id"] for s in catalog.structures(im.store)] == ["pr-pisa-iita-v3"]


def test_an_existing_test_does_not_get_new_items(tmp_path, platform):
    im = importer(tmp_path, "chain-sim/pr-chain-iita-v1.trig")                # its items are a, b, c, d
    with pytest.raises(RunError, match="the test 'chain-sim' in the graph has no items e"):
        im.platform_step(request(test_id="chain-sim"))


def test_responses_changed_after_the_run_are_refused(tmp_path, platform):
    platform[f"/api/datasets/{DATASET}/content"] = platform[f"/api/datasets/{DATASET}/content"].replace(b"\n", b"\r\n")
    with pytest.raises(RunError, match="the file changed after the run"):
        importer(tmp_path, "pisa/pr-pisa-iita-v3.trig").platform_step(request())


def test_the_platforms_own_error_is_passed_on(tmp_path, platform):
    platform[f"/api/runs/{RUN}"] = detail(status="failed", failed_step="derive", results={},
                                          error="daks_iita.R: each item must be solved at least once")
    with pytest.raises(RunError, match="failed on the KST platform: daks_iita.R: each item"):
        importer(tmp_path, "pisa/pr-pisa-iita-v3.trig").platform_step(request())


@pytest.mark.parametrize("answer, message", [
    (requests.ConnectionError("refused"), "does not answer"), (500, "answered HTTP 500"),
    (b"<html>", "is not JSON"), ([], "not a JSON object"), (detail(data={}), "does not say which dataset"),
])
def test_a_platform_that_does_not_answer_properly(tmp_path, platform, answer, message):
    platform[f"/api/runs/{RUN}"] = answer
    with pytest.raises(PlatformError, match=message):
        importer(tmp_path, "pisa/pr-pisa-iita-v3.trig").platform_step(request())


@pytest.mark.parametrize("written", [0, 1, 3])
def test_a_store_that_fails_halfway_keeps_nothing(tmp_path, platform, written):
    class Failing(FileStore):
        left = written

        def add(self, graph):
            if not self.left:
                raise StoreUnavailable("gone")
            self.left -= 1
            super().add(graph)

    importer(tmp_path, "pisa/pr-pisa-iita-v3.trig")
    store = Failing(load_dataset(tmp_path / "store.toml", root=tmp_path))
    im = importer(tmp_path, store=store)
    with pytest.raises(StoreUnavailable):
        im.platform_step(request())
    assert not list((tmp_path / "data" / "imported").glob("*"))
    for graph in (iris.structure("pr-new"), iris.closure("pr-new"), iris.meta("pr-new")):
        assert len(store.graph(graph)) == 0
    assert len(list(store.graph(iris.test("pisa-2003-daks")).objects(None, KS.hasItem))) == 5   # shared: kept

    store.left = 10                                                           # and it can be tried again
    assert im.platform_step(request()) == "pr-new"


def test_labels_are_in_the_callers_language(tmp_path, platform):
    im = importer(tmp_path, "pisa/pr-pisa-iita-v3.trig")
    im.platform_step(request(label="IITA sa platforme", lang="sr"))
    assert Literal("IITA sa platforme", lang="sr") in set(im.store.graph(iris.meta("pr-new")).objects(None, RDFS.label))
