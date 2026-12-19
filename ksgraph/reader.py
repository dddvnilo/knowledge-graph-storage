"""The graph, in the files of store.toml or in Virtuoso, behind one interface.

A reader has two methods, which is all that ksgraph/catalog.py and the HTTP API (api/) need:

  select(query)   rows of a SELECT query as {variable: value} dicts (ksgraph.export.Select)
  graph(iri)      one named graph as an rdflib Graph; empty if the store has no such graph

`select` gives values as text, the same from both stores. `graph` keeps datatypes and
languages, so it is used where they matter (parameters, texts).

A store is a reader that can also be written to, for imports (ksgraph/platform_import.py):

  add(graph)      add the triples to the named graph with the graph's IRI
  drop(iri)       remove a named graph, if it exists
"""

from __future__ import annotations

from threading import Lock
from typing import Protocol

import requests
from rdflib import Dataset, Graph, URIRef
from requests.auth import HTTPDigestAuth

from .export import dataset_select, sparql_json_rows


class StoreUnavailable(Exception):
    """Virtuoso does not answer, or answers with an error."""


class Reader(Protocol):
    def select(self, query: str) -> list[dict[str, str]]: ...

    def graph(self, iri: str) -> Graph: ...


class Store(Reader, Protocol):
    def add(self, graph: Graph) -> None: ...

    def drop(self, iri: str) -> None: ...


class FileReader:
    """The files in store.toml, already loaded (ksgraph.store.load_dataset)."""

    def __init__(self, ds: Dataset) -> None:
        self._ds = ds
        self._select = dataset_select(ds)
        self._lock = Lock()             # rdflib's query parser is not meant for several threads

    def select(self, query: str) -> list[dict[str, str]]:
        with self._lock:
            return self._select(query)

    def graph(self, iri: str) -> Graph:
        g = Graph(identifier=URIRef(iri))
        with self._lock:
            for s, p, o, _ in self._ds.quads((None, None, None, URIRef(iri))):
                g.add((s, p, o))
        return g


class FileStore(FileReader):
    """The loaded files. `add` and `drop` change what is in memory, not the files themselves."""

    def add(self, graph: Graph) -> None:
        with self._lock:
            target = self._ds.graph(graph.identifier)
            for triple in graph:
                target.add(triple)

    def drop(self, iri: str) -> None:
        with self._lock:
            self._ds.remove_graph(URIRef(iri))


class VirtuosoReader:
    """A running Virtuoso, through its public read-only SPARQL endpoint."""

    def __init__(self, endpoint: str, timeout: float = 30) -> None:
        self.endpoint = endpoint.rstrip("/")
        self.timeout = timeout

    def _query(self, query: str, accept: str) -> requests.Response:
        try:
            response = requests.post(f"{self.endpoint}/sparql", data={"query": query},
                                     headers={"Accept": accept}, timeout=self.timeout)
        except requests.RequestException as e:
            raise StoreUnavailable(f"Virtuoso does not answer at {self.endpoint}") from e
        if response.status_code >= 400:
            raise StoreUnavailable(f"Virtuoso refused a query (HTTP {response.status_code}): {response.text[:300]}")
        return response

    def select(self, query: str) -> list[dict[str, str]]:
        return sparql_json_rows(self._query(query, "application/sparql-results+json").json())

    def graph(self, iri: str) -> Graph:
        response = self._query(f"CONSTRUCT {{ ?s ?p ?o }} WHERE {{ GRAPH <{iri}> {{ ?s ?p ?o }} }}", "text/turtle")
        return Graph(identifier=URIRef(iri)).parse(data=response.content, format="turtle")   # Turtle is always UTF-8


class VirtuosoStore(VirtuosoReader):
    """A running Virtuoso with a user that may write (Graph Store Protocol, as tools/kg.py)."""

    def __init__(self, endpoint: str, user: str, password: str, timeout: float = 30) -> None:
        super().__init__(endpoint, timeout)
        self._auth = HTTPDigestAuth(user, password)

    def _write(self, path: str, **request) -> None:
        try:
            response = requests.post(f"{self.endpoint}/{path}", auth=self._auth, timeout=self.timeout, **request)
        except requests.RequestException as e:
            raise StoreUnavailable(f"Virtuoso does not answer at {self.endpoint}") from e
        if response.status_code >= 400:
            raise StoreUnavailable(f"Virtuoso refused to write (HTTP {response.status_code}): {response.text[:300]}")

    def add(self, graph: Graph) -> None:
        self._write("sparql-graph-crud-auth", params={"graph-uri": str(graph.identifier)},
                    data=graph.serialize(format="turtle").encode("utf-8"),
                    headers={"Content-Type": "text/turtle; charset=utf-8"})

    def drop(self, iri: str) -> None:
        self._write("sparql-auth", data={"query": f"DROP SILENT GRAPH <{iri}>"})
