import json
import tempfile
import unittest
from pathlib import Path

from cafe_hub.catalog import dataset_to_dict, load_catalog


class CatalogTests(unittest.TestCase):
    def test_scan_data_dir_creates_dataset_records_for_h5ad_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Pancreas Day 15.h5ad").write_bytes(b"not real anndata")
            (root / "notes.txt").write_text("ignore me")

            datasets = load_catalog(data_dir=str(root), catalog_path=None)

        self.assertEqual(len(datasets), 1)
        self.assertEqual(datasets[0].id, "pancreas-day-15")
        self.assertEqual(datasets[0].name, "Pancreas Day 15")
        self.assertEqual(datasets[0].category, "Datasets")
        self.assertEqual(datasets[0].viewer, "cellxgene")

    def test_scan_data_dir_can_probe_h5ad_shape_when_reader_is_available(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data_path = root / "sample.h5ad"
            data_path.write_bytes(b"not real anndata")

            datasets = load_catalog(data_dir=str(root), catalog_path=None, shape_reader=lambda path: (12, 34))

        self.assertEqual(datasets[0].cell_num, 12)
        self.assertEqual(datasets[0].gene_num, 34)

    def test_csv_catalog_accepts_scexplorer_columns(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data_path = root / "bone.h5ad"
            preview_path = root / "bone.png"
            data_path.write_bytes(b"data")
            preview_path.write_bytes(b"png")
            catalog = root / "dataset.csv"
            catalog.write_text(
                "name,id,cell_num,gene_num,description,file_path,preview_path,category,port\n"
                f"BoneMarrow,102,5780,27876,Mouse bone,{data_path},{preview_path},public,10002\n"
            )

            datasets = load_catalog(data_dir=None, catalog_path=str(catalog))

        self.assertEqual(len(datasets), 1)
        dataset = datasets[0]
        self.assertEqual(dataset.id, "102")
        self.assertEqual(dataset.name, "BoneMarrow")
        self.assertEqual(dataset.cell_num, 5780)
        self.assertEqual(dataset.gene_num, 27876)
        self.assertEqual(dataset.description, "Mouse bone")
        self.assertEqual(dataset.preview_path, str(preview_path.resolve()))
        self.assertEqual(dataset.category, "public")

    def test_json_catalog_loads_dataset_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data_path = root / "pancreas.h5ad"
            data_path.write_bytes(b"data")
            catalog = root / "datasets.json"
            catalog.write_text(
                json.dumps(
                    [
                        {
                            "id": "pancreas",
                            "name": "Pancreas",
                            "file_path": str(data_path),
                            "category": "public",
                        }
                    ]
                )
            )

            datasets = load_catalog(data_dir=None, catalog_path=str(catalog))

        self.assertEqual(datasets[0].id, "pancreas")
        self.assertEqual(datasets[0].file_path, str(data_path.resolve()))

    def test_dataset_to_dict_includes_computed_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data_path = root / "sample.h5ad"
            data_path.write_bytes(b"data")
            dataset = load_catalog(data_dir=str(root), catalog_path=None)[0]

        payload = dataset_to_dict(dataset, status="running")

        self.assertEqual(payload["status"], "running")
        self.assertEqual(payload["id"], "sample")
        self.assertEqual(payload["cell_num"], None)
        self.assertEqual(payload["preview_url"], None)


if __name__ == "__main__":
    unittest.main()
