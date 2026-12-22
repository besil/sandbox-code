from __future__ import annotations

import contextlib
import io
import os
import pathlib
import socket
import tempfile
import unittest
from unittest import mock

from sandboxcode import cli, constants, helpers


class CliParserTests(unittest.TestCase):
    def test_isolated_flag_is_rejected(self):
        with self.assertRaises(SystemExit) as raised:
            cli.build_parser().parse_args(["init", "--isolated"])
        self.assertEqual(raised.exception.code, 2)


class RunParserTests(unittest.TestCase):
    def test_default_mode_is_tui(self):
        args = cli.build_parser().parse_args(["run"])
        self.assertIsNone(args.run_mode)
        self.assertEqual(args.timeout, 300)

    def test_server_mode(self):
        args = cli.build_parser().parse_args(["run", "server"])
        self.assertEqual(args.run_mode, "server")
        self.assertFalse(args.detach)

    def test_server_detach_flags(self):
        parser = cli.build_parser()
        for flag in ("-d", "--detach"):
            with self.subTest(flag=flag):
                self.assertTrue(parser.parse_args(["run", "server", flag]).detach)

    def test_detach_without_server_is_rejected(self):
        parser = cli.build_parser()
        for flag in ("-d", "--detach"):
            with self.subTest(flag=flag), self.assertRaises(SystemExit) as raised:
                parser.parse_args(["run", flag])
            self.assertEqual(raised.exception.code, 2)

    def test_removed_cli_flag_is_rejected(self):
        with self.assertRaises(SystemExit) as raised:
            cli.build_parser().parse_args(["run", "--cli"])
        self.assertEqual(raised.exception.code, 2)

    def test_removed_run_flags_are_rejected(self):
        parser = cli.build_parser()
        for flag in ("-f", "--foreground", "--no-wait"):
            with self.subTest(flag=flag), self.assertRaises(SystemExit) as raised:
                parser.parse_args(["run", flag])
            self.assertEqual(raised.exception.code, 2)

    def test_timeout_in_both_positions(self):
        parser = cli.build_parser()
        self.assertEqual(parser.parse_args(["run", "--timeout", "60"]).timeout, 60)
        self.assertEqual(
            parser.parse_args(["run", "server", "--timeout", "60"]).timeout,
            60,
        )
        self.assertEqual(
            parser.parse_args(["run", "--timeout", "60", "server"]).timeout,
            60,
        )

    def test_run_help_describes_tui_default(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaises(SystemExit):
            cli.build_parser().parse_args(["run", "--help"])
        text = output.getvalue()
        self.assertIn("server", text)
        self.assertIn("TUI", text)
        self.assertNotIn("--cli", text)
        self.assertNotIn("--foreground", text)
        self.assertNotIn("--no-wait", text)

    def test_server_help_describes_detach(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaises(SystemExit):
            cli.build_parser().parse_args(["run", "server", "--help"])
        text = output.getvalue()
        self.assertIn("--detach", text)
        self.assertIn("background", text)


class ProjectRootTests(unittest.TestCase):
    def test_refuses_home_and_ancestors(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp) / "home"
            project = home / "project"
            project.mkdir(parents=True)
            with self.assertRaises(helpers.SandboxError):
                helpers.project_root(str(home), home=home)
            with self.assertRaises(helpers.SandboxError):
                helpers.project_root(str(home.parent), home=home)
            self.assertEqual(helpers.project_root(str(project), home=home), project.resolve())

    def test_force_overrides_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp) / "home"
            home.mkdir()
            self.assertEqual(
                helpers.project_root(str(home), force=True, home=home),
                home.resolve(),
            )


class IdentityTests(unittest.TestCase):
    def test_names_and_hash(self):
        workspace = pathlib.Path("/tmp/My Project")
        self.assertEqual(helpers.slugify("My Project"), "my-project")
        self.assertTrue(helpers.compose_project_name(workspace).startswith("sandbox-code-my-project-"))
        self.assertEqual(
            helpers.container_name(workspace),
            helpers.compose_project_name(workspace),
        )
        self.assertEqual(len(helpers.workspace_hash(workspace)), 16)

    def test_unusual_folder_falls_back_to_hash(self):
        workspace = pathlib.Path("/tmp/---")
        self.assertEqual(
            helpers.compose_project_name(workspace),
            f"sandbox-code-{helpers.workspace_hash(workspace)[:8]}",
        )

    def test_dotted_folder_has_canonical_names(self):
        workspace = pathlib.Path("/tmp/foo.bar")
        project = helpers.compose_project_name(workspace)
        self.assertEqual(helpers.slugify("foo.bar"), "foo-bar")
        self.assertTrue(project.startswith("sandbox-code-foo-bar-"))
        self.assertNotIn(".", project)
        self.assertTrue(helpers.is_valid_generated_name(project))
        for name in (
            helpers.container_name(workspace),
            helpers.proxy_container_name(workspace),
            helpers.forward_container_name(workspace),
        ):
            self.assertTrue(helpers.is_valid_generated_name(name))
            self.assertNotIn(".", name)
        helpers.validate_generated_names(workspace)

    def test_unsupported_folder_characters_are_normalized(self):
        cases = {
            "My Project": "my-project",
            "caf\u00e9::two": "caf-two",
            "foo...bar": "foo-bar",
            "name  with   spaces": "name-with-spaces",
            "\u212a": "",
        }
        for folder, expected in cases.items():
            with self.subTest(folder=folder):
                self.assertEqual(helpers.slugify(folder), expected)

    def test_similar_folder_names_remain_distinct(self):
        dotted = pathlib.Path("/tmp/foo.bar")
        hyphenated = pathlib.Path("/tmp/foo-bar")
        self.assertNotEqual(
            helpers.compose_project_name(dotted),
            helpers.compose_project_name(hyphenated),
        )

    def test_long_folder_name_keeps_hash(self):
        workspace = pathlib.Path("/tmp") / ("a" * 80)
        project = helpers.compose_project_name(workspace)
        digest = helpers.workspace_hash(workspace)[:8]
        self.assertEqual(project, f"sandbox-code-{'a' * 48}-{digest}")
        self.assertLessEqual(len(project), helpers.MAX_GENERATED_NAME_LENGTH)
        for name in (
            helpers.container_name(workspace),
            helpers.proxy_container_name(workspace),
            helpers.forward_container_name(workspace),
        ):
            self.assertLessEqual(len(name), helpers.MAX_GENERATED_NAME_LENGTH)
            self.assertTrue(helpers.is_valid_generated_name(name))

    def test_generated_name_validation(self):
        self.assertTrue(helpers.is_valid_compose_project_name("sandbox-code-ok_1"))
        self.assertFalse(helpers.is_valid_compose_project_name("sandbox-code-bad.name"))
        self.assertFalse(helpers.is_valid_compose_project_name("-leading"))
        self.assertTrue(helpers.is_valid_container_name("valid.name"))
        self.assertFalse(helpers.is_valid_container_name(".leading"))
        self.assertFalse(helpers.is_valid_generated_name("valid.name"))
        self.assertFalse(
            helpers.is_valid_generated_name(
                "a" * (helpers.MAX_GENERATED_NAME_LENGTH + 1)
            )
        )
        with mock.patch.object(helpers, "compose_project_name", return_value="bad.name"):
            with self.assertRaises(helpers.SandboxError):
                helpers.validate_generated_names(pathlib.Path("/tmp/project"))


class EnvTests(unittest.TestCase):
    def test_roundtrip_and_permissions(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / ".env"
            helpers.write_env(path, {"A": "1", "B": "hello world", "C": 'a"b'})
            self.assertEqual(helpers.read_env(path)["B"], "hello world")
            self.assertEqual(helpers.read_env(path)["C"], 'a"b')
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_refresh_global_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "opencode.env"
            with mock.patch.object(constants, "GLOBAL_ENV_PATH", path):
                with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "new"}, clear=False):
                    helpers.refresh_global_env()
                values = helpers.read_env(path)
                self.assertEqual(values["OPENAI_API_KEY"], "new")
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                with mock.patch.dict(os.environ, {}, clear=True):
                    helpers.refresh_global_env()
                self.assertEqual(
                    helpers.read_env(path)["OPENAI_API_KEY"], "new"
                )

    def test_azure_env_vars_seed_refresh_and_migrate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            workspace = root / "project"
            (workspace / ".sandbox-code").mkdir(parents=True)
            project = workspace / ".sandbox-code" / ".env"
            global_env = root / "opencode.env"
            helpers.write_env(project, {
                "AZURE_API_KEY": "project-key",
                "AZURE_RESOURCE_NAME": "project-resource",
                "KEEP": "yes",
            })
            with mock.patch.object(constants, "GLOBAL_ENV_PATH", global_env):
                helpers.migrate_project_api_keys(workspace)
                migrated = helpers.read_env(global_env)
                self.assertEqual(migrated["AZURE_API_KEY"], "project-key")
                self.assertEqual(migrated["AZURE_RESOURCE_NAME"], "project-resource")
                remaining = helpers.read_env(project)
                self.assertNotIn("AZURE_API_KEY", remaining)
                self.assertNotIn("AZURE_RESOURCE_NAME", remaining)
                self.assertEqual(remaining["KEEP"], "yes")

                with mock.patch.dict(os.environ, {
                    "AZURE_API_KEY": "host-key",
                    "AZURE_RESOURCE_NAME": "host-resource",
                }, clear=True):
                    helpers.refresh_global_env()
                refreshed = helpers.read_env(global_env)
                self.assertEqual(refreshed["AZURE_API_KEY"], "host-key")
                self.assertEqual(refreshed["AZURE_RESOURCE_NAME"], "host-resource")

    def test_migrate_project_api_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            workspace = root / "project"
            (workspace / ".sandbox-code").mkdir(parents=True)
            project = workspace / ".sandbox-code" / ".env"
            global_env = root / "opencode.env"
            helpers.write_env(project, {
                "OPENAI_API_KEY": "project",
                "ANTHROPIC_API_KEY": "project-anthropic",
                "KEEP": "yes",
            })
            helpers.write_env(global_env, {"OPENAI_API_KEY": "global"})
            with mock.patch.object(constants, "GLOBAL_ENV_PATH", global_env):
                helpers.migrate_project_api_keys(workspace)
            migrated = helpers.read_env(global_env)
            self.assertEqual(migrated["OPENAI_API_KEY"], "global")
            self.assertEqual(migrated["ANTHROPIC_API_KEY"], "project-anthropic")
            remaining = helpers.read_env(project)
            self.assertNotIn("OPENAI_API_KEY", remaining)
            self.assertNotIn("ANTHROPIC_API_KEY", remaining)
            self.assertEqual(remaining["KEEP"], "yes")

    def test_compose_global_env_detection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            workspace = root / "project"
            (workspace / ".sandbox-code").mkdir(parents=True)
            global_env = root / "opencode.env"
            with mock.patch.object(constants, "GLOBAL_ENV_PATH", global_env):
                compose = helpers.compose_path(workspace)
                compose.write_text("services: {}\n")
                self.assertFalse(helpers.compose_includes_global_env(workspace))
                compose.write_text(f"env_file:\n  - {global_env}\n")
                self.assertTrue(helpers.compose_includes_global_env(workspace))


