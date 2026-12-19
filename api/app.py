"""HTTP API of the knowledge graph: URLs for ksgraph/catalog.py, ksgraph/export.py and, for
imports from the KST platform, ksgraph/platform_import.py.

Every answer is JSON except the two downloads (`/export`, `/provenance`). Errors are
{"error": "..."}, as in the KST platform's API: 400 for a request that makes no sense,
404 for an id that is not there, 409 for an id that is taken, 502 when the KST platform does
not answer and 503 when Virtuoso does not.

`create_app` takes a reader (ksgraph/reader.py), so the same API runs on Virtuoso and on
the files in store.toml. `python -m api` starts it; api/README.md describes the endpoints.
"""

from __future__ import annotations

import json
from typing import Literal

from fastapi import FastAPI, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict
from starlette.exceptions import HTTPException

from ksgraph import catalog, iris
from ksgraph.compare import CompareError
from ksgraph.export import ExportError, export, turtle
from ksgraph.platform_import import AlreadyExists, Importer, PlatformError
from ksgraph.platform_import import Request as ImportRequest
from ksgraph.platform_run import RunError
from ksgraph.qmatrix import QMatrixError, from_graph, to_csv
from ksgraph.reader import Reader, StoreUnavailable
from ksgraph.store import StoreFileError

STATUS = {
    catalog.NotFound: 404,
    catalog.CatalogError: 400,
    CompareError: 400,
    ExportError: 400,
    QMatrixError: 400,
    iris.IdError: 400,
    RunError: 400,
    AlreadyExists: 409,
    StoreFileError: 500,
    PlatformError: 502,
    StoreUnavailable: 503,
}


