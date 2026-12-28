
from rdflib import Graph
import json

from urllib.request import urlopen, Request
from urllib.error import URLError, HTTPError
from urllib.parse import urlencode, quote

from django.shortcuts import render


API_BASE_URL = "http://127.0.0.1:8001/api/structures"


def structure_list(request):
    api_url = API_BASE_URL

    try:
        with urlopen(api_url) as response:
            data = json.loads(response.read().decode("utf-8"))

        structures = data["structures"]

        # Get unique structure types for the filter.
        kinds = sorted({
            structure.get("kind")
            for structure in structures
            if structure.get("kind")
        })

        error = None

    except (URLError, HTTPError, KeyError, ValueError) as e:
        structures = []
        kinds = []
        error = f"Could not load structures: {e}"

    return render(
        request,
        "graph/structure_list.html",
        {
            "structures": structures,
            "kinds": kinds,
            "error": error,
        },
    )


def structure_detail(request, structure_id):
    api_url = f"{API_BASE_URL}/{structure_id}"
    content_url = f"{api_url}/content"
    lineage_url = f"{api_url}/lineage"
    provenance_url = f"{api_url}/provenance"
    export_url = f"{api_url}/export?unknown=error"
    
    try:
        # Load basic structure information.
        with urlopen(api_url) as response:
            structure = json.loads(response.read().decode("utf-8"))

        # Load structure content.
        with urlopen(content_url) as response:
            content = json.loads(response.read().decode("utf-8"))

        # Prepare content depending on structure type.
        if structure["kind"] == "q_matrix":
            content["rows"] = [
                {
                    "item": item,
                    "cells": cells,
                }
                for item, cells in zip(content["items"], content["cells"])
            ]

        elif structure["kind"] == "prerequisite_relation":
            content["relations"] = [
                {
                    "prerequisite": pair[0],
                    "dependent": pair[1],
                }
                for pair in content["direct"]
            ]

        elif structure["kind"] == "knowledge_space":
            states = content["states"]
            items = content["items"]

            content["rows"] = [
                {
                    "state_number": index + 1,
                    "values": state,
                }
                for index, state in enumerate(states)
            ]

            content["graph_nodes"] = []

            for index, state in enumerate(states):
                mastered_items = [
                    items[i]
                    for i, value in enumerate(state)
                    if value == 1
                ]

                label = (
                    "{" + ", ".join(mastered_items) + "}"
                    if mastered_items
                    else "Empty"
                )

                content["graph_nodes"].append({
                    "id": f"state-{index}",
                    "label": label,
                    "state_number": index + 1,
                })

            state_lookup = {
                tuple(state): index
                for index, state in enumerate(states)
            }

            content["graph_edges"] = []

            for index, state in enumerate(states):
                for item_index, value in enumerate(state):

                    if value == 0:
                        next_state = list(state)
                        next_state[item_index] = 1
                        next_state = tuple(next_state)

                        if next_state in state_lookup:
                            target_index = state_lookup[next_state]

                            content["graph_edges"].append({
                                "source": f"state-{index}",
                                "target": f"state-{target_index}",
                                "item": items[item_index],
                            })

        # Load lineage information.
        with urlopen(lineage_url) as response:
            lineage = json.loads(response.read().decode("utf-8"))

        # Load provenance information in Turtle format.
        with urlopen(provenance_url) as response:
            provenance_data = response.read().decode("utf-8")

        provenance_graph = Graph()
        provenance_graph.parse(
            data=provenance_data,
            format="turtle",
        )

        def shorten_uri(value):
            if "#" in value:
                return value.rsplit("#", 1)[-1]
            if "/" in value:
                return value.rstrip("/").rsplit("/", 1)[-1]
            return value

        provenance = [
            {
                "subject": shorten_uri(str(subject)),
                "predicate": shorten_uri(str(predicate)),
                "object": shorten_uri(str(obj)),
            }
            for subject, predicate, obj in provenance_graph
        ]

        provenance.sort(
            key=lambda row: (
                row["subject"],
                row["predicate"],
                row["object"],
            )
        )

        error = None

    except (URLError, HTTPError, KeyError, ValueError) as e:
        structure = None
        content = None
        lineage = None
        provenance = None
        error = f"Could not load structure: {e}"

    return render(
        request,
        "graph/structure_detail.html",
        {
            "structure": structure,
            "content": content,
            "lineage": lineage,
            "provenance": provenance,
            "error": error,
            "export_url": export_url,
        },
    )



