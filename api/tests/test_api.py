"""The HTTP layer: addresses, status codes and downloads. What the answers say is tested in
ksgraph/tests/test_catalog.py.

With KG_TEST_ENDPOINT set to a Virtuoso loaded by `tools/kg.py rebuild`, every address is
also asked there and must give the same answer as the files.
"""

import json
import os
import subprocess
import sys

import pytest
import requests
from fastapi.testclient import TestClient
from rdflib import Graph
from rdflib.compare import isomorphic

from api.app import create_app
from ksgraph import catalog
from ksgraph.platform_import import AlreadyExists, PlatformError
from ksgraph.platform_import import Request as ImportRequest
from ksgraph.platform_run import RunError
from ksgraph.reader import FileReader, StoreUnavailable, VirtuosoReader
from ksgraph.store import MANIFEST, REPO_ROOT, load_dataset

EXPERT = "tatsuoka-1992-q-table2-items01-19"
ENDPOINT = os.environ.get("KG_TEST_ENDPOINT")


@pytest.fixture(scope="module")
def reader():
    return FileReader(load_dataset(MANIFEST))


@pytest.fixture(scope="module")
def client(reader):
    return TestClient(create_app(reader, source="files"))


def test_health(client):
    body = client.get("/api/health").json()
    assert (body["status"], body["source"]) == ("ok", "files") and body["structures"] > 0


def test_filters_are_passed_on(client):
    found = client.get("/api/structures", params={"kind": "knowledge_space", "test": "pisa-2003-daks"}).json()
    assert [s["id"] for s in found["structures"]] == ["ks-pisa-iita-v2"]


def test_several_candidates(client):
    body = client.get("/api/compare", params={"reference": "pr-pisa-iita-v1", "mode": "hasse",
                                              "candidate": ["pr-pisa-iita-v2", "pr-pisa-iita-v3"]}).json()
    assert body["mode"] == "hasse"
    assert [r["candidate"] for r in body["results"]] == ["pr-pisa-iita-v2", "pr-pisa-iita-v3"]


@pytest.mark.parametrize("url, status, message", [
    ("/api/structures/missing", 404, "no structure"),
    ("/api/structures/missing/content", 404, "no structure"),
    ("/api/structures/missing/lineage", 404, "no structure"),
    ("/api/structures/missing/export", 404, "no structure"),
    ("/api/structures/missing/provenance", 404, "no structure"),
    ("/api/tests/missing", 404, "no test"),
    ("/api/schemes/missing/counterparts", 404, "no competency scheme"),
    ("/api/nowhere", 404, "Not Found"),
    ("/api/structures/a%20b", 400, "not a valid local id"),
    ("/api/structures/x%3E%20%7D%20%23", 400, "not a valid local id"),       # cannot leave the query's <...>
    ("/api/structures?kind=matrix", 400, "unknown kind"),
    ("/api/compare?reference=pr-pisa-iita-v1", 400, "candidate"),
    ("/api/compare?reference=pr-pisa-iita-v1&candidate=pr-pisa-iita-v3&mode=other", 400, "mode"),
    ("/api/compare?reference=ks-pisa-iita-v2&candidate=ks-chain-iita-v2", 400, "different tests"),
    ("/api/structures/lc-mcm-fraction-addition-v1-17-0/export", 400, "this is a learning progression"),
    ("/api/structures/qm-expert-T1-v1/export", 400, "unknown cells"),
])
def test_errors_are_json_with_a_message(client, url, status, message):
    response = client.get(url)
    assert response.status_code == status
    assert list(response.json()) == ["error"] and message in response.json()["error"]


def test_structures_cannot_be_written_directly(client):
    assert client.post("/api/structures", json={}).status_code == 405
    assert client.delete(f"/api/structures/{EXPERT}").status_code == 405


# --- imports: what is imported and refused is tested in ksgraph/tests/test_platform_import.py ---

STEP = {"run": "3843f20a-c1ab-4ee8-881c-4714fcc1e03e", "step": "derive", "structure": {"id": "pr-new"}}


class StandIn:
    """An importer that records the request and answers with a structure the graph has, or an error."""

    def __init__(self, answer):
        self.answer, self.request = answer, None

    def platform_step(self, request):
        self.request = request
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


def test_an_import_answers_with_the_new_structure(reader, client):
    importer = StandIn("pr-pisa-ita")
    api = TestClient(create_app(reader, source="files", importer=importer))
    assert api.get("/api/health").json()["imports"] is True
    response = api.post("/api/imports/platform-step", json={
        **STEP, "structure": {"id": "pr-new", "label": "New"}, "test": {"id": "math-1"}, "relation": "pr-x", "lang": "sr"})
    assert response.status_code == 201 and response.headers["location"] == "/api/structures/pr-pisa-ita"
    assert response.json() == client.get("/api/structures/pr-pisa-ita").json()
    assert importer.request == ImportRequest(run=STEP["run"], step="derive", structure_id="pr-new", label="New",
                                             test_id="math-1", relation="pr-x", lang="sr")


@pytest.mark.parametrize("error, status", [
    (RunError("cannot be converted"), 400), (catalog.NotFound("no run"), 404), (AlreadyExists("taken"), 409),
    (PlatformError("platform down"), 502), (StoreUnavailable("Virtuoso down"), 503)])
