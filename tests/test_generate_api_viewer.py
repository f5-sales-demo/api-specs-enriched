"""Regression tests for generated API-reference Markdown."""

from __future__ import annotations

import json
from urllib.parse import urljoin

import pytest

from scripts import generate_api_viewer


def test_catalog_uses_h2_category_sections() -> None:
    """Catalog category headings follow the document hierarchy."""
    rendered = generate_api_viewer.generate_catalog_mdx(
        [
            {
                "domain": "example",
                "title": "Example",
                "x-f5xc-category": "Security",
            },
        ],
    )

    assert "\n## Security\n" in rendered
    assert "\n### Security\n" not in rendered


def test_domain_summary_emits_consistent_table_spacing(tmp_path, monkeypatch) -> None:
    """Generated endpoint tables satisfy markdownlint's compact table style."""
    monkeypatch.setattr(generate_api_viewer, "SPEC_DIR", tmp_path)
    (tmp_path / "example.json").write_text(
        json.dumps(
            {
                "paths": {
                    "/v1/widgets": {
                        "get": {"summary": "List widgets."},
                    },
                },
            },
        ),
    )

    rendered = generate_api_viewer.generate_domain_summary(
        {
            "domain": "example",
            "title": "Example",
            "path_count": 1,
            "schema_count": 0,
        },
    )

    assert "| Method | Path | Description |\n| --- | --- | --- |" in rendered


def test_domain_summary_omits_blank_generated_sections(tmp_path, monkeypatch) -> None:
    """Empty optional sections do not emit consecutive blank lines."""
    monkeypatch.setattr(generate_api_viewer, "SPEC_DIR", tmp_path)

    rendered = generate_api_viewer.generate_domain_summary(
        {
            "domain": "example",
            "title": "Example",
            "path_count": 0,
            "schema_count": 0,
        },
    )

    assert "\n\n\n" not in rendered
    assert "## Use Cases" not in rendered
    assert "## Primary Resources" not in rendered


def test_resource_page_lists_all_and_only_exact_resource_operations() -> None:
    spec = {
        "paths": {
            "/widget": {
                "get": {"operationId": "ves.io.schema.widget.API.List"},
                "post": {"operationId": "ves.io.schema.widget.API.Create"},
                "x-source": "ignored",
            },
            "/widget-set": {"get": {"operationId": "ves.io.schema.widget_set.API.List"}},
        },
    }
    page = generate_api_viewer.generate_resource_page("example", "widget", spec)
    assert "title: Widget API resource" in page
    assert "| [GET](../../../example/operations/vesioschemawidgetapilist/) |" in page
    assert "| [POST](../../../example/operations/vesioschemawidgetapicreate/) |" in page
    assert "widget-set" not in page
    route = "https://example.test/project/api-reference/resources/example/widget/"
    assert urljoin(route, "../../../example/operations/vesioschemawidgetapilist/") == (
        "https://example.test/project/api-reference/example/operations/vesioschemawidgetapilist/"
    )
    assert urljoin(route, "../../../../specifications/api/example.json") == (
        "https://example.test/project/specifications/api/example.json"
    )


def test_resource_page_requires_exact_operations() -> None:
    with pytest.raises(ValueError, match="No OpenAPI operations"):
        generate_api_viewer.generate_resource_page("example", "widget", {"paths": {}})


def test_namespaced_http_monitor_resource_includes_only_its_operations() -> None:
    spec = {
        "paths": {
            "/http-monitors": {
                "get": {
                    "operationId": "ves.io.schema.observability.synthetic_monitor.v1_http_monitor.API.List",
                },
                "post": {
                    "operationId": "ves.io.schema.observability.synthetic_monitor.v1_http_monitor.API.Create",
                },
            },
            "/filter-http-monitors": {
                "post": {
                    "operationId": "ves.io.schema.observability.synthetic_monitor.v1_http_monitor.CustomAPI.GetFilteredHTTPMonitorList",
                },
            },
            "/dns-monitors": {
                "get": {
                    "operationId": "ves.io.schema.observability.synthetic_monitor.v1_dns_monitor.API.List",
                },
            },
        },
    }

    page = generate_api_viewer.generate_resource_page(
        "observability", "synthetic_monitorv1_http_monitor", spec
    )

    assert "title: HTTP Monitor API resource" in page
    assert page.count("../../../observability/operations/") == 3
    assert "vesioschemaobservabilitysynthetic_monitorv1_http_monitorapilist/" in page
    assert "vesioschemaobservabilitysynthetic_monitorv1_http_monitorapicreate/" in page
    assert (
        "vesioschemaobservabilitysynthetic_monitorv1_http_monitorcustomapigetfilteredhttpmonitorlist/"
        in page
    )
    assert "dns-monitor" not in page
    assert "../../../../specifications/api/observability.json" in page
