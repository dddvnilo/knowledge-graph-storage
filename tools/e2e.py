#!/usr/bin/env python3
"""
e2e.py - walks the whole circle on the running system (../docker-compose.yml), as a user would:

  responses -> analyses on the KST platform -> import into the graph -> comparison and
  provenance -> export back to the platform

  docker compose run --rm e2e

The responses are the PISA 2003 data of examples/platform/, whose results are known. The
structures it imports are removed at the end, also when a step fails; the platform keeps
the account "e2e" with its runs.

Settings: PLATFORM_URL, GRAPH_API_URL, and KG_ENDPOINT and KG_PASSWORD to remove the structures.
Exit code 0 if every step works, 1 otherwise.
"""

from __future__ import annotations

import html
import os
import re
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ksgraph import iris  # noqa: E402
from ksgraph.reader import VirtuosoStore  # noqa: E402
from ksgraph.store import IMPORTED, REPO_ROOT  # noqa: E402

PLATFORM = os.environ.get("PLATFORM_URL", "http://localhost:8000").rstrip("/")
GRAPH = os.environ.get("GRAPH_API_URL", "http://localhost:8001").rstrip("/") + "/api"
PISA = REPO_ROOT / "examples" / "platform" / "data" / "pisa.csv"
ACCOUNT = {"username": "e2e", "password": "whole-circle-2026"}

STEPS = [
    {"id": "iita", "analysis": "daks.iita", "params": {"version": 2}, "inputs": {"responses": "data.responses"}},
    {"id": "ita", "analysis": "pks.ita", "inputs": {"responses": "data.responses"}},
    {"id": "space", "analysis": "kst.space", "inputs": {"relation": "iita"}},
    {"id": "fit", "analysis": "kst.validate", "inputs": {"structure": "space", "responses": "data.responses"}},
]


class Failed(Exception):
    """A step did not do what it should."""


def check(condition: object, message: str) -> None:
    if not condition:
        raise Failed(message)


def wait(url: str, seconds: int = 120) -> None:
    deadline = time.time() + seconds
    while True:
        try:
            if requests.get(url, timeout=5).status_code < 500:
                return
        except requests.RequestException:
            pass
        check(time.time() < deadline, f"{url} does not answer")
        time.sleep(2)


def graph(path: str, **params) -> dict:
    response = requests.get(f"{GRAPH}/{path}", params=params, timeout=60)
    check(response.status_code == 200, f"GET {response.url}: HTTP {response.status_code} {response.text[:300]}")
    return response.json()


class User:
    """A person at the platform's pages: one session, with the token its forms carry."""

    def __init__(self) -> None:
        self.session = requests.Session()
        self.session.get(f"{PLATFORM}/account/sign-in", timeout=60)
        self.form("/account/sign-in", ACCOUNT)
        if not self.signed_in():
            self.form("/account/new", {"username": ACCOUNT["username"], "password1": ACCOUNT["password"],
                                       "password2": ACCOUNT["password"]})
        check(self.signed_in(), "the platform lets nobody in: neither signing in nor a new account works")

    def signed_in(self) -> bool:
        return self.session.get(f"{PLATFORM}/api/datasets", timeout=60).status_code == 200

    def _token(self) -> str:
        return self.session.cookies.get("csrftoken", "")

    def form(self, path: str, fields: dict) -> requests.Response:
        return self.session.post(f"{PLATFORM}{path}", data={**fields, "csrfmiddlewaretoken": self._token()},
                                 headers={"Referer": PLATFORM}, timeout=120)

    def api(self, path: str, expected: int = 201, **body) -> dict:
        response = self.session.post(f"{PLATFORM}/api/{path}", timeout=300,
                                     headers={"X-CSRFToken": self._token(), "Referer": PLATFORM}, **body)
        check(response.status_code == expected, f"POST /api/{path}: HTTP {response.status_code} {response.text[:300]}")
        return response.json()

    def page(self, path: str, **params) -> str:
        response = self.session.get(f"{PLATFORM}{path}", params=params, timeout=60)
        check(response.status_code == 200, f"the page {response.url} answers HTTP {response.status_code}")
        return response.text


