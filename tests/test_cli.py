import os
import tempfile
import unittest
from pathlib import Path

from cafe_hub.cli import build_parser, create_application, default_catalog_path


class CliTests(unittest.TestCase):
    def test_parser_accepts_serve_options(self):
        args = build_parser().parse_args(
            [
                "serve",
                "--data",
                "/tmp/data",
                "--catalog",
                "/tmp/datasets.csv",
                "--host",
                "127.0.0.1",
                "--port",
                "5050",
                "--viewer-port-start",
                "12000",
                "--expire-seconds",
                "10",
                "--cellxgene",
                "cellxgene-dev",
            ]
        )

        self.assertEqual(args.command, "serve")
        self.assertEqual(args.port, 5050)
        self.assertEqual(args.cellxgene, "cellxgene-dev")

    def test_create_application_builds_app_from_data_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "sample.h5ad").write_bytes(b"data")
            args = build_parser().parse_args(["serve", "--data", str(root), "--port", "0"])

            app = create_application(args)

        self.assertIn("sample", app.datasets)

    def test_default_catalog_path_uses_dataset_csv_in_current_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            catalog = root / "dataset.csv"
            catalog.write_text("name,id,file_path\nSample,sample,/tmp/sample.h5ad\n")
            old_cwd = Path.cwd()
            try:
                os.chdir(root)
                self.assertEqual(default_catalog_path(), str(catalog))
            finally:
                os.chdir(old_cwd)


if __name__ == "__main__":
    unittest.main()
