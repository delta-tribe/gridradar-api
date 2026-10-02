"""Configuration for the public GridRadar API client."""

from __future__ import annotations

import os
from dataclasses import dataclass

DEFAULT_API_URL = "https://api.gridradar.it"


class ConfigError(RuntimeError):
    """Raised when required configuration is missing or invalid."""


@dataclass(frozen=True)
class GridRadarConfig:
    """API endpoint, personal API key and optional default organization."""

    api_key: str
    api_url: str = DEFAULT_API_URL
    org_id: int | None = None


def load_config(
    *,
    api_key: str | None = None,
    api_url: str | None = None,
    org_id: int | None = None,
) -> GridRadarConfig:
    """Load configuration from arguments, then GRIDRADAR_* environment variables."""
    resolved_api_key = api_key or os.getenv("GRIDRADAR_API_KEY")
    if not resolved_api_key:
        raise ConfigError("Missing GRIDRADAR_API_KEY")

    resolved_org_id = org_id
    if resolved_org_id is None and os.getenv("GRIDRADAR_ORG_ID"):
        try:
            resolved_org_id = int(os.environ["GRIDRADAR_ORG_ID"])
        except ValueError as exc:
            raise ConfigError("GRIDRADAR_ORG_ID must be an integer") from exc

    resolved_api_url = api_url or os.getenv("GRIDRADAR_API_URL") or DEFAULT_API_URL
    return GridRadarConfig(
        api_key=resolved_api_key,
        api_url=resolved_api_url.rstrip("/"),
        org_id=resolved_org_id,
    )