class Named(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    label: str | None = None


class PlatformStep(BaseModel):
    """A finished step of a run on the KST platform, and what to call it in the graph."""

    model_config = ConfigDict(extra="forbid")

    run: str
    step: str
    structure: Named
    test: Named | None = None
    relation: str | None = None
    lang: str = "en"


def create_app(reader: Reader, *, source: str, origins: list[str] | None = None,
               importer: Importer | None = None) -> FastAPI:
    """The API over `reader`. `source` says where it reads from. Without an `importer` the API only reads.

    `origins` are the web pages (scheme://host:port) whose scripts may call the API. By
    default every page may read, but only the pages named here may import.
    """
    app = FastAPI(title="Knowledge graph API", version="0.1.0",
                  description="Knowledge structures, their provenance and their comparison.")
    app.add_middleware(CORSMiddleware, allow_origins=origins or ["*"],
                       allow_methods=["GET", "POST"] if origins and importer else ["GET"],
                       allow_headers=["Content-Type"])

    for error, status in STATUS.items():
        app.add_exception_handler(error, lambda request, e, status=status: _error(str(e), status))
    app.add_exception_handler(HTTPException, lambda request, e: _error(str(e.detail), e.status_code))
    app.add_exception_handler(RequestValidationError, _invalid_request)

    @app.get("/api/health")
    def health() -> dict:
        """Whether the graph can be read, and where it is read from."""
        return {"status": "ok", "source": source, "structures": len(catalog.structures(reader)),
                "imports": importer is not None}

    @app.get("/api/structures")
    def structures(kind: str | None = None, test: str | None = None, scheme: str | None = None) -> dict:
        """Structures with who made them, how and when; optionally of one kind, test or scheme (CQ1)."""
        return {"structures": catalog.structures(reader, kind=kind, test=test, scheme=scheme)}

    @app.get("/api/structures/{structure_id}")
    def structure(structure_id: str) -> dict:
        """One structure with its full provenance and content hash."""
        return catalog.structure(reader, structure_id)

    @app.get("/api/structures/{structure_id}/content")
    def content(structure_id: str) -> dict:
        """What the structure says, to show it: cells, links or states."""
        return catalog.content(reader, structure_id)

    @app.get("/api/structures/{structure_id}/lineage")
    def lineage(structure_id: str) -> dict:
        """Everything the structure derives from, as nodes and edges (CQ4)."""
        return catalog.lineage(reader, structure_id)

    @app.get("/api/structures/{structure_id}/export", response_class=Response)
    def export_structure(structure_id: str, unknown: Literal["error", "NA"] = "error") -> Response:
        """The structure as a file for R and Python packages (CQ7): a Q-matrix as CSV, a relation
        or a knowledge space as the JSON the KST platform takes. The same bytes as tools/export.py."""
        if catalog.structure(reader, structure_id)["kind"] == "q_matrix":
            text, media_type, suffix = to_csv(from_graph(reader.select, structure_id), unknown=unknown), "text/csv", "csv"
        else:
            text = json.dumps(export(reader.select, structure_id), indent=2) + "\n"
            media_type, suffix = "application/json", "json"
        return _download(text, media_type, f"{structure_id}.{suffix}")

    @app.get("/api/structures/{structure_id}/provenance", response_class=Response)
    def provenance(structure_id: str) -> Response:
        """The structure's metadata graph in Turtle, the file tools/export.py writes next to an export."""
        catalog.structure(reader, structure_id)
        return _download(turtle(reader.graph(iris.meta(structure_id))), "text/turtle", f"{structure_id}.provenance.ttl")

    @app.get("/api/compare")
    def compare(reference: str, candidate: list[str] = Query(),
                mode: Literal["closure", "hasse", "lenient"] = "closure") -> dict:
        """Measures and differences of each candidate against the reference (CQ2, CQ3)."""
        return catalog.compare(reader, reference, candidate, mode=mode)

    @app.get("/api/response-datasets")
    def response_datasets(sha256: str | None = None) -> dict:
        """Response datasets with the structures derived from them; `sha256` finds one file (CQ5)."""
        return {"response_datasets": catalog.response_datasets(reader, sha256=sha256)}

    @app.get("/api/tests")
    def tests() -> dict:
        return {"tests": catalog.tests(reader)}

    @app.get("/api/tests/{test_id}")
    def test(test_id: str) -> dict:
        """A test with its items and their texts."""
        return catalog.test(reader, test_id)

    @app.get("/api/schemes")
    def schemes() -> dict:
        return {"schemes": catalog.schemes(reader)}

    @app.get("/api/schemes/{scheme_id}")
    def scheme(scheme_id: str) -> dict:
        """A competency scheme with its competencies."""
        return catalog.scheme(reader, scheme_id)

    @app.get("/api/schemes/{scheme_id}/counterparts")
    def counterparts(scheme_id: str) -> dict:
        """The scheme's competencies in other schemes, e.g. Learning Commons, and their links there (CQ6)."""
        return catalog.counterparts(reader, scheme_id)

    @app.post("/api/imports/platform-step", status_code=201)
    def import_platform_step(body: PlatformStep, response: Response) -> dict:
        """Import one finished step of a KST platform run. Answers as GET /api/structures/{id} does.

        `test` is needed only for responses the graph does not know yet, and `relation` only
        when several relations in the graph are equal to the one the step used."""
        if importer is None:
            raise HTTPException(503, "imports are off: start the API with --platform or KG_PLATFORM_URL")
        structure_id = importer.platform_step(ImportRequest(
            run=body.run, step=body.step, structure_id=body.structure.id, label=body.structure.label,
            test_id=body.test.id if body.test else None, test_label=body.test.label if body.test else None,
            relation=body.relation, lang=body.lang))
        response.headers["Location"] = f"/api/structures/{structure_id}"
        return catalog.structure(reader, structure_id)

    return app


def _error(message: str, status: int) -> JSONResponse:
    return JSONResponse({"error": message}, status_code=status)


def _invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
    return _error("; ".join(f"{e['loc'][-1]}: {e['msg']}" for e in error.errors()), 400)


def _download(text: str, media_type: str, filename: str) -> Response:
    return Response(text.encode("utf-8"), media_type=f"{media_type}; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})
