"""Import of a step of a KST platform run into the graph, straight from the platform's API.

`Importer.platform_step` fetches a finished step from the platform, converts it with the
same adapter as `python -m ksgraph.platform_run`, checks the new graphs together with the
whole store, and then writes them twice: as data/imported/<structure id>.trig, so that
`tools/kg.py rebuild` loads them again, and to the running store. If anything fails, neither
keeps anything.

The platform knows what was computed and from what; the graph knows which of those inputs it
already has. An input is recognised by its content hash, so the caller names only what neither
side can know:

  - a response file the graph knows keeps its description and its test; for a new one the
    caller names the test, and the file's address on the platform is recorded;
  - a relation must already be in the graph. If several relations have the same content (two
    versions of IITA often do), the caller says which one was used.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from urllib.parse import quote
from uuid import UUID

import requests
from rdflib import Dataset, Graph
from rdflib.namespace import RDFS

from . import catalog, iris
from .checks import check
from .export import relation_hash, relation_payload
from .iris import KS
from .platform_run import ANALYSES, RunError, convert
from .reader import FileReader, Store, StoreUnavailable
from .store import MANIFEST, load_dataset
from .trig import write_trig


class PlatformError(Exception):
    """The platform does not answer, or not as expected."""


class AlreadyExists(ValueError):
    """The graph already has a structure with this id."""


class Platform:
    """The HTTP API of the KST platform (github.com/andro02/kst-platform)."""

    def __init__(self, url: str, *, token: str | None = None, public_url: str | None = None,
                 timeout: float = 60) -> None:
        self.url = url.rstrip("/")
        self.public_url = (public_url or url).rstrip("/")   # recorded in the graph; differs inside Docker
        self.timeout = timeout
        # The platform's key of a service account; every run and dataset there belongs to someone.
        self._headers = {"Authorization": f"Token {token}"} if token else {}

    def _get(self, path: str, what: str) -> requests.Response:
        try:
            response = requests.get(f"{self.url}{path}", headers=self._headers, timeout=self.timeout)
        except requests.RequestException as e:
            raise PlatformError(f"the KST platform does not answer at {self.url}") from e
        if response.status_code == 401:
            reason = "refused the key in" if self._headers else "needs a key: set"
            raise PlatformError(f"the KST platform {reason} KG_PLATFORM_TOKEN (see api/README.md)")
        if response.status_code == 404:
            raise catalog.NotFound(f"the KST platform has no {what}")
        if response.status_code >= 400:
            raise PlatformError(f"the KST platform answered HTTP {response.status_code} for {what}")
        return response

    def _json(self, path: str, what: str) -> dict:
        try:
            body = self._get(path, what).json()
        except ValueError as e:
            raise PlatformError(f"the KST platform's answer for {what} is not JSON") from e
        if not isinstance(body, dict):
            raise PlatformError(f"the KST platform's answer for {what} is not a JSON object")
        return body

    def run(self, run_id: str) -> dict:
        """A pipeline run: its spec, the datasets it used and the results of its steps."""
        return self._json(f"/api/runs/{_uuid(run_id)}", f"run {run_id}")

    def dataset_name(self, dataset_id: str) -> str | None:
        return self._json(f"/api/datasets/{_uuid(dataset_id)}", f"dataset {dataset_id}").get("name")

    def dataset_content(self, dataset_id: str) -> bytes:
        return self._get(self._content_path(dataset_id), f"dataset {dataset_id}").content

    def dataset_location(self, dataset_id: str) -> str:
        return self.public_url + self._content_path(dataset_id)

    @staticmethod
    def _content_path(dataset_id: str) -> str:
        return f"/api/datasets/{quote(_uuid(dataset_id))}/content"


def _uuid(value: str) -> str:
    """The platform's ids are UUIDs; anything else must not become part of a URL."""
    try:
        return str(UUID(str(value)))
    except ValueError:
        raise RunError(f"{value!r} is not an id of the KST platform") from None


