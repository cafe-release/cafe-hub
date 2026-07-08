"""Dataset catalog loading for cafe-hub."""

from __future__ import annotations

import csv
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable


ShapeReader = Callable[[Path], tuple[int, int] | None]


@dataclass(frozen=True)
class Dataset:
    id: str
    name: str
    file_path: str
    category: str = "Datasets"
    description: str = ""
    cell_num: int | None = None
    gene_num: int | None = None
    preview_path: str | None = None
    viewer: str = "cellxgene"


def load_catalog(data_dir: str | None, catalog_path: str | None, shape_reader: ShapeReader | None = None) -> list[Dataset]:
    """Load datasets from a directory scan, a catalog file, or both."""
    datasets: dict[str, Dataset] = {}
    reader = shape_reader if shape_reader is not None else _read_h5ad_shape
    if data_dir:
        for dataset in _scan_data_dir(Path(data_dir), reader):
            datasets[dataset.id] = dataset

    if catalog_path:
        for dataset in _load_catalog_file(Path(catalog_path)):
            datasets[dataset.id] = dataset

    return sorted(datasets.values(), key=lambda dataset: (dataset.category.lower(), dataset.name.lower()))


def dataset_to_dict(dataset: Dataset, status: str = "stopped") -> dict[str, Any]:
    """Serialize a dataset for API responses."""
    return {
        "id": dataset.id,
        "name": dataset.name,
        "category": dataset.category,
        "description": dataset.description,
        "file_path": dataset.file_path,
        "cell_num": dataset.cell_num,
        "gene_num": dataset.gene_num,
        "preview_path": dataset.preview_path,
        "preview_url": f"/api/datasets/{dataset.id}/preview" if dataset.preview_path else None,
        "viewer": dataset.viewer,
        "status": status,
    }


def _scan_data_dir(data_dir: Path, shape_reader: ShapeReader) -> list[Dataset]:
    if not data_dir.exists():
        raise FileNotFoundError(f"Data directory does not exist: {data_dir}")
    if not data_dir.is_dir():
        raise NotADirectoryError(f"Data path is not a directory: {data_dir}")

    datasets = []
    for path in sorted(data_dir.rglob("*.h5ad")):
        name = path.stem
        shape = shape_reader(path)
        cell_num, gene_num = shape if shape else (None, None)
        datasets.append(
            Dataset(
                id=_slugify(name),
                name=name,
                file_path=str(path.resolve()),
                cell_num=cell_num,
                gene_num=gene_num,
            )
        )
    return datasets


def _load_catalog_file(catalog_path: Path) -> list[Dataset]:
    if not catalog_path.exists():
        raise FileNotFoundError(f"Catalog file does not exist: {catalog_path}")

    suffix = catalog_path.suffix.lower()
    if suffix == ".csv":
        with catalog_path.open(newline="", encoding="utf-8") as handle:
            return [_dataset_from_mapping(row, catalog_path.parent) for row in csv.DictReader(handle)]
    if suffix == ".json":
        records = json.loads(catalog_path.read_text(encoding="utf-8"))
        if not isinstance(records, list):
            raise ValueError("JSON catalog must contain a list of dataset objects")
        return [_dataset_from_mapping(record, catalog_path.parent) for record in records]

    raise ValueError(f"Unsupported catalog format: {catalog_path.suffix}")


def _dataset_from_mapping(record: dict[str, Any], base_dir: Path) -> Dataset:
    file_path = _required_text(record, "file_path")
    resolved_file = _resolve_path(file_path, base_dir)
    name = _text(record.get("name")) or resolved_file.stem
    dataset_id = _text(record.get("id")) or _slugify(name)
    preview = _text(record.get("preview_path"))

    return Dataset(
        id=dataset_id,
        name=name,
        file_path=str(resolved_file),
        category=_text(record.get("category")) or "Datasets",
        description=_text(record.get("description")),
        cell_num=_optional_int(record.get("cell_num")),
        gene_num=_optional_int(record.get("gene_num")),
        preview_path=str(_resolve_path(preview, base_dir)) if preview else None,
        viewer=_text(record.get("viewer")) or "cellxgene",
    )


def _resolve_path(value: str, base_dir: Path) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = base_dir / path
    return path.resolve()


def _required_text(record: dict[str, Any], key: str) -> str:
    value = _text(record.get(key))
    if not value:
        raise ValueError(f"Dataset record is missing required field: {key}")
    return value


def _text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _optional_int(value: Any) -> int | None:
    text = _text(value)
    if not text:
        return None
    return int(float(text))


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return slug or "dataset"


def _read_h5ad_shape(path: Path) -> tuple[int, int] | None:
    """Return AnnData shape when anndata is installed and the file is readable."""
    try:
        import anndata  # type: ignore
    except Exception:
        return None

    try:
        adata = anndata.read_h5ad(path, backed="r")
        try:
            return int(adata.n_obs), int(adata.n_vars)
        finally:
            file_handle = getattr(adata, "file", None)
            close = getattr(file_handle, "close", None)
            if callable(close):
                close()
    except Exception:
        return None
