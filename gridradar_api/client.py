"""Synchronous client for the public GridRadar API.

Every method maps to one operation in ``/public/openapi.json``. The backend test
``backend/tests/test_public_api.py`` fails if a call here leaves that subset.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx

from .config import ConfigError, GridRadarConfig, load_config


class GridRadarApiError(RuntimeError):
    """Raised when the GridRadar API returns an error response."""

    def __init__(self, status_code: int, message: str, payload: Any | None = None) -> None:
        super().__init__(f"GridRadar API HTTP {status_code}: {message}")
        self.status_code = status_code
        self.payload = payload


class GridRadarClient:
    """Thin wrapper over the public GridRadar routes, authenticated with an API key."""

    def __init__(
        self,
        config: GridRadarConfig | None = None,
        *,
        timeout: float = 60.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.config = config or load_config()
        self._client = httpx.Client(
            base_url=self.config.api_url,
            timeout=timeout,
            transport=transport,
            headers={
                "Authorization": f"Bearer {self.config.api_key}",
                "Accept": "application/json",
            },
        )

    def close(self) -> None:
        """Close the underlying HTTP client."""
        self._client.close()

    def __enter__(self) -> GridRadarClient:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def _org(self, org_id: int | None) -> int:
        resolved = org_id if org_id is not None else self.config.org_id
        if resolved is None:
            raise ConfigError("org_id is required (argument or GRIDRADAR_ORG_ID)")
        return resolved

    def _request(
        self,
        method: str,
        path: str,
        *,
        org_id: int | None = None,
        json: Any | None = None,
        params: dict[str, Any] | None = None,
        files: dict[str, Any] | None = None,
        data: dict[str, Any] | None = None,
        raw: bool = False,
    ) -> Any:
        resolved_org_id = org_id if org_id is not None else self.config.org_id
        headers = {"X-Org-Id": str(resolved_org_id)} if resolved_org_id is not None else {}
        response = self._client.request(
            method,
            path,
            headers=headers,
            json=json,
            params={key: value for key, value in (params or {}).items() if value is not None},
            files=files,
            data=data,
        )
        if response.status_code >= 400:
            payload: Any | None
            try:
                payload = response.json()
            except ValueError:
                payload = response.text
            message = payload.get("detail") if isinstance(payload, dict) else str(payload)
            raise GridRadarApiError(response.status_code, str(message), payload)
        if raw:
            return response.content
        if response.status_code == 204 or not response.content:
            return None
        return response.json()

    # Organizations

    def list_orgs(self) -> list[dict[str, Any]]:
        """List the organizations the key's user belongs to (also a key check)."""
        return self._request("GET", "/orgs")

    # Catasto

    def list_province(self) -> list[dict[str, Any]]:
        """List Italian provinces in the cadastral catalog."""
        return self._request("GET", "/catasto/catalog/province")

    def list_comuni(self, sigla_provincia: str) -> list[dict[str, Any]]:
        """List the comuni of a province (e.g. ``"TO"``)."""
        return self._request("GET", f"/catasto/catalog/province/{sigla_provincia}/comuni")

    def list_fogli(self, codice_catastale: str) -> list[dict[str, Any]]:
        """List the fogli of a comune by Belfiore code (e.g. ``"L219"``)."""
        return self._request("GET", f"/catasto/catalog/comuni/{codice_catastale}/fogli")

    def get_comune(self, codice_catastale: str) -> dict[str, Any]:
        """Return a comune's details by Belfiore code."""
        return self._request("GET", f"/catasto/comuni/{codice_catastale}")

    def search_particella(
        self,
        comune: str,
        foglio: str,
        particella: str,
        sezione: str | None = None,
    ) -> dict[str, Any]:
        """Find one cadastral parcel by comune, foglio and particella."""
        return self._request(
            "GET",
            "/catasto/ricerca",
            params={
                "comune": comune,
                "foglio": foglio,
                "particella": particella,
                "sezione": sezione,
            },
        )

    def search_particella_at_point(self, lon: float, lat: float) -> dict[str, Any]:
        """Find the cadastral parcel containing a WGS84 point."""
        return self._request("GET", "/catasto/ricerca/punto", params={"lon": lon, "lat": lat})

    def search_particelle_batch(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Look up several parcels at once. Payload matches ``BatchRicercaRequest``."""
        return self._request("POST", "/catasto/ricerca/batch", json=payload)

    def get_inspire_parcel(self, inspire_id: str) -> dict[str, Any]:
        """Return a parcel by INSPIRE identifier."""
        return self._request("GET", "/catasto/inspire", params={"id": inspire_id})

    # E-Distribuzione

    def list_edist_periods(self) -> list[dict[str, Any]]:
        """List the available E-Distribuzione data periods."""
        return self._request("GET", "/edist/catalog/periodi")

    def get_edist_saturation(
        self,
        sigla: str,
        periodo: str | None = None,
        include_inversion: bool | None = None,
    ) -> dict[str, Any]:
        """Return grid saturation for a province."""
        return self._request(
            "GET",
            f"/edist/province/{sigla}/saturazione",
            params={"periodo": periodo, "include_inversion": include_inversion},
        )

    def get_edist_positions(self, sigla: str, periodo: str | None = None) -> dict[str, Any]:
        """Return primary substation positions for a province."""
        return self._request(
            "GET",
            f"/edist/province/{sigla}/posizioni",
            params={"periodo": periodo},
        )

    # GIS catalog and proxy

    def get_catalog_version(self) -> dict[str, Any]:
        """Return the GIS layer catalog version."""
        return self._request("GET", "/gis/catalog/version")

    def get_catalog(self) -> dict[str, Any]:
        """Return the GIS layer catalog visible to the key."""
        return self._request("GET", "/gis/catalog")

    def resolve_catalog(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Resolve catalog layers to connection descriptors (WMS/WFS/etc.)."""
        return self._request("POST", "/gis/catalog/resolve", json=payload)

    def proxy_get(self, path: str, params: dict[str, Any] | None = None) -> bytes:
        """Fetch a GIS resource through the authenticated proxy; returns raw bytes."""
        return self._request("GET", f"/proxy/{path.lstrip('/')}", params=params, raw=True)

    # Measurements

    def list_measurements(self, org_id: int | None = None) -> list[dict[str, Any]]:
        """List saved measurements of an organization."""
        org = self._org(org_id)
        return self._request("GET", f"/orgs/{org}/measurements", org_id=org)

    def get_measurement(self, measurement_id: int, org_id: int | None = None) -> dict[str, Any]:
        """Return one measurement."""
        org = self._org(org_id)
        return self._request("GET", f"/orgs/{org}/measurements/{measurement_id}", org_id=org)

    def create_measurement(
        self, payload: dict[str, Any], org_id: int | None = None
    ) -> dict[str, Any]:
        """Create a measurement. Payload matches ``MeasurementCreateRequest``."""
        org = self._org(org_id)
        return self._request("POST", f"/orgs/{org}/measurements", org_id=org, json=payload)

    def update_measurement(
        self, measurement_id: int, payload: dict[str, Any], org_id: int | None = None
    ) -> dict[str, Any]:
        """Update a measurement. Payload matches ``MeasurementUpdateRequest``."""
        org = self._org(org_id)
        return self._request(
            "PATCH", f"/orgs/{org}/measurements/{measurement_id}", org_id=org, json=payload
        )

    def delete_measurement(self, measurement_id: int, org_id: int | None = None) -> None:
        """Delete a measurement."""
        org = self._org(org_id)
        self._request("DELETE", f"/orgs/{org}/measurements/{measurement_id}", org_id=org)

    # Slope analysis

    def analyze_slope(self, payload: dict[str, Any], org_id: int | None = None) -> dict[str, Any]:
        """Run slope statistics over a polygon. Payload matches ``SlopeAnalysisRequest``."""
        org = self._org(org_id)
        return self._request("POST", f"/orgs/{org}/analyses/slope", org_id=org, json=payload)

    def slope_raster(self, payload: dict[str, Any], org_id: int | None = None) -> bytes:
        """Render the slope raster for a polygon; returns PNG bytes."""
        org = self._org(org_id)
        return self._request(
            "POST", f"/orgs/{org}/analyses/slope/raster", org_id=org, json=payload, raw=True
        )

    # Map drawings

    def get_drawings(self, org_id: int | None = None) -> dict[str, Any]:
        """Return the drawing collections and traces visible in an organization."""
        org = self._org(org_id)
        return self._request("GET", f"/orgs/{org}/map-drawings", org_id=org)

    def buffer_geometry(self, payload: dict[str, Any], org_id: int | None = None) -> dict[str, Any]:
        """Buffer a geometry. Payload matches ``BufferGeometryRequest``."""
        org = self._org(org_id)
        return self._request("POST", f"/orgs/{org}/map-drawings/buffer", org_id=org, json=payload)

    def create_drawing_collection(
        self, payload: dict[str, Any], org_id: int | None = None
    ) -> dict[str, Any]:
        """Create a drawing collection."""
        org = self._org(org_id)
        return self._request(
            "POST", f"/orgs/{org}/map-drawings/collections", org_id=org, json=payload
        )

    def update_drawing_collection(
        self, collection_id: int, payload: dict[str, Any], org_id: int | None = None
    ) -> dict[str, Any]:
        """Update a drawing collection."""
        org = self._org(org_id)
        return self._request(
            "PATCH",
            f"/orgs/{org}/map-drawings/collections/{collection_id}",
            org_id=org,
            json=payload,
        )

    def delete_drawing_collection(self, collection_id: int, org_id: int | None = None) -> None:
        """Delete a drawing collection and its traces."""
        org = self._org(org_id)
        self._request("DELETE", f"/orgs/{org}/map-drawings/collections/{collection_id}", org_id=org)

    def create_drawing_trace(
        self, collection_id: int, payload: dict[str, Any], org_id: int | None = None
    ) -> dict[str, Any]:
        """Add a trace to a drawing collection."""
        org = self._org(org_id)
        return self._request(
            "POST",
            f"/orgs/{org}/map-drawings/collections/{collection_id}/traces",
            org_id=org,
            json=payload,
        )

    def update_drawing_trace(
        self, trace_id: int, payload: dict[str, Any], org_id: int | None = None
    ) -> dict[str, Any]:
        """Update a drawing trace."""
        org = self._org(org_id)
        return self._request(
            "PATCH", f"/orgs/{org}/map-drawings/traces/{trace_id}", org_id=org, json=payload
        )

    def delete_drawing_trace(self, trace_id: int, org_id: int | None = None) -> None:
        """Delete a drawing trace."""
        org = self._org(org_id)
        self._request("DELETE", f"/orgs/{org}/map-drawings/traces/{trace_id}", org_id=org)

    def export_drawing_collection_kmz(self, collection_id: int, org_id: int | None = None) -> bytes:
        """Export a drawing collection as KMZ bytes."""
        org = self._org(org_id)
        return self._request(
            "GET",
            f"/orgs/{org}/map-drawings/collections/{collection_id}/export.kmz",
            org_id=org,
            raw=True,
        )

    def import_drawing_collection_kmz(
        self, collection_id: int, file_path: str | Path, org_id: int | None = None
    ) -> dict[str, Any]:
        """Import a KML/KMZ file into a drawing collection."""
        org = self._org(org_id)
        path = Path(file_path)
        with path.open("rb") as handle:
            return self._request(
                "POST",
                f"/orgs/{org}/map-drawings/collections/{collection_id}/import",
                org_id=org,
                files={"file": (path.name, handle)},
            )

    # Map assets

    def list_assets(self, org_id: int | None = None) -> list[dict[str, Any]]:
        """List uploaded map assets of an organization."""
        org = self._org(org_id)
        return self._request("GET", f"/orgs/{org}/assets", org_id=org)

    def get_asset(self, asset_id: int, org_id: int | None = None) -> dict[str, Any]:
        """Return one map asset."""
        org = self._org(org_id)
        return self._request("GET", f"/orgs/{org}/assets/{asset_id}", org_id=org)

    def download_asset(self, asset_id: int, org_id: int | None = None) -> bytes:
        """Download the original uploaded asset file."""
        org = self._org(org_id)
        return self._request("GET", f"/orgs/{org}/assets/{asset_id}/download", org_id=org, raw=True)

    def upload_asset(
        self, file_path: str | Path, name: str | None = None, org_id: int | None = None
    ) -> dict[str, Any]:
        """Upload a GeoJSON, KML or KMZ map asset."""
        org = self._org(org_id)
        path = Path(file_path)
        with path.open("rb") as handle:
            return self._request(
                "POST",
                f"/orgs/{org}/assets",
                org_id=org,
                files={"file": (path.name, handle)},
                data={"name": name} if name else None,
            )

    def delete_asset(self, asset_id: int, org_id: int | None = None) -> None:
        """Delete a map asset."""
        org = self._org(org_id)
        self._request("DELETE", f"/orgs/{org}/assets/{asset_id}", org_id=org)
