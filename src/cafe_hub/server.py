"""Flask service layer for cafe-hub."""

from __future__ import annotations

import mimetypes
import re
import urllib.parse
from importlib import resources
from pathlib import Path
from typing import Any

import requests
from flask import Flask, Response, jsonify, request

from .catalog import Dataset, dataset_to_dict
from .viewer import ViewerManager


def create_flask_app(datasets: list[Dataset], viewer: ViewerManager) -> Flask:
    """Create the cafe-hub Flask application."""
    app = Flask(__name__)
    dataset_map = {dataset.id: dataset for dataset in datasets}
    app.datasets = dataset_map  # type: ignore[attr-defined]
    app.viewer = viewer  # type: ignore[attr-defined]

    @app.get("/")
    def index() -> Response:
        return _asset_response("index.html", "text/html; charset=utf-8")

    @app.get("/assets/<path:name>")
    def asset(name: str) -> Response:
        content_types = {
            "styles.css": "text/css; charset=utf-8",
            "app.js": "application/javascript; charset=utf-8",
        }
        if name not in content_types:
            return jsonify({"error": "Not found"}), 404
        return _asset_response(name, content_types[name])

    @app.get("/api/datasets")
    def list_datasets() -> Response:
        return jsonify({"datasets": [_dataset_payload(dataset, viewer) for dataset in dataset_map.values()]})

    @app.get("/api/processes")
    def list_processes() -> Response:
        return jsonify({"processes": viewer.snapshot()})

    @app.get("/api/datasets/<dataset_id>")
    def get_dataset(dataset_id: str) -> Response:
        dataset = dataset_map.get(dataset_id)
        if not dataset:
            return jsonify({"error": "Dataset not found"}), 404
        return jsonify(_dataset_payload(dataset, viewer))

    @app.get("/api/datasets/<dataset_id>/preview")
    def get_preview(dataset_id: str) -> Response:
        dataset = dataset_map.get(dataset_id)
        if not dataset:
            return jsonify({"error": "Dataset not found"}), 404
        if not dataset.preview_path:
            return jsonify({"error": "Preview not configured"}), 404
        path = Path(dataset.preview_path)
        if not path.is_file():
            return jsonify({"error": "Preview not found"}), 404
        return Response(path.read_bytes(), status=200, content_type=mimetypes.guess_type(path.name)[0] or "application/octet-stream")

    @app.post("/api/datasets/<dataset_id>/launch")
    def launch_dataset(dataset_id: str) -> Response:
        dataset = dataset_map.get(dataset_id)
        if not dataset:
            return jsonify({"error": "Dataset not found"}), 404
        try:
            entry = viewer.launch(dataset)
        except Exception as error:
            return jsonify({"error": "Viewer launch failed", "message": str(error)}), 502
        return jsonify({"id": dataset.id, "viewUrl": f"/view/{dataset.id}/", "backendUrl": entry.url, "port": entry.port})

    @app.route("/view/<dataset_id>/", defaults={"tail": ""}, methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    @app.route("/view/<dataset_id>/<path:tail>", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    def proxy_viewer(dataset_id: str, tail: str) -> Response:
        dataset = dataset_map.get(dataset_id)
        if not dataset:
            return jsonify({"error": "Dataset not found"}), 404
        try:
            entry = viewer.get(dataset.id) or viewer.launch(dataset)
            entry.touch()
            return _proxy_to_viewer(entry.url, tail, dataset.id)
        except requests.RequestException as error:
            return jsonify({"error": "Proxy request failed", "message": str(error)}), 502
        except Exception as error:
            return jsonify({"error": "Proxy failed", "message": str(error)}), 502

    return app


def _dataset_payload(dataset: Dataset, viewer: ViewerManager) -> dict[str, Any]:
    return dataset_to_dict(dataset, status=viewer.status(dataset.id))


def _asset_response(name: str, content_type: str) -> Response:
    data = resources.files("cafe_hub").joinpath("assets", name).read_bytes()
    return Response(data, status=200, content_type=content_type)


def _proxy_to_viewer(base_url: str, tail: str, dataset_id: str) -> Response:
    target_path = "/" + tail if tail else "/"
    if request.query_string:
        target_path += "?" + request.query_string.decode("utf-8")
    target_url = base_url.rstrip("/") + target_path
    headers = {
        key: value
        for key, value in request.headers.items()
        if key.lower() not in {"host", "content-length", "connection", "accept-encoding"}
    }
    data = request.get_data() if request.method not in {"GET", "HEAD"} else None
    upstream = requests.request(
        request.method,
        target_url,
        headers=headers,
        data=data,
        timeout=60,
        allow_redirects=False,
    )
    excluded = {"connection", "content-length", "content-encoding", "transfer-encoding"}
    response_headers = []
    for key, value in upstream.headers.items():
        lower_key = key.lower()
        if lower_key in excluded:
            continue
        if lower_key == "location":
            value = _rewrite_cellxgene_location(value, dataset_id, base_url)
        response_headers.append((key, value))
    response_headers.append(("X-CAFE-HUB-BACKEND", base_url))
    body = upstream.content
    content_type = upstream.headers.get("Content-Type", "").split(";", 1)[0].lower()
    if content_type.startswith("text/"):
        body = _rewrite_cellxgene_text_content(body, dataset_id, base_url)
    if content_type == "text/html":
        body = _inject_cellxgene_api_prefix(body, dataset_id)
    return Response(body, status=upstream.status_code, headers=response_headers)


def _rewrite_cellxgene_text_content(content: bytes, dataset_id: str, base_url: str) -> bytes:
    """Rewrite cellxgene absolute/root URLs so browser traffic stays inside cafe-hub."""
    text = content.decode("utf-8", errors="replace")
    gateway_base = f"/view/{urllib.parse.quote(dataset_id)}/"
    normalized_base = base_url.rstrip("/")
    text = text.replace(normalized_base, gateway_base.rstrip("/"))
    text = text.replace(normalized_base.replace("127.0.0.1", "localhost"), gateway_base.rstrip("/"))
    text = text.replace("http://fonts.gstatic.com", "https://fonts.gstatic.com")
    text = re.sub(r'(["\'(=])/(static/)', rf"\1{gateway_base}\2", text)
    return text.encode("utf-8")


def _rewrite_cellxgene_location(location: str, dataset_id: str, base_url: str) -> str:
    gateway_base = f"/view/{urllib.parse.quote(dataset_id)}/"
    normalized_base = base_url.rstrip("/")
    if location.startswith(normalized_base):
        return gateway_base.rstrip("/") + location[len(normalized_base):]
    if location.startswith("/"):
        return gateway_base.rstrip("/") + location
    return location


def _inject_cellxgene_api_prefix(html: bytes, dataset_id: str) -> bytes:
    """Force proxied cellxgene pages to use cafe-hub relative API routes."""
    prefix = f"/view/{urllib.parse.quote(dataset_id)}/api/"
    script = (
        "<script>"
        "window.CELLXGENE = window.CELLXGENE || {};"
        f"window.CELLXGENE.API = {{ prefix: {prefix!r}, version: 'v0.2/' }};"
        "</script>"
    ).encode("utf-8")
    marker = b"</head>"
    if marker in html:
        return html.replace(marker, script + marker, 1)
    return script + html
