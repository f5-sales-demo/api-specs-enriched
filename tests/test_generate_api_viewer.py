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


@pytest.mark.parametrize(("kind", "other"), [("http", "dns"), ("dns", "http")])
def test_namespaced_monitor_resource_includes_only_its_operations(kind: str, other: str) -> None:
    prefix = f"ves.io.schema.observability.synthetic_monitor.v1_{kind}_monitor"
    other_prefix = f"ves.io.schema.observability.synthetic_monitor.v1_{other}_monitor"
    spec = {
        "paths": {
            f"/{kind}-monitors": {
                "get": {"operationId": f"{prefix}.API.List"},
                "post": {"operationId": f"{prefix}.API.Create"},
            },
            f"/filter-{kind}-monitors": {
                "post": {"operationId": f"{prefix}.CustomAPI.GetFiltered{kind.upper()}MonitorList"},
            },
            f"/{other}-monitors": {"get": {"operationId": f"{other_prefix}.API.List"}},
        },
    }

    page = generate_api_viewer.generate_resource_page(
        "observability", f"synthetic_monitorv1_{kind}_monitor", spec
    )

    assert f"title: {kind.upper()} Monitor API resource" in page
    assert page.count("../../../observability/operations/") == 3
    slug = f"vesioschemaobservabilitysynthetic_monitorv1_{kind}_monitor"
    assert f"{slug}apilist/" in page
    assert f"{slug}apicreate/" in page
    assert f"{slug}customapigetfiltered{kind}monitorlist/" in page
    assert f"{other}-monitor" not in page
    assert "../../../../specifications/api/observability.json" in page


def test_dns_resource_preserves_literal_path_placeholders_in_code_spans() -> None:
    path = "/namespaces/{metadata.namespace}/v1_dns_monitors/{metadata.name}"
    spec = {
        "paths": {
            path: {
                "get": {
                    "operationId": "ves.io.schema.observability.synthetic_monitor.v1_dns_monitor.API.Get"
                },
            },
        },
    }

    page = generate_api_viewer.generate_resource_page(
        "observability", "synthetic_monitorv1_dns_monitor", spec
    )

    assert f"`{path}`" in page
    assert "&#123;" not in page
    assert "&#125;" not in page


def test_waf_monitoring_uses_exact_namespace_and_literal_placeholders() -> None:
    path = "/api/data/namespaces/{namespace}/wafs/metrics/client/security_events"
    spec = {
        "paths": {
            path: {
                "post": {
                    "operationId": "ves.io.schema.waf.WAFMonitoringAPI.ClientSecurityEventsMetrics"
                },
            },
            "/waf-exclusion-policies": {
                "get": {"operationId": "ves.io.schema.waf_exclusion_policy.API.List"},
            },
            "/waf-signatures": {
                "get": {
                    "operationId": "ves.io.schema.waf_signatures_changelog.SignatureCustomApi.GetStagedSignatures"
                },
            },
        },
    }

    page = generate_api_viewer.generate_resource_page("virtual", "waf", spec)

    assert "title: WAF Monitoring API resource" in page
    slug = "vesioschemawafwafmonitoringapiclientsecurityeventsmetrics"
    assert f"| [POST](../../../virtual/operations/{slug}/) | `{path}` |" in page
    assert page.count("../../../virtual/operations/") == 1
    assert "/waf-exclusion-policies" not in page
    assert "/waf-signatures" not in page
    assert "../../../../specifications/api/virtual.json" in page
