# gridradar-api

> Questo repository è un mirror in sola lettura, generato automaticamente. Pull request e issue aperte qui non vengono lette: per segnalazioni scrivi al supporto GridRadar (contact@deltatribe.it).

Client Python e server MCP per l'API pubblica di GridRadar.

La documentazione delle chiamate disponibili è su
`https://api.gridradar.it/public/docs` (schema OpenAPI:
`https://api.gridradar.it/public/openapi.json`).

## Chiave API

Crea una chiave personale in **Amministrazione → Chiavi API** (la funzione deve
essere attiva per la tua organizzazione). La chiave inizia con `gispv_` e viene
mostrata una sola volta.

| Variabile | Obbligatoria | Descrizione |
|-----------|--------------|-------------|
| `GRIDRADAR_API_KEY` | sì | Chiave personale `gispv_…` |
| `GRIDRADAR_ORG_ID` | no | Organizzazione predefinita per le chiamate `/orgs/{org_id}/…` e le visure (inviata anche come `X-Org-Id`) |
| `GRIDRADAR_API_URL` | no | Default `https://api.gridradar.it` |

## Client Python

```python
from gridradar_api import GridRadarClient

with GridRadarClient() as client:
    print(client.list_orgs())
    layers = client.list_catalog_layers()
    client.create_layer_selection(
        {
            "name": "Example selection",
            "scope": "personal",
            "layer_ids": [layers[0]["id"]],
        }
    )
    job = client.search_visura(
        {
            "province": "EXAMPLE",
            "municipality": "Example Town",
            "tipo_catasto": "F",
            "sheet": "1",
            "parcel": "2",
        }
    )
```

`list_catalog_layers` returns metadata only (`id`, `name`, `description`,
`source_url` for the reference geoportal, source name). It never returns
WMS/ArcGIS service URLs.

## Server MCP

Dopo `pip install gridradar-api`, aggiungi al client MCP:

```json
{
  "mcpServers": {
    "gridradar": {
      "command": "gridradar-mcp",
      "env": { "GRIDRADAR_API_KEY": "gispv_…", "GRIDRADAR_ORG_ID": "1" }
    }
  }
}
```

Il server espone solo le chiamate dell'API pubblica: organizzazioni e membri,
catalogo layer (metadati), selezioni layer, disegni e asset della mappa,
visure catastali.

## Sviluppo

```bash
uv sync --extra dev && uv run pytest
```

Ogni metodo di `client.py` deve corrispondere a un'operazione pubblicata in
`https://api.gridradar.it/public/openapi.json`.

Le release partono dai tag `vX.Y.Z` (la versione deve coincidere con
`pyproject.toml`) e vengono pubblicate su PyPI.

## Licenza

MIT. Vedi `LICENSE`.
