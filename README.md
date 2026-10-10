# gridradar-api

> Questo repository è un mirror in sola lettura, generato automaticamente. Pull
> request e issue aperte qui non vengono lette: per segnalazioni scrivi al
> supporto GridRadar (contact@deltatribe.it).

Client Python ufficiale e server MCP per l'**API pubblica** di GridRadar.

| Risorsa | URL |
|---------|-----|
| Documentazione OpenAPI (Scalar) | https://api.gridradar.it/public/docs |
| Schema OpenAPI | https://api.gridradar.it/public/openapi.json |
| PyPI | https://pypi.org/project/gridradar-api/ |
| Questo repository | https://github.com/delta-tribe/gridradar-api |

Ogni metodo di `GridRadarClient` corrisponde a un'operazione in
`/public/openapi.json`. I dettagli dei body (campi, enum, esempi) stanno nello
schema OpenAPI; questa guida spiega installazione, autenticazione e la mappa
metodo → API.

## Installazione

```bash
pip install gridradar-api
```

Richiede Python 3.11+.

## Autenticazione

1. In GridRadar apri **Amministrazione → Chiavi API** (la funzione deve essere
   attiva per la tua organizzazione).
2. Crea una chiave personale: inizia con `gispv_` e viene mostrata **una sola
   volta**.
3. Configura le variabili d'ambiente:

| Variabile | Obbligatoria | Descrizione |
|-----------|--------------|-------------|
| `GRIDRADAR_API_KEY` | sì | Chiave personale `gispv_…` |
| `GRIDRADAR_ORG_ID` | no | Organizzazione predefinita (path `/orgs/{id}/…` e header `X-Org-Id`) |
| `GRIDRADAR_API_URL` | no | Default `https://api.gridradar.it` |

In alternativa puoi costruire un `GridRadarConfig` e passarlo al client:

```python
from gridradar_api import GridRadarClient, GridRadarConfig

config = GridRadarConfig(
    api_key="gispv_…",
    api_url="https://api.gridradar.it",
    org_id=1,
)
with GridRadarClient(config) as client:
    print(client.list_orgs())
```

### Organizzazione attiva

Quasi tutte le chiamate sono scoped a un'organizzazione. Puoi:

- impostare `GRIDRADAR_ORG_ID`, oppure
- passare `org_id=…` al singolo metodo, oppure
- chiamare `list_orgs()` e riusare gli `id` restituiti.

Senza org, i metodi scoped sollevano `ConfigError` prima di fare la richiesta.

## Avvio rapido

```python
from gridradar_api import GridRadarClient

with GridRadarClient() as client:
    orgs = client.list_orgs()
    print(orgs)

    # Catalogo: solo metadati (niente URL WMS/ArcGIS)
    layers = client.list_catalog_layers()
    matches = [
        layer
        for layer in layers
        if layer.get("description")
        and "example" in layer["description"].lower()
    ]
    if matches:
        client.create_layer_selection(
            {
                "name": "Example selection",
                "scope": "personal",
                "layer_ids": [matches[0]["id"]],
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
    print(job)
```

## Errori

| Eccezione | Quando |
|-----------|--------|
| `ConfigError` | Manca `GRIDRADAR_API_KEY`, oppure manca `org_id` su un metodo scoped |
| `GridRadarApiError` | L'API ha risposto con status ≥ 400 (`status_code`, `payload`, messaggio) |

```python
from gridradar_api import GridRadarApiError, GridRadarClient

with GridRadarClient() as client:
    try:
        client.get_org()
    except GridRadarApiError as exc:
        print(exc.status_code, exc.payload)
```

## Riferimento metodi

Salvo diversa indicazione, i metodi accettano `org_id: int | None = None`
(fallback a `GRIDRADAR_ORG_ID`) e restituiscono `dict` / `list` JSON oppure
`None` su DELETE 204. I payload sono gli stessi body dell'OpenAPI pubblica.

### Organizzazioni

| Metodo | HTTP |
|--------|------|
| `list_orgs()` | `GET /orgs` |
| `get_org(org_id=None)` | `GET /orgs/{org_id}` |
| `update_org(payload, org_id=None)` | `PATCH /orgs/{org_id}` |
| `list_members(org_id=None)` | `GET /orgs/{org_id}/members` |
| `add_member(payload, org_id=None)` | `POST /orgs/{org_id}/members` |
| `update_member(member_id, payload, org_id=None)` | `PATCH /orgs/{org_id}/members/{member_id}` |
| `remove_member(member_id, org_id=None)` | `DELETE /orgs/{org_id}/members/{member_id}` |
| `list_invitations(org_id=None)` | `GET /orgs/{org_id}/invitations` |
| `resend_invitation(invitation_id, org_id=None)` | `POST …/invitations/{id}/resend` |
| `get_subscription(org_id=None)` | `GET /orgs/{org_id}/subscription` |

### Catalogo layer (solo metadati)

Niente URL di servizio WMS/ArcGIS: solo id, nomi, descrizioni e pagina del
geoportale di riferimento (`source_url`) quando nota.

| Metodo | HTTP / note |
|--------|-------------|
| `get_catalog()` | `GET /gis/catalog` — albero fonti → sottogruppi → layer |
| `get_catalog_version()` | `GET /gis/catalog/version` |
| `list_catalog_layers()` | Helper locale: appiattisce `get_catalog()` in una lista di dict |