@dataclass(frozen=True)
class Request:
    """What the caller says about the step to import."""

    run: str                            # id of the run on the platform
    step: str                           # id of the step in the run's pipeline
    structure_id: str                   # the id the structure gets in the graph
    label: str | None = None
    test_id: str | None = None          # needed only when the graph does not know the responses yet
    test_label: str | None = None
    relation: str | None = None         # needed only when several relations match the step's input
    lang: str = "en"                    # language of the labels


class Importer:
    def __init__(self, platform: Platform, store: Store, *, manifest: Path = MANIFEST,
                 out_dir: Path | None = None) -> None:
        self.platform = platform
        self.store = store
        self.manifest = manifest
        self.root = manifest.resolve().parent
        self.out_dir = out_dir or self.root / "data" / "imported"
        self._lock = Lock()             # an id is checked first and written later: one import at a time

    def platform_step(self, request: Request) -> str:
        """Import one step and return the id of the new structure."""
        sid = iris.local(request.structure_id, "structure id")
        detail = self.platform.run(request.run)
        run = (detail.get("results") or {}).get(request.step)
        if run is None and detail.get("failed_step") == request.step:
            raise RunError(f"step {request.step!r} failed on the KST platform: {detail.get('error')}")
        if run is None:
            raise catalog.NotFound(f"run {request.run} has no finished step {request.step!r}")
        analysis = ANALYSES.get(run.get("analysis_id"))
        if analysis is None:
            raise RunError(f"analysis {run.get('analysis_id')!r} cannot be imported (supported: {', '.join(ANALYSES)})")

        with self._lock:
            known = load_dataset(self.manifest, root=self.root)
            out = self.out_dir / f"{sid}.trig"
            if out.exists() or len(known.graph(iris.structure(sid))) or len(self.store.graph(iris.structure(sid))):
                raise AlreadyExists(f"the graph already has a structure {sid!r}; choose another id")
            graphs = self._convert(request, detail, run, analysis.input, known)
            new = [g for g in graphs if not len(known.graph(g.identifier))]
            for g in graphs:
                target = known.graph(g.identifier)
                for triple in g:
                    target.add(triple)
            errors = check(known)
            if errors:
                raise RunError("the new structure breaks rules of the data model:\n  " + "\n  ".join(errors))
            self._write(out, graphs, new, request)
        return sid

    # ----------------------------------------------------------------------- what the step used

    def _convert(self, request: Request, detail: dict, run: dict, input_name: str, known: Dataset) -> list[Graph]:
        spec = {"lang": request.lang, "structure": {"id": request.structure_id, "label": request.label}}
        used_hash = (run.get("input_hashes") or {}).get(input_name)
        reader = FileReader(known)
        data = source = None
        if input_name == "responses":
            dataset_id = self._dataset_of(detail, request.step, input_name)
            data = self.platform.dataset_content(dataset_id)
            source, test_id = self._known_responses(reader, used_hash)
            if source:
                spec["responses"] = {"id": source["id"], "file": source["location"]}
            else:
                if not request.test_id:
                    raise RunError("the graph does not know these responses yet; say which test they are for")
                test_id = request.test_id
                spec["responses"] = {"id": f"responses-{test_id}-{str(used_hash)[:8]}",
                                     "file": self.platform.dataset_location(dataset_id),
                                     "label": self.platform.dataset_name(dataset_id)}
        else:
            spec["relation"], test_id = self._known_relation(reader, used_hash, request.relation)
        if request.test_id and request.test_id != test_id:
            raise RunError(f"the graph has the input of this step under test {test_id!r}, not {request.test_id!r}")

        items = (run.get("result") or {}).get("items") or []
        self._check_items(known, test_id, items)
        spec["test"] = {"id": test_id, "label": request.test_label}
        graphs = convert(run, spec, known, root=self.root, responses=data)
        _copy_label(known, iris.test(test_id), iris.test(test_id), graphs)
        if source:
            _copy_label(known, iris.source(source["id"]), iris.meta(request.structure_id), graphs)
        return graphs

    @staticmethod
    def _dataset_of(detail: dict, step_id: str, input_name: str) -> str:
        """The platform's id of the dataset a step read as `input_name` ("data.<name>" in the pipeline)."""
        for step in (detail.get("spec") or {}).get("steps", []):
            if step.get("id") == step_id:
                kind, _, name = str((step.get("inputs") or {}).get(input_name, "")).partition(".")
                dataset_id = (detail.get("data") or {}).get(name)
                if kind == "data" and dataset_id:
                    return dataset_id
        raise PlatformError(f"the KST platform does not say which dataset step {step_id!r} read")

    @staticmethod
    def _known_responses(reader: FileReader, used_hash: str | None) -> tuple[dict | None, str | None]:
        """The response dataset with this hash and the test it belongs to, if the graph has it."""
        found = catalog.response_datasets(reader, sha256=used_hash) if used_hash else []
        if not found:
            return None, None
        if len(found) > 1:
            raise RunError(f"the graph describes these responses {len(found)} times: {', '.join(d['id'] for d in found)}")
        direct = {s["id"] for s in found[0]["structures"] if s["derivation"] == "direct"}
        tests = {s["test"] for s in catalog.structures(reader) if s["id"] in direct}
        if len(tests) != 1:
            raise RunError(f"the graph has {found[0]['id']} under several tests: {', '.join(sorted(map(str, tests)))}")
        return found[0], tests.pop()

    @staticmethod
    def _known_relation(reader: FileReader, used_hash: str | None, named: str | None) -> tuple[str, str]:
        """The relation the step used, found by its content hash, and its test."""
        relations = {s["id"]: s["test"] for s in catalog.structures(reader, kind="prerequisite_relation") if s["test"]}
        same = sorted(sid for sid in relations if relation_hash(relation_payload(reader.select, sid)) == used_hash)
        if named:
            if named not in same:
                raise RunError(f"the relation {named!r} in the graph is not the one this step used")
            return named, relations[named]
        if not same:
            raise RunError("the relation this step used is not in the graph; import the step that made it first")
        if len(same) > 1:
            raise RunError(f"several relations in the graph are equal to the one this step used: {', '.join(same)}; "
                           f"say which one with 'relation'")
        return same[0], relations[same[0]]

    @staticmethod
    def _check_items(known: Dataset, test_id: str, items: list[str]) -> None:
        """A test that exists does not silently get new items: the caller probably named the wrong test."""
        test = known.graph(iris.test(test_id))
        if len(test):
            extra = [i for i in items if (iris.test(test_id), KS.hasItem, iris.item(test_id, i)) not in test]
            if extra:
                raise RunError(f"the test {test_id!r} in the graph has no items {', '.join(extra)}")

    # ----------------------------------------------------------------------- writing

    def _write(self, out: Path, graphs: list[Graph], new: list[Graph], request: Request) -> None:
        """The file first, then the store; `graphs` end with the metadata graph, which makes the
        structure visible, so nobody sees a structure that is only partly there."""
        test = next(g for g in graphs if iris.local_id(g.identifier, "test"))
        write_trig(out, graphs, prefixes={"t": f"{test.identifier}/item/"},
                   header=f"# Imported through the HTTP API from run {_uuid(request.run)}, step {quote(request.step)}, "
                          f"of the KST platform.")
        try:
            for g in graphs:
                self.store.add(g)
        except Exception:
            out.unlink(missing_ok=True)
            for g in new:
                try:
                    self.store.drop(str(g.identifier))
                except StoreUnavailable:
                    pass                # the store is gone; `rebuild` starts from the files anyway
            raise


def _copy_label(known: Dataset, subject, graph_iri, graphs: list[Graph]) -> None:
    """Repeat the label the store has for `subject`, so that the new file describes it too."""
    target = next(g for g in graphs if g.identifier == graph_iri)
    for _, _, label, _ in list(known.quads((subject, RDFS.label, None, None))):
        target.add((subject, RDFS.label, label))
