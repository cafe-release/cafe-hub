"""Command line interface for cafe-hub."""

from __future__ import annotations

import argparse
from pathlib import Path

from .catalog import load_catalog
from .server import create_flask_app
from .viewer import ViewerManager


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cafe-hub", description="Lightweight single-port hub for cellxgene datasets")
    subparsers = parser.add_subparsers(dest="command", required=True)

    serve = subparsers.add_parser("serve", help="Start the cafe-hub HTTP service")
    serve.add_argument("--data", default=None, help="Directory containing .h5ad files")
    serve.add_argument("--catalog", default=None, help="CSV or JSON dataset catalog")
    serve.add_argument("--host", default="127.0.0.1", help="Host interface to bind")
    serve.add_argument("--port", type=int, default=5005, help="Hub port")
    serve.add_argument("--viewer-port-start", type=int, default=10000, help="First internal cellxgene port")
    serve.add_argument("--expire-seconds", type=int, default=3600, help="Idle viewer timeout in seconds")
    serve.add_argument("--viewer-ready-timeout", type=float, default=30, help="Seconds to wait for cellxgene API readiness")
    serve.add_argument("--cellxgene", default="cellxgene", help="cellxgene executable")
    return parser


def default_catalog_path() -> str | None:
    catalog = Path.cwd() / "dataset.csv"
    return str(catalog) if catalog.is_file() else None


def create_application(args: argparse.Namespace):
    catalog_path = args.catalog or default_catalog_path()
    if not args.data and not catalog_path:
        raise SystemExit("Provide --data, --catalog, or run from a directory containing dataset.csv.")
    datasets = load_catalog(args.data, catalog_path)
    viewer = ViewerManager(
        cellxgene_cmd=args.cellxgene,
        start_port=args.viewer_port_start,
        expire_seconds=args.expire_seconds,
        ready_timeout=args.viewer_ready_timeout,
    )
    return create_flask_app(datasets, viewer)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "serve":
        app = create_application(args)
        print(f"cafe-hub serving {len(app.datasets)} datasets at http://{args.host}:{args.port}")  # type: ignore[attr-defined]
        app.run(host=args.host, port=args.port, debug=False, use_reloader=False)
        return 0
    parser.error(f"Unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
