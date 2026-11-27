# gridradar-api

> Questo repository è un **mirror in sola lettura** del percorso `gridradar_api/`
> nel monorepo GridRadar. Pull request e issue aperte qui non vengono lette: per
> segnalazioni scrivi al supporto GridRadar (contact@deltatribe.it).
>
> La documentazione canonica del client (guida SDK, tabelle metodo → HTTP, MCP)
> è sul prodotto: **https://api.gridradar.it/public/docs** (sezione
> *SDK Python*). Questo README è la copia pacchetto per PyPI/GitHub, generata
> dal mirror.

Client Python ufficiale e server MCP per l'API pubblica di GridRadar.

| Risorsa | URL |
|---------|-----|
| **Documentazione SDK e API** | https://api.gridradar.it/public/docs |
| Schema OpenAPI | https://api.gridradar.it/public/openapi.json |
| PyPI | https://pypi.org/project/gridradar-api/ |

## Installazione

```bash
pip install gridradar-api
```

Python 3.11+. Chiave API da **Amministrazione → Chiavi API** (prefisso `gispv_`).

| Variabile | Obbligatoria | Descrizione |
|-----------|--------------|-------------|
| `GRIDRADAR_API_KEY` | sì | Chiave personale `gispv_…` |
| `GRIDRADAR_ORG_ID` | no | Organizzazione predefinita (`X-Org-Id`) |
| `GRIDRADAR_API_URL` | no | Default `https://api.gridradar.it` |

## Esempio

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
```

`list_catalog_layers` espone solo metadati (`id`, descrizione, geoportale
`source_url`): mai URL WMS/ArcGIS. I gruppi del catalogo possono essere annidati
a più livelli e le fonti raccolte in cartelle: ogni riga ha `path`, i nomi dalla
cartella esterna al gruppo che contiene il layer. `get_catalog(nested=True)`
restituisce l'albero completo. Guida completa dei metodi:
https://api.gridradar.it/public/docs

## Server MCP

```json
{
  "mcpServers": {
    "gridradar": {
      "command": "gridradar-mcp",
      "env": {
        "GRIDRADAR_API_KEY": "gispv_…",
        "GRIDRADAR_ORG_ID": "1"
      }
    }
  }
}
```

Dettagli e elenco strumenti: https://api.gridradar.it/public/docs

## Sviluppo

Le modifiche si fanno nel monorepo GridRadar sotto `gridradar_api/`, poi il
mirror le riceve automaticamente. Qui:

```bash
uv sync --extra dev && uv run pytest
```

Release: tag `vX.Y.Z` allineato a `pyproject.toml` → PyPI.

## Licenza

MIT. Vedi `LICENSE`.
