import tempfile
import unittest
from pathlib import Path

from cafe_hub.catalog import Dataset
from cafe_hub.server import _inject_cellxgene_api_prefix, _rewrite_cellxgene_text_content, create_flask_app


class FakeViewer:
    def __init__(self):
        self.launched = []

    def status(self, dataset_id):
        return "running" if dataset_id in self.launched else "stopped"

    def launch(self, dataset):
        self.launched.append(dataset.id)
        return type("Entry", (), {"url": "http://127.0.0.1:12000/", "port": 12000})()

    def snapshot(self):
        return [{"dataset_id": dataset_id, "port": 12000, "status": "running"} for dataset_id in self.launched]


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.dataset = Dataset(id="pancreas", name="Pancreas", file_path="/data/pancreas.h5ad", category="public")
        self.viewer = FakeViewer()
        self.app = create_flask_app([self.dataset], self.viewer)
        self.client = self.app.test_client()

    def test_homepage_serves_html(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content_type, "text/html; charset=utf-8")
        self.assertIn(b"cafe-hub", response.data)
        self.assertIn(b'id="root"', response.data)
        self.assertNotIn(b"Refresh", response.data)

    def test_frontend_bundle_links_to_project_resources(self):
        response = self.client.get("/assets/app.js")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"github.com/HuangDDU/cafe-release", response.data)
        self.assertIn(b"cafe-release.readthedocs.io", response.data)

    def test_api_datasets_returns_dataset_list(self):
        response = self.client.get("/api/datasets")
        payload = response.get_json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(payload["datasets"][0]["id"], "pancreas")
        self.assertEqual(payload["datasets"][0]["status"], "stopped")
        self.assertEqual(payload["datasets"][0]["preview_url"], None)

    def test_api_dataset_returns_one_dataset(self):
        response = self.client.get("/api/datasets/pancreas")
        payload = response.get_json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(payload["id"], "pancreas")

    def test_api_dataset_returns_404_for_unknown_id(self):
        response = self.client.get("/api/datasets/missing")
        payload = response.get_json()

        self.assertEqual(response.status_code, 404)
        self.assertEqual(payload["error"], "Dataset not found")

    def test_launch_returns_single_port_view_url(self):
        response = self.client.post("/api/datasets/pancreas/launch")
        payload = response.get_json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(payload["viewUrl"], "/view/pancreas/")
        self.assertEqual(payload["port"], 12000)
        self.assertEqual(self.viewer.launched, ["pancreas"])

    def test_preview_serves_configured_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            preview = Path(tmp) / "preview.png"
            preview.write_bytes(b"png-data")
            app = create_flask_app(
                [Dataset(id="bone", name="Bone", file_path="/data/bone.h5ad", preview_path=str(preview))],
                self.viewer,
            )
            client = app.test_client()

            response = client.get("/api/datasets/bone/preview")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content_type, "image/png")
        self.assertEqual(response.data, b"png-data")

    def test_api_dataset_includes_preview_url_when_preview_is_configured(self):
        dataset = Dataset(id="bone", name="Bone", file_path="/data/bone.h5ad", preview_path="/data/bone.png")
        response = create_flask_app([dataset], self.viewer).test_client().get("/api/datasets/bone")
        payload = response.get_json()

        self.assertEqual(payload["preview_url"], "/api/datasets/bone/preview")

    def test_launch_failure_returns_readable_error(self):
        class BrokenViewer(FakeViewer):
            def launch(self, dataset):
                raise FileNotFoundError("cellxgene executable not found")

        app = create_flask_app([self.dataset], BrokenViewer())
        response = app.test_client().post("/api/datasets/pancreas/launch")
        payload = response.get_json()

        self.assertEqual(response.status_code, 502)
        self.assertEqual(payload["error"], "Viewer launch failed")
        self.assertIn("cellxgene", payload["message"])

    def test_cellxgene_html_gets_relative_api_prefix_injected(self):
        html = b"<html><head><title>x</title></head><body></body></html>"

        rewritten = _inject_cellxgene_api_prefix(html, "102")

        self.assertIn(b"window.CELLXGENE", rewritten)
        self.assertIn(b"/view/102/api/", rewritten)
        self.assertIn(b"<title>x</title>", rewritten)

    def test_cellxgene_text_content_rewrites_internal_urls_and_static_paths(self):
        html = (
            b'<html><head><script src="/static/main.js"></script></head>'
            b'<body data-url="http://127.0.0.1:12000/api/v0.2/schema"></body></html>'
        )

        rewritten = _rewrite_cellxgene_text_content(html, "102", "http://127.0.0.1:12000/")

        self.assertIn(b'src="/view/102/static/main.js"', rewritten)
        self.assertIn(b'"/view/102/api/v0.2/schema"', rewritten)
        self.assertNotIn(b"http://127.0.0.1:12000", rewritten)


if __name__ == "__main__":
    unittest.main()
