from __future__ import annotations

import argparse
import contextlib
import io
import pathlib
import tempfile
import unittest
from unittest import mock

from sandboxcode import constants, helpers, runtime


def make_args(workspace: pathlib.Path) -> argparse.Namespace:
    return argparse.Namespace(workspace=str(workspace))


class FeaturesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        self.project = self.root / "project"
        (self.project / constants.SANDBOX_DIR).mkdir(parents=True)
        helpers.compose_path(self.project).write_text("services: {}\n")

    def output(self) -> str:
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            self.assertEqual(runtime.cmd_features(make_args(self.project)), 0)
        return stdout.getvalue()

    def test_default_flags(self):
        helpers.write_env(helpers.env_path(self.project), {
            "OPENCODE_PASSWORD": "secret",
            "SANDBOX_BIND": "127.0.0.1",
            "SANDBOX_PORT": "4096",
            "SANDBOX_EGRESS_MODE": "direct",
            "SANDBOX_HARDENED": "0",
            "SANDBOX_NO_INIT": "0",
            "SANDBOX_OPENSPEC": "0",
        })
        text = self.output()
        self.assertIn("SSH:         disabled", text)
        self.assertIn("GitHub:      disabled", text)
        self.assertIn("No-git:      disabled", text)
        self.assertIn("Hardened:    disabled", text)
        self.assertIn("Egress:      direct", text)
        self.assertIn("Init:        disabled", text)
        self.assertIn("Egress list: none (direct)", text)

    def test_enabled_flags(self):
        helpers.write_env(helpers.env_path(self.project), {
            "OPENCODE_PASSWORD": "secret",
            "SANDBOX_BIND": "127.0.0.1",
            "SANDBOX_PORT": "4096",
            "SANDBOX_EGRESS_MODE": "allowlist",
            "SANDBOX_HARDENED": "1",
            "SANDBOX_NO_INIT": "0",
            "SANDBOX_OPENSPEC": "1",
            "SANDBOX_SSH": "1",
            "SANDBOX_GITHUB": "1",
            "SANDBOX_NO_GIT": "1",
            "SANDBOX_IMAGE": "custom:image",
        })
        helpers.init_script_path(self.project).write_text("#!/bin/bash\n")
        helpers.write_allowlist(self.project, ["api.example.com"])
        text = self.output()
        self.assertIn("Image:       custom:image", text)
        self.assertIn("SSH:         enabled", text)
        self.assertIn("GitHub:      enabled", text)
        self.assertIn("No-git:      enabled", text)
        self.assertIn("Hardened:    enabled", text)
        self.assertIn("Egress:      allowlist", text)
        self.assertIn("Init:        enabled", text)
        self.assertIn("OpenSpec:    enabled", text)
        self.assertIn("1 domains", text)

    def test_denylist_flags(self):
        helpers.write_env(helpers.env_path(self.project), {
            "OPENCODE_PASSWORD": "secret",
            "SANDBOX_BIND": "127.0.0.1",
            "SANDBOX_PORT": "4096",
            "SANDBOX_EGRESS_MODE": "denylist",
            "SANDBOX_NO_INIT": "0",
            "SANDBOX_OPENSPEC": "0",
        })
        helpers.write_denylist(self.project, ["bad.example.com"])
        text = self.output()
        self.assertIn("Egress:      denylist", text)
        self.assertIn("1 domains", text)
        self.assertIn("denylist.txt", text)

    def test_fallback_from_compose(self):
        helpers.write_env(helpers.env_path(self.project), {
            "OPENCODE_PASSWORD": "secret",
            "SANDBOX_BIND": "127.0.0.1",
            "SANDBOX_PORT": "4096",
        })
        helpers.compose_path(self.project).write_text(
            'services:\n'
            '  opencode:\n'
            '    volumes:\n'
            '      - target: "/home/ubuntu/.ssh"\n'
            '      - target: "/home/ubuntu/.config/gh"\n'
            '      - target: "/workspace/.git"\n'
            '  egress-proxy:\n'
            '    image: squid\n'
        )
        text = self.output()
        self.assertIn("SSH:         enabled", text)
        self.assertIn("GitHub:      enabled", text)
        self.assertIn("No-git:      enabled", text)
        self.assertIn("Egress:      allowlist", text)

    def test_legacy_isolated_env_is_allowlist(self):
        helpers.write_env(helpers.env_path(self.project), {
            "OPENCODE_PASSWORD": "secret",
            "SANDBOX_BIND": "127.0.0.1",
            "SANDBOX_PORT": "4096",
            "SANDBOX_ISOLATED": "1",
        })
        helpers.write_allowlist(self.project, ["api.example.com"])
        text = self.output()
        self.assertIn("Egress:      allowlist", text)
        self.assertIn("1 domains", text)

    def test_masks_are_reported(self):
        helpers.write_env(helpers.env_path(self.project), {
            "OPENCODE_PASSWORD": "secret",
            "SANDBOX_BIND": "127.0.0.1",
            "SANDBOX_PORT": "4096",
            "SANDBOX_EGRESS_MODE": "direct",
            "SANDBOX_MASKS": '[".git",".env"]',
            "SANDBOX_NO_INIT": "0",
            "SANDBOX_OPENSPEC": "0",
        })
        text = self.output()
        self.assertIn("Masks:       .git, .env", text)

    def test_internet_only_and_no_publish(self):
        helpers.write_env(helpers.env_path(self.project), {
            "OPENCODE_PASSWORD": "secret",
            "SANDBOX_BIND": "127.0.0.1",
            "SANDBOX_PORT": "4096",
            "SANDBOX_EGRESS_MODE": "internet-only",
            "SANDBOX_NO_PUBLISH": "1",
            "SANDBOX_NO_INIT": "0",
            "SANDBOX_OPENSPEC": "0",
        })
        text = self.output()
        self.assertIn("Egress:      internet-only", text)
        self.assertIn("Egress list: none (internet-only, LAN blocked)", text)
        self.assertIn("Publish:     disabled", text)

    def test_uninitialized(self):
        helpers.compose_path(self.project).unlink()
        with self.assertRaises(helpers.SandboxError):
            runtime.cmd_features(make_args(self.project))


if __name__ == "__main__":
    unittest.main()
