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

    def get_org(self, org_id: int | None = None) -> dict[str, Any]:
        """Return one organization the key can access."""
        org = self._org(org_id)
        return self._request("GET", f"/orgs/{org}", org_id=org)

    def update_org(self, payload: dict[str, Any], org_id: int | None = None) -> dict[str, Any]:
        """Update organization fields the caller is allowed to change."""
        org = self._org(org_id)
        return self._request("PATCH", f"/orgs/{org}", org_id=org, json=payload)

    def list_members(self, org_id: int | None = None) -> list[dict[str, Any]]:
        """List members of an organization."""
        org = self._org(org_id)
        return self._request("GET", f"/orgs/{org}/members", org_id=org)

    def add_member(self, payload: dict[str, Any], org_id: int | None = None) -> dict[str, Any]:
        """Add or invite a member. Payload matches ``AddMemberRequest``."""
        org = self._org(org_id)
        return self._request("POST", f"/orgs/{org}/members", org_id=org, json=payload)

    def update_member(
        self, member_id: int, payload: dict[str, Any], org_id: int | None = None
    ) -> dict[str, Any]:
        """Update a member's role."""
        org = self._org(org_id)
        return self._request(
            "PATCH", f"/orgs/{org}/members/{member_id}", org_id=org, json=payload
        )

    def remove_member(self, member_id: int, org_id: int | None = None) -> None:
        """Remove a member from the organization."""
        org = self._org(org_id)
        self._request("DELETE", f"/orgs/{org}/members/{member_id}", org_id=org)

    def list_invitations(self, org_id: int | None = None) -> list[dict[str, Any]]:
        """List pending member invitations (tokens are never returned)."""
        org = self._org(org_id)
        return self._request("GET", f"/orgs/{org}/invitations", org_id=org)

    def resend_invitation(self, invitation_id: int, org_id: int | None = None) -> dict[str, Any]:
        """Resend a pending invitation email."""
        org = self._org(org_id)
        return self._request(
            "POST",
            f"/orgs/{org}/invitations/{invitation_id}/resend",
            org_id=org,
        )

    def get_subscription(self, org_id: int | None = None) -> dict[str, Any]:
        """Return the organization's subscription summary."""
        org = self._org(org_id)
        return self._request("GET", f"/orgs/{org}/subscription", org_id=org)

    # Layer catalog (metadata only — no WMS/ArcGIS connection URLs)

    def get_catalog(self, nested: bool = False) -> dict[str, Any]:
        """Return the layer catalog tree (ids, names, descriptions, geoportal pages).

        Each source has ``path``, the folders that hold it (outermost first). With
        ``nested=True`` subgroups keep their own ``subgroups`` at any depth; otherwise
        deeper groups come back as first-level subgroups named after their full path.
        """
        return self._request(
            "GET", "/gis/catalog", params={"nested": "true"} if nested else None
        )

    def get_catalog_version(self) -> dict[str, Any]:
        """Return the current catalog version hash."""
        return self._request("GET", "/gis/catalog/version")

    def list_catalog_layers(self) -> list[dict[str, Any]]:
        """Flatten the catalog to layer rows for search and selection building.

        Each row includes ``id``, ``name``, ``description``, ``source_url``
        (reference geoportal page when known), plus ``source_id`` /
        ``source_name``, the group that holds the layer (``subgroup_id`` /
        ``subgroup_name``, ``None`` for layers directly under the source) and
        ``path``: the names from the outermost folder down to that group.
        No service endpoints.
        """
        catalog = self.get_catalog(nested=True)
        rows: list[dict[str, Any]] = []

        def visit(
            group: dict[str, Any],
            source: dict[str, Any],
            holder: dict[str, Any] | None,
            path: list[str],
        ) -> None:
            for layer in group.get("layers") or []:
                rows.append(
                    {
                        "id": layer.get("id"),
                        "name": layer.get("name"),
                        "description": layer.get("description"),
                        "source_url": layer.get("source_url"),
                        "source_id": source.get("id"),
                        "source_name": source.get("name"),
                        "subgroup_id": holder.get("id") if holder else None,
                        "subgroup_name": holder.get("name") if holder else None,
                        "path": path,
                        "enabled": layer.get("enabled", True),
                    }
                )
            for subgroup in group.get("subgroups") or []:
                visit(subgroup, source, subgroup, [*path, subgroup.get("name")])

        for source in catalog.get("sources") or []:
            folders = [folder.get("name") for folder in source.get("path") or []]
            visit(source, source, None, [*folders, source.get("name")])
        return rows

    # Layer selections (saved collections of layer ids)

    def list_layer_selections(self, org_id: int | None = None) -> dict[str, Any]:
        """List personal and organization layer selections."""
        org = self._org(org_id)
        return self._request("GET", f"/orgs/{org}/layer-selections", org_id=org)

    def create_layer_selection(
        self, payload: dict[str, Any], org_id: int | None = None
    ) -> dict[str, Any]:
        """Create a layer selection. Payload matches ``LayerSelectionCreateRequest``."""
        org = self._org(org_id)
        return self._request(
            "POST", f"/orgs/{org}/layer-selections", org_id=org, json=payload
        )

    def update_layer_selection(
        self, selection_id: int, payload: dict[str, Any], org_id: int | None = None
    ) -> dict[str, Any]:
        """Update a layer selection."""
        org = self._org(org_id)
        return self._request(
            "PATCH",
            f"/orgs/{org}/layer-selections/{selection_id}",
            org_id=org,
            json=payload,
        )

    def delete_layer_selection(self, selection_id: int, org_id: int | None = None) -> None:
        """Delete a layer selection."""
        org = self._org(org_id)
        self._request(
            "DELETE", f"/orgs/{org}/layer-selections/{selection_id}", org_id=org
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

    # Visure (SISTER)

    def search_visura(
        self, payload: dict[str, Any], org_id: int | None = None
    ) -> dict[str, Any]:
        """Enqueue a parcel visura. Payload matches ``SisterParcelSearchRequest``."""
        org = self._org(org_id)
        return self._request("POST", "/sister/cadastral/search", org_id=org, json=payload)

    def search_visura_by_subject(
        self, payload: dict[str, Any], org_id: int | None = None
    ) -> dict[str, Any]:
        """Enqueue a subject (codice fiscale) visura. Payload matches ``SisterSubjectSearchRequest``."""
        org = self._org(org_id)
        return self._request("POST", "/sister/cadastral/subject-search", org_id=org, json=payload)

    def get_visura_quota(self, org_id: int | None = None) -> dict[str, Any]:
        """Return remaining visura credits for the organization."""
        org = self._org(org_id)
        return self._request("GET", "/sister/quota", org_id=org)

    def list_visura_jobs(self, org_id: int | None = None) -> list[dict[str, Any]]:
        """List visura jobs for the organization."""
        org = self._org(org_id)
        return self._request("GET", "/sister/jobs", org_id=org)

    def get_visura_job(self, job_id: str, org_id: int | None = None) -> dict[str, Any]:
        """Return the status (and result when ready) of one visura job."""
        org = self._org(org_id)
        return self._request("GET", f"/sister/jobs/{job_id}", org_id=org)

    def download_visura_pdf(self, job_id: str, org_id: int | None = None) -> bytes:
        """Download the PDF for a completed visura job."""
        org = self._org(org_id)
        return self._request("GET", f"/sister/jobs/{job_id}/pdf", org_id=org, raw=True)