def structure_compare(request):
    structures_url = API_BASE_URL

    structures = []
    results = None
    comparison_error = None

    graph_data = None
    graph_structures = []
    graph_error = None

    reference_id = request.GET.get("reference", "")
    candidate_ids = request.GET.getlist("candidate")
    mode = request.GET.get("mode", "lenient")

    try:
        # Load available structures for the selection menus.
        with urlopen(structures_url) as response:
            data = json.loads(response.read().decode("utf-8"))

        structures = data["structures"]

        # Run comparison only after the user submits the form.
        if reference_id and candidate_ids:

            compare_url = (
                "http://127.0.0.1:8001/api/compare?"
                + urlencode([
                    ("reference", reference_id),
                    *[("candidate", candidate) for candidate in candidate_ids],
                    ("mode", mode),
                ])
            )

            with urlopen(compare_url) as response:
                comparison_data = json.loads(
                    response.read().decode("utf-8")
                )

            if "error" in comparison_data:
                comparison_error = comparison_data["error"]

            else:
                results = comparison_data

                # Build a combined graph for prerequisite relations.
                if results.get("kind") == "prerequisite_relation":

                    try:
                        graph_structure_ids = list(
                            dict.fromkeys([reference_id, *candidate_ids])
                        )

                        structure_lookup = {
                            structure["id"]: structure
                            for structure in structures
                        }

                        graph_nodes = set()
                        graph_edges = []
                        edge_groups = {}

                        colors = [
                            "#315f9d",
                            "#23966b",
                            "#d58a35",
                            "#8757a5",
                            "#cf5c70",
                            "#258f9b",
                            "#777777",
                            "#a17b35",
                        ]

                        for structure_index, structure_id in enumerate(
                            graph_structure_ids
                        ):

                            content_url = (
                                f"{API_BASE_URL}/{structure_id}/content"
                            )

                            with urlopen(content_url) as response:
                                content = json.loads(
                                    response.read().decode("utf-8")
                                )

                            structure_info = structure_lookup.get(
                                structure_id, {}
                            )

                            structure_label = structure_info.get(
                                "label",
                                structure_id,
                            )

                            structure_color = colors[
                                structure_index % len(colors)
                            ]

                            graph_structures.append({
                                "id": structure_id,
                                "label": structure_label,
                                "color": structure_color,
                            })

                            # Add all nodes belonging to this structure.
                            for node in content.get("nodes", []):
                                graph_nodes.add(str(node))

                            # Add the direct prerequisite relations.
                            for pair in content.get("direct", []):

                                if len(pair) != 2:
                                    continue

                                source = str(pair[0])
                                target = str(pair[1])

                                graph_nodes.add(source)
                                graph_nodes.add(target)

                                edge = {
                                    "id": f"edge-{len(graph_edges)}",
                                    "source": source,
                                    "target": target,
                                    "structureIndex": structure_index,
                                    "structureId": structure_id,
                                    "structureLabel": structure_label,
                                    "color": structure_color,
                                    "curveOffset": 0,
                                }

                                graph_edges.append(edge)

                                pair_key = (source, target)

                                if pair_key not in edge_groups:
                                    edge_groups[pair_key] = []

                                edge_groups[pair_key].append(edge)

                        # Separate overlapping edges visually.
                        for edges in edge_groups.values():

                            edge_count = len(edges)

                            for index, edge in enumerate(edges):
                                edge["curveOffset"] = (
                                    index - (edge_count - 1) / 2
                                ) * 35

                        graph_data = {
                            "nodes": [
                                {
                                    "id": node,
                                    "label": node,
                                }
                                for node in sorted(graph_nodes)
                            ],
                            "edges": graph_edges,
                        }

                    except (
                        URLError,
                        HTTPError,
                        KeyError,
                        ValueError,
                        TypeError,
                    ) as e:

                        graph_error = (
                            f"Could not load graph data: {e}"
                        )

    except HTTPError as e:
        try:
            error_data = json.loads(e.read().decode("utf-8"))
            comparison_error = error_data.get(
                "detail",
                error_data.get("error", str(e)),
            )
        except (ValueError, UnicodeDecodeError):
            comparison_error = str(e)

    except (URLError, KeyError, ValueError) as e:
        comparison_error = f"Could not perform comparison: {e}"

    return render(
        request,
        "graph/comparison.html",
        {
            "structures": structures,
            "reference_id": reference_id,
            "candidate_ids": candidate_ids,
            "mode": mode,
            "results": results,
            "comparison_error": comparison_error,
            "graph_data": graph_data,
            "graph_structures": graph_structures,
            "graph_error": graph_error,
        },
    )

# ---------------------------------------------------------
# Helper function for the additional API endpoints
# ---------------------------------------------------------

API_ROOT_URL = "http://127.0.0.1:8001/api"


def get_api_data(endpoint):
    """
    Fetch JSON data from the API.
    """
    url = f"{API_ROOT_URL}/{endpoint.lstrip('/')}"

    with urlopen(url) as response:
        return json.loads(response.read().decode("utf-8"))


