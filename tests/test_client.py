"""Client requests and MCP registration for the public GridRadar API."""

from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from gridradar_api import ConfigError, GridRadarApiError, GridRadarClient, GridRadarConfig, load_config


def _client(handler, org_id: int | None = None) -> GridRadarClient:
    config = GridRadarConfig(api_key="gispv_test", api_url="https://api.example", org_id=org_id)
    return GridRadarClient(config, transport=httpx.MockTransport(handler))


def test_sends_bearer_key_and_org_header_for_visura():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(202, json={"job_id": "job-1", "status": "queued"})

    payload = {
        "province": "EXAMPLE",
        "municipality": "Example Town",
        "tipo_catasto": "F",
        "sheet": "1",
        "parcel": "2",
    }
    with _client(handler, org_id=3) as client:
        client.search_visura(payload)

    request = seen[0]
    assert request.headers["Authorization"] == "Bearer gispv_test"
    assert request.headers["X-Org-Id"] == "3"
    assert request.method == "POST"
    assert request.url.path == "/sister/cadastral/search"
    assert json.loads(request.content) == payload


def test_org_scoped_call_uses_default_org_as_path_and_header():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(201, json={"id": 1})

    with _client(handler, org_id=7) as client:
        client.create_drawing_collection({"name": "site"})

    request = seen[0]
    assert request.method == "POST"
    assert request.url.path == "/orgs/7/map-drawings/collections"
    assert request.headers["X-Org-Id"] == "7"
    assert json.loads(request.content) == {"name": "site"}


def _catalog_layer(layer_id: str) -> dict:
    return {
        "id": layer_id,
        "name": f"Layer {layer_id}",
        "description": None,
        "source_url": None,
        "enabled": True,
    }


def test_list_catalog_layers_flattens_tree_without_service_urls():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/gis/catalog"
        assert request.url.params.get("nested") == "true"
        return httpx.Response(
            200,
            json={
                "catalog_version": "abc",
                "sources": [
                    {
                        "id": "example_source",
                        "name": "Example Geoportal",
                        "layers": [
                            {
                                "id": "example_layer",
                                "name": "Example layer",
                                "description": "Demo description",
                                "source_url": "https://example.com/geoportal",
                                "enabled": True,
                            }
                        ],
                        "subgroups": [
                            {
                                "id": "sg1",
                                "name": "Subgroup",
                                "layers": [
                                    {
                                        "id": "nested_layer",
                                        "name": "Nested",
                                        "description": None,
                                        "source_url": None,
                                        "enabled": True,
                                    }
                                ],
                            }
                        ],
                    }
                ],
            },
        )

    with _client(handler) as client:
        rows = client.list_catalog_layers()

    assert rows == [
        {
            "id": "example_layer",
            "name": "Example layer",
            "description": "Demo description",
            "source_url": "https://example.com/geoportal",
            "source_id": "example_source",
            "source_name": "Example Geoportal",
            "subgroup_id": None,
            "subgroup_name": None,
            "path": ["Example Geoportal"],
            "enabled": True,
        },
        {
            "id": "nested_layer",
            "name": "Nested",
            "description": None,
            "source_url": None,
            "source_id": "example_source",
            "source_name": "Example Geoportal",
            "subgroup_id": "sg1",
            "subgroup_name": "Subgroup",
            "path": ["Example Geoportal", "Subgroup"],
            "enabled": True,
        },
    ]


def test_list_catalog_layers_walks_folders_and_deep_groups():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "catalog_version": "abc",
                "sources": [
                    {
                        "id": "example_source",
                        "name": "Example Geoportal",
                        "path": [{"id": "example_folder", "name": "Example folder"}],
                        "subgroups": [
                            {
                                "id": "plan",
                                "name": "Plan",
                                "layers": [],
                                "subgroups": [
                                    {
                                        "id": "sheet",
                                        "name": "Sheet",
                                        "layers": [_catalog_layer("sheet_layer")],
                                        "subgroups": [
                                            {
                                                "id": "theme",
                                                "name": "Theme",
                                                "layers": [_catalog_layer("deep_layer")],
                                            }
                                        ],
                                    }
                                ],
                            }
                        ],
                    }
                ],
            },
        )

    with _client(handler) as client:
        rows = client.list_catalog_layers()

    assert [(row["id"], row["subgroup_id"], row["path"]) for row in rows] == [
        ("sheet_layer", "sheet", ["Example folder", "Example Geoportal", "Plan", "Sheet"]),
        (
            "deep_layer",
            "theme",
            ["Example folder", "Example Geoportal", "Plan", "Sheet", "Theme"],
        ),
    ]
    assert {row["source_id"] for row in rows} == {"example_source"}


def test_get_catalog_defaults_to_two_level_shape():
    def handler(request: httpx.Request) -> httpx.Response:
        assert "nested" not in request.url.params
        return httpx.Response(200, json={"catalog_version": "abc", "sources": []})

    with _client(handler) as client:
        assert client.get_catalog() == {"catalog_version": "abc", "sources": []}


def test_create_layer_selection_posts_org_path():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(201, json={"id": 9, "layer_ids": ["example_layer"]})

    payload = {
        "name": "Demo",
        "scope": "personal",
        "layer_ids": ["example_layer"],
    }
    with _client(handler, org_id=2) as client:
        client.create_layer_selection(payload)

    assert seen[0].url.path == "/orgs/2/layer-selections"
    assert json.loads(seen[0].content) == payload


def test_org_scoped_call_without_org_fails_before_request():
    def handler(_request: httpx.Request) -> httpx.Response:
        raise AssertionError("no request expected")

    with _client(handler) as client, pytest.raises(ConfigError):
        client.list_assets()


def test_error_detail_is_raised():
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, json={"detail": "Forbidden"})

    with _client(handler) as client, pytest.raises(GridRadarApiError) as exc:
        client.list_orgs()

    assert exc.value.status_code == 403
    assert "Forbidden" in str(exc.value)


def test_delete_returns_none_on_204():
    with _client(lambda _r: httpx.Response(204), org_id=1) as client:
        assert client.delete_asset(3) is None


def test_raw_endpoints_return_bytes():
    with _client(lambda _r: httpx.Response(200, content=b"PK\x03\x04"), org_id=1) as client:
        assert client.export_drawing_collection_kmz(5) == b"PK\x03\x04"
        assert client.download_visura_pdf("job-9") == b"PK\x03\x04"


def test_load_config_from_env(monkeypatch):
    monkeypatch.setenv("GRIDRADAR_API_KEY", "gispv_env")
    monkeypatch.setenv("GRIDRADAR_ORG_ID", "4")
    monkeypatch.delenv("GRIDRADAR_API_URL", raising=False)

    config = load_config()

    assert config == GridRadarConfig(
        api_key="gispv_env", api_url="https://api.gridradar.it", org_id=4
    )


def test_load_config_requires_key(monkeypatch):
    monkeypatch.delenv("GRIDRADAR_API_KEY", raising=False)

    with pytest.raises(ConfigError):
        load_config()


def test_mcp_server_registers_tools():
    from gridradar_api.mcp_server import mcp

    names = {tool.name for tool in asyncio.run(mcp.list_tools())}
    assert {
        "list_orgs",
        "list_catalog_layers",
        "create_layer_selection",
        "get_drawings",
        "search_visura",
        "get_visura_quota",
    } <= names
    assert "get_edist_saturation" not in names
    assert "search_particella" not in names
    assert "resolve_catalog" not in names
