"""MCP server over the public GridRadar API (stdio)."""

from __future__ import annotations

import json
from typing import Any

from mcp.server.mcpserver import MCPServer

from .client import GridRadarClient

mcp = MCPServer(
    name="gridradar",
    instructions=(
        "GridRadar public API: organization and member management, layer catalog "
        "metadata (ids, descriptions, reference geoportals — never WMS/ArcGIS "
        "connection URLs), layer selections, map drawings and uploaded assets, "
        "cadastral visure (SISTER). Authenticates with GRIDRADAR_API_KEY. "
        "Org-scoped tools take org_id, falling back to GRIDRADAR_ORG_ID; call "
        "list_orgs to find it. To build a selection from a user query: call "
        "list_catalog_layers, pick matching layer ids, then "
        "create_layer_selection."
    ),
)


def _json(data: Any) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False, default=str)


def _call(method: str, *args: Any, **kwargs: Any) -> str:
    with GridRadarClient() as client:
        result = getattr(client, method)(*args, **kwargs)
    return _json(result if result is not None else {"ok": True})


@mcp.tool()
def list_orgs() -> str:
    """List the organizations this API key can act on (use their id as org_id)."""
    return _call("list_orgs")


@mcp.tool()
def get_org(org_id: int | None = None) -> str:
    """Return one organization."""
    return _call("get_org", org_id=org_id)


@mcp.tool()
def list_members(org_id: int | None = None) -> str:
    """List members of an organization."""
    return _call("list_members", org_id=org_id)


@mcp.tool()
def add_member(payload: dict[str, Any], org_id: int | None = None) -> str:
    """Add or invite a member. Payload matches POST /orgs/{org_id}/members."""
    return _call("add_member", payload, org_id=org_id)


@mcp.tool()
def get_subscription(org_id: int | None = None) -> str:
    """Return the organization's subscription summary."""
    return _call("get_subscription", org_id=org_id)


@mcp.tool()
def get_catalog(nested: bool = False) -> str:
    """Return the layer catalog tree (metadata only: no WMS/ArcGIS service URLs).

    nested=True keeps groups nested at any depth; each source lists its folders in path.
    """
    return _call("get_catalog", nested=nested)


@mcp.tool()
def list_catalog_layers() -> str:
    """Flat list of layers: id, name, description, source_url, source_name, path.

    path is the group names from the outermost folder down to the layer's group.
    Use this to discover which layers match a user query before creating a
    layer selection. source_url is the reference geoportal page, not a GIS endpoint.
    """
    return _call("list_catalog_layers")


@mcp.tool()
def get_catalog_version() -> str:
    """Return the catalog version hash (reload get_catalog when it changes)."""
    return _call("get_catalog_version")


@mcp.tool()
def list_layer_selections(org_id: int | None = None) -> str:
    """List personal and organization layer selections (saved layer id presets)."""
    return _call("list_layer_selections", org_id=org_id)


@mcp.tool()
def create_layer_selection(payload: dict[str, Any], org_id: int | None = None) -> str:
    """Create a layer selection from layer ids.

    Payload: name, scope ('personal' or 'organization'), layer_ids (list of
    catalog ids), optional description and layer_opacities.
    """
    return _call("create_layer_selection", payload, org_id=org_id)


@mcp.tool()
def update_layer_selection(
    selection_id: int, payload: dict[str, Any], org_id: int | None = None
) -> str:
    """Update a layer selection (name, description, layer_ids, opacities)."""
    return _call("update_layer_selection", selection_id, payload, org_id=org_id)


@mcp.tool()
def delete_layer_selection(selection_id: int, org_id: int | None = None) -> str:
    """Delete a layer selection."""
    return _call("delete_layer_selection", selection_id, org_id=org_id)


@mcp.tool()
def get_drawings(org_id: int | None = None) -> str:
    """Return the drawing collections and traces of an organization."""
    return _call("get_drawings", org_id=org_id)


@mcp.tool()
def buffer_geometry(payload: dict[str, Any], org_id: int | None = None) -> str:
    """Buffer a geometry. Payload matches POST /orgs/{org_id}/map-drawings/buffer."""
    return _call("buffer_geometry", payload, org_id=org_id)


@mcp.tool()
def create_drawing_collection(payload: dict[str, Any], org_id: int | None = None) -> str:
    """Create a drawing collection."""
    return _call("create_drawing_collection", payload, org_id=org_id)


@mcp.tool()
def create_drawing_trace(
    collection_id: int, payload: dict[str, Any], org_id: int | None = None
) -> str:
    """Add a trace (GeoJSON geometry) to a drawing collection."""
    return _call("create_drawing_trace", collection_id, payload, org_id=org_id)


@mcp.tool()
def delete_drawing_trace(trace_id: int, org_id: int | None = None) -> str:
    """Delete a drawing trace."""
    return _call("delete_drawing_trace", trace_id, org_id=org_id)


@mcp.tool()
def list_assets(org_id: int | None = None) -> str:
    """List uploaded map assets of an organization."""
    return _call("list_assets", org_id=org_id)


@mcp.tool()
def get_asset(asset_id: int, org_id: int | None = None) -> str:
    """Return one uploaded map asset."""
    return _call("get_asset", asset_id, org_id=org_id)


@mcp.tool()
def search_visura(payload: dict[str, Any], org_id: int | None = None) -> str:
    """Enqueue a parcel visura. Payload matches POST /sister/cadastral/search."""
    return _call("search_visura", payload, org_id=org_id)


@mcp.tool()
def search_visura_by_subject(payload: dict[str, Any], org_id: int | None = None) -> str:
    """Enqueue a subject visura. Payload matches POST /sister/cadastral/subject-search."""
    return _call("search_visura_by_subject", payload, org_id=org_id)


@mcp.tool()
def get_visura_quota(org_id: int | None = None) -> str:
    """Return remaining visura credits for the organization."""
    return _call("get_visura_quota", org_id=org_id)


@mcp.tool()
def list_visura_jobs(org_id: int | None = None) -> str:
    """List visura jobs for the organization."""
    return _call("list_visura_jobs", org_id=org_id)


@mcp.tool()
def get_visura_job(job_id: str, org_id: int | None = None) -> str:
    """Return the status of one visura job."""
    return _call("get_visura_job", job_id, org_id=org_id)


def main() -> None:
    """Run the MCP server over stdio."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