def import_platform_step(request):
    error = None
    result_json = None

    if request.method == "POST":
        run_id = request.POST.get("run", "").strip()
        step_id = request.POST.get("step", "").strip()
        structure_id = request.POST.get("structure_id", "").strip()
        structure_label = request.POST.get("structure_label", "").strip()

        test_id = request.POST.get("test_id", "").strip()
        test_label = request.POST.get("test_label", "").strip()
        relation = request.POST.get("relation", "").strip()
        lang = request.POST.get("lang", "en").strip() or "en"

        if not all([run_id, step_id, structure_id, structure_label]):
            error = "Run, step, structure ID and structure label are required."

        elif bool(test_id) != bool(test_label):
            error = "Please provide both test ID and test label, or leave both empty."

        else:
            payload = {
                "run": run_id,
                "step": step_id,
                "structure": {
                    "id": structure_id,
                    "label": structure_label,
                },
                "lang": lang,
            }

            if test_id and test_label:
                payload["test"] = {
                    "id": test_id,
                    "label": test_label,
                }

            if relation:
                payload["relation"] = relation

            try:
                import_url = f"{API_ROOT_URL}/imports/platform-step"

                api_request = Request(
                    import_url,
                    data=json.dumps(payload).encode("utf-8"),
                    headers={
                        "Content-Type": "application/json",
                        "Accept": "application/json",
                    },
                    method="POST",
                )

                with urlopen(api_request) as response:
                    result = json.loads(
                        response.read().decode("utf-8")
                    )

                result_json = json.dumps(
                    result,
                    indent=2,
                    ensure_ascii=False,
                )

            except HTTPError as e:
                try:
                    error_data = json.loads(e.read().decode("utf-8"))
                    error = error_data.get(
                        "detail",
                        error_data.get("error", str(e)),
                    )
                except (ValueError, UnicodeDecodeError):
                    error = str(e)

            except (URLError, ValueError) as e:
                error = f"Could not import platform step: {e}"

    return render(
        request,
        "graph/import.html",
        {
            "error": error,
            "result_json": result_json,
        },
    )

# ---------------------------------------------------------
# Tests
# ---------------------------------------------------------

def test_list(request):
    tests = []
    error = None

    try:
        data = get_api_data("tests")
        tests = data.get("tests", [])

    except (URLError, HTTPError, KeyError, ValueError) as e:
        error = f"Could not load tests: {e}"

    return render(
        request,
        "graph/test_list.html",
        {
            "tests": tests,
            "error": error,
        },
    )


def test_detail(request, test_id):
    test = None
    error = None

    try:
        encoded_id = quote(test_id, safe="")
        test = get_api_data(f"tests/{encoded_id}")

    except (URLError, HTTPError, KeyError, ValueError) as e:
        error = f"Could not load test: {e}"

    return render(
        request,
        "graph/test_detail.html",
        {
            "test": test,
            "error": error,
        },
    )


# ---------------------------------------------------------
# Competency schemes
# ---------------------------------------------------------

def scheme_list(request):
    schemes = []
    error = None

    try:
        data = get_api_data("schemes")
        schemes = data.get("schemes", [])

    except (URLError, HTTPError, KeyError, ValueError) as e:
        error = f"Could not load competency schemes: {e}"

    return render(
        request,
        "graph/scheme_list.html",
        {
            "schemes": schemes,
            "error": error,
        },
    )


def scheme_detail(request, scheme_id):
    scheme = None
    error = None

    try:
        encoded_id = quote(scheme_id, safe="")
        scheme = get_api_data(f"schemes/{encoded_id}")

    except (URLError, HTTPError, KeyError, ValueError) as e:
        error = f"Could not load competency scheme: {e}"

    return render(
        request,
        "graph/scheme_detail.html",
        {
            "scheme": scheme,
            "error": error,
        },
    )


# ---------------------------------------------------------
# Response datasets
# ---------------------------------------------------------

def dataset_list(request):
    datasets = []
    error = None

    try:
        data = get_api_data("response-datasets")
        datasets = data.get("response_datasets", [])

    except (URLError, HTTPError, KeyError, ValueError) as e:
        error = f"Could not load response datasets: {e}"

    return render(
        request,
        "graph/dataset_list.html",
        {
            "datasets": datasets,
            "error": error,
        },
    )


def dataset_detail(request, dataset_id):
    dataset = None
    error = None

    try:
        data = get_api_data("response-datasets")
        datasets = data.get("response_datasets", [])

        dataset = next(
            (
                item
                for item in datasets
                if item.get("id") == dataset_id
            ),
            None,
        )

        if dataset is None:
            error = f"Response dataset '{dataset_id}' was not found."

    except (URLError, HTTPError, KeyError, ValueError) as e:
        error = f"Could not load response dataset: {e}"

    return render(
        request,
        "graph/dataset_detail.html",
        {
            "dataset": dataset,
            "error": error,
        },
    )