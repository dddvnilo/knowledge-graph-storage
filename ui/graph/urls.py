from django.urls import path
from . import views


urlpatterns = [
    # Knowledge structures
    path("", views.structure_list, name="structure_list"),
    path(
        "structures/<str:structure_id>/",
        views.structure_detail,
        name="structure_detail",
    ),

    # Structure comparison
    path(
        "compare/",
        views.structure_compare,
        name="structure_compare",
    ),

    # Tests
    path(
        "tests/",
        views.test_list,
        name="test_list",
    ),
    path(
        "tests/<str:test_id>/",
        views.test_detail,
        name="test_detail",
    ),

    # Competency schemes
    path(
        "schemes/",
        views.scheme_list,
        name="scheme_list",
    ),
    path(
        "schemes/<str:scheme_id>/",
        views.scheme_detail,
        name="scheme_detail",
    ),

    # Response datasets
    path(
        "datasets/",
        views.dataset_list,
        name="dataset_list",
    ),
    path(
        "datasets/<str:dataset_id>/",
        views.dataset_detail,
        name="dataset_detail",
    ),
    path(
    "import/",
    views.import_platform_step,
    name="import_platform_step",
    ),
]