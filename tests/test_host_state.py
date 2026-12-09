from __future__ import annotations

import contextlib
import io
import pathlib
import tempfile
import unittest

from sandboxcode import cli, constants, helpers


class HostStateLayoutTests(unittest.TestCase):
    def test_host_state_root(self):
        self.assertEqual(constants.SANDBOX_HOME, constants.HOME / ".sandbox-code")

    def test_layout_paths(self):
        home = constants.SANDBOX_HOME
        self.assertEqual(constants.CONFIG_DIR, home / "opencode" / "config")
        self.assertEqual(constants.GLOBAL_ENV_PATH,
                         home / "config" / "opencode.env")
        self.assertEqual(constants.DATA_ROOT,
                         home / "opencode" / "data" / "projects")
        self.assertEqual(constants.GITMIRROR_DIR, home / "gitmirror")

    def test_legacy_serve_symbols_removed(self):
        self.assertFalse(hasattr(constants, "SERVE_ROOT"))
        self.assertFalse(hasattr(helpers, "serve_dir"))


class StalePathTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        self.project = self.root / "project"
        self.project.mkdir()
        helpers.compose_path(self.project).parent.mkdir(parents=True)
        helpers.compose_path(self.project).write_text("services: {}\n")

    def write_env(self, config_dir: pathlib.Path, data_dir: pathlib.Path) -> None:
        helpers.write_env(helpers.env_path(self.project), {
            "OPENCODE_PASSWORD": "secret",
            "SANDBOX_CONFIG_DIR": str(config_dir),
            "SANDBOX_DATA_DIR": str(data_dir),
        })

    def test_status_rejects_legacy_config_path(self):
        self.write_env(constants.LEGACY_SANDBOX_HOME / "opencode-config",
                       self.root / "data")
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            code = cli.main(["status", "-w", str(self.project)])
        self.assertEqual(code, 1)
        self.assertIn("init --force", stderr.getvalue())

    def test_run_rejects_legacy_data_path(self):
        self.write_env(self.root / "config",
                       constants.LEGACY_SANDBOX_HOME / "opencode-data")
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            code = cli.main(["run", "-w", str(self.project)])
        self.assertEqual(code, 1)
        self.assertIn("init --force", stderr.getvalue())

    def test_current_paths_are_accepted(self):
        self.write_env(constants.CONFIG_DIR, constants.DATA_ROOT / "abc")
        self.assertEqual(helpers.legacy_state_paths(self.project), [])


if __name__ == "__main__":
    unittest.main()