def test_import_errors(reader, error, status):
    response = TestClient(create_app(reader, source="files", importer=StandIn(error))).post(
        "/api/imports/platform-step", json=STEP)
    assert (response.status_code, response.json()) == (status, {"error": str(error)})


def test_imports_are_off_without_a_platform(client):
    assert client.get("/api/health").json()["imports"] is False
    response = client.post("/api/imports/platform-step", json=STEP)
    assert response.status_code == 503 and "KG_PLATFORM_URL" in response.json()["error"]


def test_only_named_web_pages_may_import(reader):
    """A page needs the browser's permission (a preflight request) to send JSON; other bodies are refused."""
    ask = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"}
    importer = StandIn("pr-pisa-ita")
    for origins, origin, allowed in ((None, "http://localhost:5173", False),
                                     (["http://localhost:5173"], "http://localhost:5173", True),
                                     (["http://localhost:5173"], "http://other.example", False)):
        api = TestClient(create_app(reader, source="files", origins=origins, importer=importer))
        assert (api.options("/api/imports/platform-step", headers={"Origin": origin, **ask}).status_code == 200) is allowed
        simple = api.post("/api/imports/platform-step", content=json.dumps(STEP), headers={"Content-Type": "text/plain"})
        assert simple.status_code == 400
    assert importer.request is None


@pytest.mark.parametrize("structure_id, suffix", [(EXPERT, "csv"), ("pr-pisa-iita-v2", "json"),
                                                  ("ks-pisa-iita-v2", "json")])
def test_export_gives_the_files_of_the_export_tool(client, tmp_path, structure_id, suffix):
    out = tmp_path / f"{structure_id}.{suffix}"
    subprocess.run([sys.executable, "tools/export.py", structure_id, "--out", str(out)], cwd=REPO_ROOT, check=True,
                   capture_output=True)
    response = client.get(f"/api/structures/{structure_id}/export")
    assert response.content == out.read_bytes()
    assert f'filename="{out.name}"' in response.headers["content-disposition"]
    provenance = client.get(f"/api/structures/{structure_id}/provenance")
    assert provenance.headers["content-type"].startswith("text/turtle")
    written = out.with_name(f"{structure_id}.provenance.ttl").read_text(encoding="utf-8")
    assert isomorphic(Graph().parse(data=provenance.text, format="turtle"), Graph().parse(data=written, format="turtle"))


def test_unknown_cells_can_be_exported_as_na(client):
    assert "z4,1,NA,1" in client.get("/api/structures/qm-expert-T1-v1/export?unknown=NA").text


def test_web_pages_may_call_the_api(reader, client):
    origin = {"Origin": "http://localhost:5173"}
    assert client.get("/api/health", headers=origin).headers["access-control-allow-origin"] == "*"
    closed = TestClient(create_app(reader, source="files", origins=["https://example.org"]))
    assert "access-control-allow-origin" not in closed.get("/api/health", headers=origin).headers


@pytest.mark.parametrize("answer", ["no connection", "error"])
def test_virtuoso_that_does_not_answer_is_503(monkeypatch, answer):
    def post(*args, **kwargs):
        if answer == "no connection":
            raise requests.ConnectionError("refused")
        response = requests.Response()
        response.status_code, response._content = 500, b"SQL error"
        return response

    monkeypatch.setattr(requests, "post", post)
    response = TestClient(create_app(VirtuosoReader("http://virtuoso:8890"), source="virtuoso")).get("/api/health")
    assert response.status_code == 503 and "Virtuoso" in response.json()["error"]


def addresses(reader) -> list[str]:
    found = ["structures", "response-datasets", "tests", "schemes",
             f"compare?reference={EXPERT}&candidate=tatsuoka-1992-q-claude-sonnet-5-5-pilot-r02",
             "compare?reference=qm-expert-T1-v1&candidate=qm-llm-T1-r1",
             "compare?reference=pr-pisa-iita-v1&candidate=pr-pisa-iita-v2&candidate=pr-pisa-iita-v3"]
    found += [f"tests/{t['id']}" for t in catalog.tests(reader)]
    found += [f"schemes/{s['id']}{rest}" for s in catalog.schemes(reader) for rest in ("", "/counterparts")]
    found += [f"structures/{s['id']}{rest}" for s in catalog.structures(reader)
              for rest in ("", "/content", "/lineage", "/export")]
    return [f"/api/{path}" for path in found]


@pytest.mark.skipif(not ENDPOINT, reason="KG_TEST_ENDPOINT is not set")
def test_virtuoso_gives_the_same_answers_as_the_files(reader, client):
    virtuoso = TestClient(create_app(VirtuosoReader(ENDPOINT), source="virtuoso"))
    different = []
    for url in addresses(reader):
        a, b = client.get(url), virtuoso.get(url)
        if (a.status_code, a.content) != (b.status_code, b.content):
            different.append(f"{url}\n  files    {a.status_code} {a.text[:300]}\n  virtuoso {b.status_code} {b.text[:300]}")
    assert not different, "\n".join(different)
