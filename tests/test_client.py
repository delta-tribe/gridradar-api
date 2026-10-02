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


def test_sends_bearer_key_and_query_params():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"ok": True})

    with _client(handler) as client:
        client.search_particella("L219", "12", "34")

    request = seen[0]
    assert request.headers["Authorization"] == "Bearer gispv_test"
    assert "X-Org-Id" not in request.headers
    assert request.url.path == "/catasto/ricerca"
    assert dict(request.url.params) == {"comune": "L219", "foglio": "12", "particella": "34"}


def test_org_scoped_call_uses_default_org_as_path_and_header():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(201, json={"id": 1})

    with _client(handler, org_id=7) as client:
        client.create_measurement({"name": "m"})

    request = seen[0]
    assert request.method == "POST"
    assert request.url.path == "/orgs/7/measurements"
    assert request.headers["X-Org-Id"] == "7"
    assert json.loads(request.content) == {"name": "m"}


def test_org_scoped_call_without_org_fails_before_request():
    def handler(_request: httpx.Request) -> httpx.Response:
        raise AssertionError("no request expected")

    with _client(handler) as client, pytest.raises(ConfigError):
        client.list_measurements()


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
    assert {"list_orgs", "search_particella", "get_edist_saturation", "get_drawings"} <= names