class AddressTests(unittest.TestCase):
    def test_parse_bind(self):
        self.assertEqual(helpers.parse_bind("localhost"), "127.0.0.1")
        self.assertEqual(helpers.parse_bind("127.0.0.1"), "127.0.0.1")
        self.assertEqual(helpers.parse_bind("0.0.0.0"), "0.0.0.0")
        self.assertEqual(helpers.parse_bind("192.0.2.10"), "192.0.2.10")

    def test_connection_urls_for_loopback(self):
        self.assertEqual(helpers.connection_urls("127.0.0.1", 4096), ["http://127.0.0.1:4096"])

    def test_connection_urls_for_all_interfaces(self):
        urls = helpers.connection_urls("0.0.0.0", 4096)
        self.assertIn("http://127.0.0.1:4096", urls)

    def test_port_available(self):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
            self.assertFalse(helpers.port_available(port))
        self.assertTrue(helpers.port_available(port))

    def test_gateway_mode_parsing(self):
        with mock.patch.object(helpers, "docker_server_version", return_value="29.1.0"):
            self.assertTrue(helpers.gateway_mode_supported())
        with mock.patch.object(helpers, "docker_server_version", return_value="28.5.0"):
            self.assertFalse(helpers.gateway_mode_supported())
        with mock.patch.object(helpers, "docker_server_version", return_value=None):
            self.assertFalse(helpers.gateway_mode_supported())


class AllowlistTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)

    def test_domains_and_squid(self):
        workspace = self.root / "project"
        workspace.mkdir()
        self.assertEqual(helpers.normalise_domain("https://API.Example.com/path"), "api.example.com")
        helpers.write_allowlist(workspace, ["api.example.com", ".openai.com", "api.example.com"])
        self.assertEqual(helpers.read_allowlist(workspace), ["api.example.com", ".openai.com"])
        conf = helpers.squid_conf_path(workspace).read_text()
        self.assertIn("acl allowed dstdomain api.example.com .openai.com", conf)
        self.assertIn("http_access deny all", conf)

    def test_empty_squid_config(self):
        conf = helpers.render_squid_conf([])
        self.assertNotIn("acl allowed", conf)
        self.assertIn("http_access deny all", conf)


if __name__ == "__main__":
    unittest.main()
