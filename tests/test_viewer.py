import unittest
from pathlib import Path
from unittest import mock

from cafe_hub.catalog import Dataset
from cafe_hub.viewer import ViewerManager


class FakeProcess:
    def __init__(self, returncode=None):
        self.returncode = returncode
        self.terminated = False
        self.killed = False

    def poll(self):
        return self.returncode

    def terminate(self):
        self.terminated = True
        self.returncode = 0

    def wait(self, timeout=None):
        return self.returncode

    def kill(self):
        self.killed = True
        self.returncode = -9


class ViewerManagerTests(unittest.TestCase):
    def test_launch_starts_cellxgene_on_allocated_port(self):
        calls = []

        def fake_popen(command):
            calls.append(command)
            return FakeProcess()

        manager = ViewerManager(cellxgene_cmd="cellxgene", start_port=12000, expire_seconds=60, popen=fake_popen)
        dataset = Dataset(id="pancreas", name="Pancreas", file_path="/data/pancreas.h5ad")

        entry = manager.launch(dataset, now=10.0)

        self.assertEqual(entry.port, 12000)
        self.assertEqual(entry.url, "http://127.0.0.1:12000/")
        self.assertEqual(
            calls,
            [["cellxgene", "launch", "/data/pancreas.h5ad", "--host", "127.0.0.1", "--port", "12000"]],
        )
        self.assertEqual(manager.status("pancreas"), "running")

    def test_cellxgene_command_may_include_arguments(self):
        calls = []
        manager = ViewerManager(
            cellxgene_cmd="python -m server.cli.cli",
            start_port=12000,
            expire_seconds=60,
            popen=lambda command: calls.append(command) or FakeProcess(),
        )
        dataset = Dataset(id="pancreas", name="Pancreas", file_path="/data/pancreas.h5ad")

        manager.launch(dataset, now=10.0)

        self.assertEqual(
            calls[0],
            ["python", "-m", "server.cli.cli", "launch", "/data/pancreas.h5ad", "--host", "127.0.0.1", "--port", "12000"],
        )

    def test_cellxgene_command_resolves_from_python_scripts_dir_when_not_on_path(self):
        calls = []
        with mock.patch("cafe_hub.viewer.shutil.which", return_value=None), mock.patch(
            "cafe_hub.viewer.sysconfig.get_path", return_value="/env/bin"
        ), mock.patch("cafe_hub.viewer.Path.is_file", return_value=True):
            manager = ViewerManager(
                cellxgene_cmd="cellxgene",
                start_port=12000,
                expire_seconds=60,
                popen=lambda command: calls.append(command) or FakeProcess(),
            )
            dataset = Dataset(id="pancreas", name="Pancreas", file_path="/data/pancreas.h5ad")

            manager.launch(dataset, now=10.0)

        self.assertEqual(Path(calls[0][0]), Path("/env/bin/cellxgene"))

    def test_launch_reuses_running_process_and_touches_access_time(self):
        calls = []
        manager = ViewerManager(cellxgene_cmd="cellxgene", start_port=12000, expire_seconds=60, popen=lambda command: calls.append(command) or FakeProcess())
        dataset = Dataset(id="pancreas", name="Pancreas", file_path="/data/pancreas.h5ad")

        first = manager.launch(dataset, now=10.0)
        second = manager.launch(dataset, now=20.0)

        self.assertIs(first, second)
        self.assertEqual(len(calls), 1)
        self.assertEqual(second.last_access, 20.0)

    def test_status_is_stopped_when_process_exited(self):
        process = FakeProcess(returncode=1)
        manager = ViewerManager(cellxgene_cmd="cellxgene", start_port=12000, expire_seconds=60, popen=lambda command: process)
        dataset = Dataset(id="pancreas", name="Pancreas", file_path="/data/pancreas.h5ad")

        manager.launch(dataset, now=10.0)

        self.assertEqual(manager.status("pancreas"), "stopped")

    def test_prune_idle_terminates_expired_processes(self):
        process = FakeProcess()
        manager = ViewerManager(cellxgene_cmd="cellxgene", start_port=12000, expire_seconds=60, popen=lambda command: process)
        dataset = Dataset(id="pancreas", name="Pancreas", file_path="/data/pancreas.h5ad")
        manager.launch(dataset, now=10.0)

        expired = manager.prune_idle(now=71.0)

        self.assertEqual(expired, ["pancreas"])
        self.assertTrue(process.terminated)
        self.assertEqual(manager.status("pancreas"), "stopped")

    def test_launch_waits_for_viewer_readiness_when_configured(self):
        checks = []

        def ready_checker(entry):
            checks.append(entry.port)
            return len(checks) >= 2

        manager = ViewerManager(
            cellxgene_cmd="cellxgene",
            start_port=12000,
            expire_seconds=60,
            popen=lambda command: FakeProcess(),
            ready_timeout=5,
            ready_checker=ready_checker,
            sleep=lambda seconds: None,
        )
        dataset = Dataset(id="pancreas", name="Pancreas", file_path="/data/pancreas.h5ad")

        entry = manager.launch(dataset, now=10.0)

        self.assertEqual(entry.port, 12000)
        self.assertEqual(checks, [12000, 12000])

    def test_launch_skips_unavailable_ports(self):
        calls = []
        manager = ViewerManager(
            cellxgene_cmd="cellxgene",
            start_port=12000,
            expire_seconds=60,
            popen=lambda command: calls.append(command) or FakeProcess(),
            port_available=lambda port: port == 12002,
        )
        dataset = Dataset(id="pancreas", name="Pancreas", file_path="/data/pancreas.h5ad")

        entry = manager.launch(dataset, now=10.0)

        self.assertEqual(entry.port, 12002)
        self.assertIn("12002", calls[0])


if __name__ == "__main__":
    unittest.main()