Campi tipici di ogni riga di `list_catalog_layers()`:

- `id`, `name`, `description`
- `source_url` — pagina del geoportale (non l'endpoint GIS)
- `source_id`, `source_name`
- `subgroup_id`, `subgroup_name` (se il layer è in un sottogruppo)
- `enabled`

`POST /gis/catalog/resolve` **non** è esposto dal client pubblico.

### Selezioni layer

Preset di `layer_id` (personali o di organizzazione), gli stessi della mappa
web e del plugin QGIS.

| Metodo | HTTP |
|--------|------|
| `list_layer_selections(org_id=None)` | `GET /orgs/{org_id}/layer-selections` |
| `create_layer_selection(payload, org_id=None)` | `POST /orgs/{org_id}/layer-selections` |
| `update_layer_selection(selection_id, payload, org_id=None)` | `PATCH …/layer-selections/{id}` |
| `delete_layer_selection(selection_id, org_id=None)` | `DELETE …/layer-selections/{id}` |

Esempio di payload per `create_layer_selection`:

```python
{
    "name": "Example selection",
    "scope": "personal",  # oppure "organization" (serve admin/owner)
    "layer_ids": ["example_layer_a", "example_layer_b"],
    "description": "Optional note",
    "layer_opacities": {"example_layer_a": 0.7},  # opzionale
}
```

Flusso tipico (anche per MCP): `list_catalog_layers()` → filtra per descrizione /
geoportale → `create_layer_selection(...)`.

### Disegni

| Metodo | HTTP |
|--------|------|
| `get_drawings(org_id=None)` | `GET /orgs/{org_id}/map-drawings` |
| `buffer_geometry(payload, org_id=None)` | `POST …/map-drawings/buffer` |
| `create_drawing_collection(payload, org_id=None)` | `POST …/collections` |
| `update_drawing_collection(collection_id, payload, org_id=None)` | `PATCH …/collections/{id}` |
| `delete_drawing_collection(collection_id, org_id=None)` | `DELETE …/collections/{id}` |
| `create_drawing_trace(collection_id, payload, org_id=None)` | `POST …/collections/{id}/traces` |
| `update_drawing_trace(trace_id, payload, org_id=None)` | `PATCH …/traces/{id}` |
| `delete_drawing_trace(trace_id, org_id=None)` | `DELETE …/traces/{id}` |
| `export_drawing_collection_kmz(collection_id, org_id=None)` | `GET …/export.kmz` → `bytes` |
| `import_drawing_collection_kmz(collection_id, file_path, org_id=None)` | `POST …/import` |

### Asset

| Metodo | HTTP |
|--------|------|
| `list_assets(org_id=None)` | `GET /orgs/{org_id}/assets` |
| `get_asset(asset_id, org_id=None)` | `GET /orgs/{org_id}/assets/{id}` |
| `download_asset(asset_id, org_id=None)` | `GET …/download` → `bytes` |
| `upload_asset(file_path, name=None, org_id=None)` | `POST /orgs/{org_id}/assets` |
| `delete_asset(asset_id, org_id=None)` | `DELETE …/assets/{id}` |

Formati accettati in upload: GeoJSON, KML, KMZ.

### Visure catastali (SISTER)

Richiedono crediti visura e header org (`GRIDRADAR_ORG_ID` o `org_id=`).

| Metodo | HTTP |
|--------|------|
| `search_visura(payload, org_id=None)` | `POST /sister/cadastral/search` |
| `search_visura_by_subject(payload, org_id=None)` | `POST /sister/cadastral/subject-search` |
| `get_visura_quota(org_id=None)` | `GET /sister/quota` |
| `list_visura_jobs(org_id=None)` | `GET /sister/jobs` |
| `get_visura_job(job_id, org_id=None)` | `GET /sister/jobs/{job_id}` |
| `download_visura_pdf(job_id, org_id=None)` | `GET …/pdf` → `bytes` |

Dopo un enqueue `202`, fai polling su `get_visura_job` finché lo stato non è
completato, poi `download_visura_pdf` se serve il PDF.

## Server MCP

Dopo `pip install gridradar-api` è disponibile il comando `gridradar-mcp`
(stdio), con gli stessi ambiti del client.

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

Strumenti utili per costruire selezioni da una richiesta in linguaggio naturale:
`list_catalog_layers`, `list_layer_selections`, `create_layer_selection`,
`update_layer_selection`, `delete_layer_selection`.

## Cosa non è in questo client

- Proxy GIS e `POST /gis/catalog/resolve` (URL WMS/ArcGIS)
- Catasto geometrico, e-distribuzione, misure, analisi pendenze
- Endpoint admin / ops / webhook

Quelli restano sull'app web o sul plugin QGIS con sessione utente. Per il
plugin: [plugins.qgis.org — GridRadar](https://plugins.qgis.org/plugins/gridradar_qgis_plugin/).

## Sviluppo (mirror)

```bash
uv sync --extra dev && uv run pytest
```

Le release partono dai tag `vX.Y.Z` (la versione deve coincidere con
`pyproject.toml`) e vengono pubblicate su PyPI.

## Licenza

MIT. Vedi `LICENSE`.
