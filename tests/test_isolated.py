from __future__ import annotations

import pathlib
import tempfile
import unittest
from unittest import mock

from sandboxcode import compose, constants, helpers


class IsolatedComposeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        self.workspace = self.root / "project"
        self.workspace.mkdir()

    def config(self, **overrides):
        values = dict(
            workspace=self.workspace,
            project_name="sandbox-code-project",
            container_name="sandbox-code-project",
            image="sandbox-code:latest",
            config_dir=self.root / "config",
            data_dir=self.root / "data",
            bind="127.0.0.1",
            port=4599,
            egress_mode="allowlist",
            squid_conf=self.root / "squid.conf",
            gateway_mode=True,
        )
        values.update(overrides)
        return compose.ComposeConfig(**values)

    def test_three_services_and_no_opencode_ports(self):
        text = compose.render_compose(self.config())
        self.assertIn("egress-proxy:", text)
        self.assertIn("port-forward:", text)
        self.assertIn("internal: true", text)
        self.assertIn('gateway_mode_ipv4: "isolated"', text)
        self.assertIn('target: "/workspace/.sandbox-code"', text)
        self.assertIn('source: "."', text)
        self.assertNotIn("ports:", text.split("  egress-proxy:")[0])
        self.assertIn("ports:", text.split("  port-forward:")[1])

    def test_gateway_mode_fallback(self):
        text = compose.render_compose(self.config(gateway_mode=False))
        self.assertNotIn("gateway_mode_ipv4", text)
        self.assertIn("internal: true", text)

    def test_no_publish_omits_port_forward(self):
        text = compose.render_compose(self.config(
            egress_mode="internet-only",
            publish=False,
        ))
        self.assertIn("egress-proxy:", text)
        self.assertNotIn("port-forward:", text)
        self.assertNotIn("ports:", text)

    def test_entrypoint_proxy_configuration(self):
        script = compose.render_entrypoint(
            self.workspace, True, "initkey", "opsspec",
        )
        self.assertIn("Acquire::http::Proxy", script)
        self.assertIn("exec opencode serve", script)
        self.assertNotIn("npm install -g @fission-ai/openspec", script)

    def test_entrypoint_default_has_no_proxy(self):
        script = compose.render_entrypoint(
            self.workspace, False, "initkey", "opsspec",
        )
        self.assertNotIn("Acquire::http::Proxy", script)
        self.assertIn("exec opencode serve", script)


class SquidConfigTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)

    def test_empty_allowlist_denies_all(self):
        conf = helpers.render_squid_conf([])
        self.assertNotIn("acl allowed", conf)
        self.assertIn("http_access deny all", conf)

    def test_domains_are_rendered(self):
        conf = helpers.render_squid_conf(["api.example.com", ".openai.com"])
        self.assertIn("acl allowed dstdomain api.example.com .openai.com", conf)
        self.assertIn("http_access allow CONNECT allowed", conf)
        self.assertIn("http_access allow allowed", conf)

    def test_denylist_rendering(self):
        conf = helpers.render_squid_conf(["bad.example.com", ".tracker.example"], "denylist")
        self.assertIn("acl blocked dstdomain bad.example.com .tracker.example", conf)
        self.assertIn("http_access deny blocked", conf)
        self.assertIn("http_access allow all", conf)
        self.assertNotIn("acl allowed", conf)

    def test_empty_denylist_allows_all(self):
        conf = helpers.render_squid_conf([], "denylist")
        self.assertNotIn("acl blocked", conf)
        self.assertIn("http_access allow all", conf)

    def test_denylist_update_is_idempotent(self):
        workspace = self.root / "project"
        workspace.mkdir()
        helpers.update_denylist(workspace, ["bad.example.com"])
        helpers.update_denylist(workspace, ["bad.example.com", "worse.example.com"])
        self.assertEqual(
            helpers.read_denylist(workspace),
            ["bad.example.com", "worse.example.com"],
        )
        self.assertIn("worse.example.com", helpers.squid_conf_path(workspace).read_text())

    def test_update_allowlist_is_idempotent(self):
        workspace = self.root / "project"
        workspace.mkdir()
        helpers.update_allowlist(workspace, ["api.example.com"])
        helpers.update_allowlist(workspace, ["api.example.com", "b.example.com"])
        self.assertEqual(
            helpers.read_allowlist(workspace),
            ["api.example.com", "b.example.com"],
        )
        self.assertIn("b.example.com", helpers.squid_conf_path(workspace).read_text())

    def test_allowlist_lives_in_sandbox_dir(self):
        workspace = self.root / "project"
        workspace.mkdir()
        helpers.write_allowlist(workspace, ["api.example.com"])
        self.assertEqual(helpers.allowlist_path(workspace).parent, helpers.sb_dir(workspace))
        self.assertTrue(helpers.squid_conf_path(workspace).is_file())
        self.assertIn("api.example.com", helpers.squid_conf_path(workspace).read_text())

    def test_internet_only_denies_private_networks(self):
        conf = helpers.render_squid_conf([], "internet-only")
        self.assertIn("acl localnet dst 10.0.0.0/8", conf)
        self.assertIn("acl localnet dst 192.168.0.0/16", conf)
        self.assertIn("acl localnet6 dst fc00::/7", conf)
        self.assertIn("http_access deny localnet", conf)
        self.assertIn("http_access deny localnet6", conf)
        self.assertIn("http_access allow all", conf)
        self.assertNotIn("acl allowed", conf)
        self.assertNotIn("acl blocked", conf)


if __name__ == "__main__":
    unittest.main()
