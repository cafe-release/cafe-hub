# Cafe Hub Design

## Goal

Build `cafe-hub` as a lightweight, pip-installable, single-port dataset hub for local `.h5ad` collections. The first stage replaces the current `scExplorer` deployment shape with a simpler service that lists datasets, shows basic metadata and previews, and launches ordinary `cellxgene` on demand.

## Confirmed Scope

- Stage 1 uses plain `cellxgene` as the only active viewer.
- `cafe-cellxgene` integration is deferred to Stage 2, but the launcher boundary must leave room for it.
- The UI uses server-rendered HTML, CSS, and small vanilla JavaScript served by the Python package.
- No React build chain, nginx, or Flask runtime is required for Stage 1.
- Runtime dependencies are limited to the Python standard library. `anndata` may be used only as an optional metadata enhancement if already installed.

## Architecture

`cafe-hub` is a small Python package with a console script:

```bash
cafe-hub serve --data /path/to/h5ad --port 5005
```

The service has four bounded units:

- Catalog: loads dataset metadata from a CSV/JSON catalog or scans a directory for `.h5ad` files.
- Viewer manager: allocates internal ports, lazily starts `cellxgene launch`, tracks running processes, and expires idle processes.
- HTTP server: serves the dataset page, JSON APIs, preview images, and a single-port proxy route.
- CLI: parses options and starts the HTTP server.

## Data Flow

1. On startup, the catalog scans `--data` and optionally overlays metadata from `--catalog`.
2. The homepage fetches `/api/datasets` and renders grouped dataset rows.
3. Clicking "Open" calls `/api/datasets/{id}/launch`.
4. The process manager starts `cellxgene launch <file> --port <internal_port>` if needed.
5. The browser navigates to `/view/{id}/`, and the hub proxies requests to the internal viewer port.
6. Idle viewers are terminated after `--expire-seconds`, defaulting to 3600 seconds.

## API Surface

- `GET /` returns the server-rendered hub page.
- `GET /api/datasets` returns all dataset metadata and viewer statuses.
- `GET /api/datasets/{id}` returns one dataset.
- `POST /api/datasets/{id}/launch` starts or reuses the viewer and returns `viewUrl`.
- `GET /api/datasets/{id}/preview` returns a preview image if configured.
- `GET /api/processes` returns active viewer process metadata.
- `GET /view/{id}/...` proxies to the active viewer.

## Metadata Model

Dataset fields:

- `id`: stable slug used in URLs.
- `name`: display name.
- `category`: grouping label, default `Datasets`.
- `description`: optional prose.
- `file_path`: absolute path to the `.h5ad`.
- `cell_num`: optional cell count.
- `gene_num`: optional gene count.
- `preview_path`: optional image path.
- `viewer`: `cellxgene` in Stage 1.
- `status`: computed at request time.

CSV catalogs may use the existing `scExplorer` columns so migration stays simple.

## Error Handling

- Missing data directories or catalog files return CLI errors before the server starts.
- Unknown dataset IDs return `404` JSON errors.
- Missing previews return `404`.
- Failed viewer launches return `502` JSON errors with a short message.
- Proxy requests to non-running viewers trigger a lazy launch; if launch fails, the proxy returns `502`.

## Testing

Use standard-library `unittest` so the package remains dependency-light. Tests cover:

- Directory scanning and CSV/JSON catalog loading.
- Stable ID generation and metadata overlay behavior.
- Viewer command construction, status tracking, idle pruning, and termination.
- API JSON responses and basic HTML serving.

Real `cellxgene` processes are not launched in unit tests; subprocess creation is faked.