def circle(imported: list[str]) -> None:
    """The steps, in order. Ids of structures are added to `imported` before they are sent."""
    def done(message: str) -> None:
        print(f"OK  {message}")

    wait(f"{PLATFORM}/account/sign-in")
    wait(f"{GRAPH}/health")
    health = graph("health")
    check(health["source"] == "virtuoso" and health["imports"], f"the graph's API is not set up for imports: {health}")
    user = User()
    done(f"platform and graph answer; the graph has {health['structures']} structures in Virtuoso")

    dataset = user.api("datasets", files={"file": ("pisa.csv", PISA.read_bytes())}, data={"name": "e2e: PISA 2003"})
    known = graph("response-datasets", sha256=dataset["content_hash"])["response_datasets"]
    check([d["id"] for d in known] == ["responses-pisa-2003-daks"], "the graph does not recognise the PISA responses")
    done("responses uploaded, and recognised by the graph from their hash")

    run = user.api("runs", json={"spec": {"steps": STEPS}, "data": {"responses": dataset["id"]}})
    check(run["status"] == "succeeded", f"the pipeline failed at {run['failed_step']}: {run['error']}")
    gamma = run["results"]["fit"]["result"]["gamma"]
    done(f"analyses ran on the platform: IITA, ITA, knowledge space and its fit (gamma {gamma:.3f})")

    iita, ita, space = (f"{kind}-e2e-{step}-{run['id'][:8]}" for kind, step in
                        (("pr", "iita"), ("pr", "ita"), ("ks", "space")))
    for step, structure_id, fields in (("iita", iita, {}), ("ita", ita, {}), ("space", space, {"relation": iita})):
        imported.append(structure_id)
        answer = user.form(f"/graph/runs/{run['id']}/steps/{step}/send", {"structure_id": structure_id, **fields})
        refused = re.search(r"The graph did not take step[^<]*", html.unescape(answer.text))
        check(not refused, refused and refused.group(0).strip())
        graph(f"structures/{structure_id}")
    done("results sent to the graph from the platform's page")

    measures = graph("compare", reference=iita, candidate=ita)["results"][0]["measures"]
    check((measures["tp"], measures["fp"], measures["fn"]) == (5, 0, 4), f"IITA and ITA compare differently: {measures}")
    check("55.6" in user.page("/graph/compare", reference=iita, candidate=ita), "the page does not show the recall")
    done(f"IITA and ITA compared, in the graph and on the page: F1 {measures['f1']:.3f}")

    edges = {(e["from"], e["to"]) for e in graph(f"structures/{space}/lineage")["edges"]}
    check(edges == {(f"structure/{space}", f"structure/{iita}"),
                    (f"structure/{iita}", "source/responses-pisa-2003-daks")}, f"unexpected provenance: {edges}")
    done("provenance: knowledge space <- relation <- responses")

    export = requests.get(f"{GRAPH}/structures/{space}/export", timeout=60)
    back = user.api("datasets", files={"file": (f"{space}.json", export.content)}, data={"name": f"e2e: {space}"})
    check(back["content_hash"] == graph(f"structures/{space}")["content_hash"], "the exported space came back changed")
    done("knowledge space exported back to the platform, unchanged")


def remove(imported: list[str]) -> None:
    store = VirtuosoStore(os.environ.get("KG_ENDPOINT", "http://localhost:8890"), os.environ.get("KG_USER", "dba"),
                          os.environ.get("KG_PASSWORD", "local-only"))
    for structure_id in imported:
        (IMPORTED / f"{structure_id}.trig").unlink(missing_ok=True)
        for graph_iri in (iris.meta(structure_id), iris.closure(structure_id), iris.structure(structure_id)):
            store.drop(graph_iri)


def main() -> int:
    imported: list[str] = []
    try:
        circle(imported)
    except (Failed, requests.RequestException) as error:
        print(f"FAIL  {error}", file=sys.stderr)
        return 1
    finally:
        if imported:
            remove(imported)
    print("the whole circle works")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
