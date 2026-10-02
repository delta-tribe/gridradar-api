"""MCP server over the public GridRadar API (stdio)."""

from __future__ import annotations

import json
from typing import Any

from mcp.server.mcpserver import MCPServer

from .client import GridRadarClient

mcp = MCPServer(
    name="gridradar",
    instructions=(
        "GridRadar public API: Italian cadastre (catasto), E-Distribuzione grid "
        "saturation, GIS layer catalog, measurements, slope analysis, map drawings "
        "and uploaded map assets. Authenticates with GRIDRADAR_API_KEY. "
        "Org-scoped tools take org_id, falling back to GRIDRADAR_ORG_ID; "
        "call list_orgs to find it."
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
def list_province() -> str:
    """List Italian provinces in the cadastral catalog."""
    return _call("list_province")


@mcp.tool()
def list_comuni(sigla_provincia: str) -> str:
    """List the comuni of a province by its two-letter code (e.g. TO)."""
    return _call("list_comuni", sigla_provincia)


@mcp.tool()
def list_fogli(codice_catastale: str) -> str:
    """List the cadastral fogli of a comune by Belfiore code (e.g. L219)."""
    return _call("list_fogli", codice_catastale)


@mcp.tool()
def get_comune(codice_catastale: str) -> str:
    """Return a comune's details by Belfiore code."""
    return _call("get_comune", codice_catastale)


@mcp.tool()
def search_particella(
    comune: str,
    foglio: str,
    particella: str,
    sezione: str | None = None,
) -> str:
    """Find a cadastral parcel (geometry included) by comune code, foglio and particella."""
    return _call("search_particella", comune, foglio, particella, sezione)


@mcp.tool()
def search_particella_at_point(lon: float, lat: float) -> str:
    """Find the cadastral parcel containing a WGS84 lon/lat point."""
    return _call("search_particella_at_point", lon, lat)


@mcp.tool()
def search_particelle_batch(payload: dict[str, Any]) -> str:
    """Look up several parcels at once. Payload matches POST /catasto/ricerca/batch."""
    return _call("search_particelle_batch", payload)


@mcp.tool()
def get_inspire_parcel(inspire_id: str) -> str:
    """Return a cadastral parcel by INSPIRE identifier."""
    return _call("get_inspire_parcel", inspire_id)


@mcp.tool()
def list_edist_periods() -> str:
    """List the available E-Distribuzione data periods."""
    return _call("list_edist_periods")


@mcp.tool()
def get_edist_saturation(
    sigla: str,
    periodo: str | None = None,
    include_inversion: bool | None = None,
) -> str:
    """Return E-Distribuzione primary substation saturation for a province."""
    return _call("get_edist_saturation", sigla, periodo, include_inversion)


@mcp.tool()
def get_edist_positions(sigla: str, periodo: str | None = None) -> str:
    """Return E-Distribuzione primary substation positions for a province."""
    return _call("get_edist_positions", sigla, periodo)


@mcp.tool()
def get_catalog() -> str:
    """Return the GIS layer catalog visible to this key."""
    return _call("get_catalog")


@mcp.tool()
def resolve_catalog(payload: dict[str, Any]) -> str:
    """Resolve catalog layer ids to connection descriptors. Payload matches POST /gis/catalog/resolve."""
    return _call("resolve_catalog", payload)


@mcp.tool()
def list_measurements(org_id: int | None = None) -> str:
    """List saved measurements of an organization."""
    return _call("list_measurements", org_id=org_id)


@mcp.tool()
def create_measurement(payload: dict[str, Any], org_id: int | None = None) -> str:
    """Create a measurement. Payload matches POST /orgs/{org_id}/measurements."""
    return _call("create_measurement", payload, org_id=org_id)


@mcp.tool()
def delete_measurement(measurement_id: int, org_id: int | None = None) -> str:
    """Delete a measurement."""
    return _call("delete_measurement", measurement_id, org_id=org_id)


@mcp.tool()
def analyze_slope(payload: dict[str, Any], org_id: int | None = None) -> str:
    """Slope and elevation statistics over a polygon. Payload matches POST /orgs/{org_id}/analyses/slope."""
    return _call("analyze_slope", payload, org_id=org_id)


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


def main() -> None:
    """Run the MCP server over stdio."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
