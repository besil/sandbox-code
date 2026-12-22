from __future__ import annotations

import argparse
import contextlib
import io
import os
import pathlib
import socket
import tempfile
import unittest
from unittest import mock

from sandboxcode import constants, helpers, init_cmd


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def make_args(workspace: pathlib.Path, **overrides):
    values = dict(
        workspace=str(workspace),
        force=False,
        ssh=False,
        github=False,
        egress=None,
        deny=None,
        fragment=False,
        standalone=False,
        hardened=False,
        port=None,
        bind="127.0.0.1",
        password=None,
        openspec=False,
        no_git=False,
        no_init=False,
        init_template=False,
        memory=None,
        cpus=None,
        pids_limit=None,
        allow=None,
        config_ro=False,
        data_dir=None,
        config_dir=None,
        image="sandbox-code:latest",
        opencode_version="latest",
        openspec_version="latest",
    )
    values.update(overrides)
    return argparse.Namespace(**values)


class InitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        self.project = self.root / "project"
        self.project.mkdir()
        self.config = self.root / "config"
        self.data = self.root / "data"
        self.global_env = self.root / "opencode.env"
        self.patch_global = mock.patch.object(constants, "GLOBAL_ENV_PATH", self.global_env)
        self.patch_global.start()
        self.addCleanup(self.patch_global.stop)

    def args(self, **overrides):
        base = dict(
            port=free_port(),
            config_dir=str(self.config),
            data_dir=str(self.data),
        )
        base.update(overrides)
        return make_args(self.project, **base)

    def test_default_init_writes_files(self):
        self.assertEqual(init_cmd.run(self.args()), 0)
        self.assertTrue(helpers.compose_path(self.project).is_file())
        self.assertTrue(helpers.env_path(self.project).is_file())
        self.assertTrue(helpers.entrypoint_path(self.project).is_file())

        compose = helpers.compose_path(self.project).read_text()
        self.assertIn('target: "/workspace"', compose)
        self.assertIn('source: ".."', compose)
        self.assertIn('target: "/workspace/.sandbox-code"', compose)
        self.assertIn('source: "."', compose)
        self.assertIn(str(self.global_env), compose)
        self.assertIn("healthcheck:", compose)
        self.assertNotIn("egress-proxy", compose)

        env = helpers.env_path(self.project)
        self.assertEqual(env.stat().st_mode & 0o777, 0o600)
        values = helpers.read_env(env)
        self.assertEqual(values["OPENCODE_PASSWORD"], constants.DEFAULT_PASSWORD)
        self.assertEqual(values["SANDBOX_EGRESS_MODE"], "direct")
        self.assertTrue(self.global_env.is_file())
        self.assertEqual(values["SANDBOX_SSH"], "0")
        self.assertEqual(values["SANDBOX_GITHUB"], "0")
        self.assertEqual(values["SANDBOX_NO_GIT"], "0")
        for key in constants.API_KEY_VARS:
            self.assertNotIn(key, values)

        entrypoint = helpers.entrypoint_path(self.project).read_text()
        self.assertIn("exec opencode serve", entrypoint)
        self.assertNotIn("npm install -g @fission-ai/openspec", entrypoint)
        self.assertIn(".sandbox-code/sandbox-init.sh", entrypoint)
        self.assertTrue(helpers.init_script_path(self.project).is_file())

        gitignore = (self.project / ".gitignore").read_text()
        self.assertIn(".sandbox-code/*", gitignore)
        self.assertIn("!.sandbox-code/sandbox-init.sh", gitignore)

    def dotted_project(self) -> pathlib.Path:
        workspace = self.root / "foo.bar"
        workspace.mkdir()
        return workspace

    def dotted_args(self, workspace: pathlib.Path, **overrides):
        base = dict(
            port=free_port(),
            config_dir=str(self.config),
            data_dir=str(self.data),
            no_init=True,
        )
        base.update(overrides)
        return make_args(workspace, **base)

    def test_invalid_generated_name_fails_before_writes(self):
        with mock.patch.object(
            helpers, "compose_project_name", return_value="sandbox-code-bad.name",
        ):
            with self.assertRaises(helpers.SandboxError) as ctx:
                init_cmd.run(self.args(force=True))
        self.assertIn("invalid", str(ctx.exception))
        self.assertFalse(helpers.sb_dir(self.project).exists())

        helpers.sb_dir(self.project).mkdir()
        env = helpers.env_path(self.project)
        env.write_text("OPENCODE_PASSWORD=keep\n")
        with mock.patch.object(
            helpers, "compose_project_name", return_value="sandbox-code-bad.name",
        ):
            with self.assertRaises(helpers.SandboxError):
                init_cmd.run(self.args(force=True))
        self.assertEqual(env.read_text(), "OPENCODE_PASSWORD=keep\n")
        self.assertFalse(helpers.compose_path(self.project).exists())

    def test_dotted_project_standalone_uses_canonical_names(self):
        workspace = self.dotted_project()
        expected = helpers.compose_project_name(workspace)
        data_root = self.root / "projects"
        self.assertRegex(expected, r"^[a-z0-9][a-z0-9_-]*$")
        self.assertNotIn(".", expected)
        with mock.patch.object(constants, "DATA_ROOT", data_root):
            self.assertEqual(
                init_cmd.run(self.dotted_args(workspace, data_dir=None)),
                0,
            )

        compose = helpers.compose_path(workspace).read_text()
        self.assertIn(f'name: "{expected}"', compose)
        self.assertIn(f'container_name: "{expected}"', compose)
        values = helpers.read_env(helpers.env_path(workspace))
        self.assertEqual(
            values["SANDBOX_DATA_DIR"],
            str(data_root / helpers.workspace_hash(workspace)),
        )
        command = helpers.docker_compose(workspace, "ps")
        self.assertEqual(command[:5], [
            "docker", "compose", "-f", str(helpers.compose_path(workspace)), "-p",
        ])
        self.assertEqual(command[5], expected)

    def test_dotted_project_proxy_names_are_canonical(self):
        workspace = self.dotted_project()
        with mock.patch.object(helpers, "gateway_mode_supported", return_value=True):
            self.assertEqual(init_cmd.run(self.dotted_args(
                workspace, egress="allowlist", allow=["api.example.com"],
            )), 0)
        compose = helpers.compose_path(workspace).read_text()
        for name in (
            helpers.compose_project_name(workspace),
            helpers.proxy_container_name(workspace),
            helpers.forward_container_name(workspace),
        ):
            self.assertNotIn(".", name)
            self.assertIn(f'container_name: "{name}"', compose)
            self.assertTrue(helpers.is_valid_generated_name(name))

    def test_dotted_project_fragment_uses_canonical_container_name(self):
        workspace = self.dotted_project()
        (workspace / "docker-compose.yml").write_text(
            'name: "hostproject"\nservices:\n  app:\n    image: app\n'
        )
        expected = helpers.container_name(workspace)
        self.assertEqual(init_cmd.run(self.dotted_args(workspace)), 0)
        compose = helpers.compose_path(workspace).read_text()
        self.assertFalse(
            any(line.startswith("name:") for line in compose.splitlines())
        )
        self.assertIn(f'container_name: "{expected}"', compose)
        self.assertNotIn(".", expected)
        self.assertEqual(
            helpers.read_env(helpers.env_path(workspace))["SANDBOX_MODE"],
            "fragment",
        )

    def test_default_password_warning(self):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            self.assertEqual(init_cmd.run(self.args()), 0)
        self.assertIn("default password", stderr.getvalue())

    def test_password_override(self):
        self.assertEqual(init_cmd.run(self.args(password="custom-secret")), 0)
        values = helpers.read_env(helpers.env_path(self.project))
        self.assertEqual(values["OPENCODE_PASSWORD"], "custom-secret")

    def test_project_api_keys_migrated(self):
        helpers.sb_dir(self.project).mkdir(parents=True)
        helpers.write_env(helpers.env_path(self.project), {
            "OPENAI_API_KEY": "project-key",
            "KEEP": "yes",
        })
        with mock.patch.dict(os.environ, {key: "" for key in constants.API_KEY_VARS}):
            self.assertEqual(init_cmd.run(self.args()), 0)
        self.assertEqual(
            helpers.read_env(self.global_env).get("OPENAI_API_KEY"),
            "project-key",
        )
        remaining = helpers.read_env(helpers.env_path(self.project))
        self.assertNotIn("OPENAI_API_KEY", remaining)
        self.assertEqual(remaining["KEEP"], "yes")

    def test_reinit_requires_force(self):
        self.assertEqual(init_cmd.run(self.args()), 0)
        with self.assertRaises(helpers.SandboxError):
            init_cmd.run(self.args())

    def test_reinit_preserves_password(self):
        self.assertEqual(init_cmd.run(self.args()), 0)
        password = helpers.read_env(helpers.env_path(self.project))["OPENCODE_PASSWORD"]
        self.assertEqual(init_cmd.run(self.args(force=True)), 0)
        self.assertEqual(
            helpers.read_env(helpers.env_path(self.project))["OPENCODE_PASSWORD"],
            password,
        )

    def test_force_rewrites_legacy_state_paths(self):
        helpers.sb_dir(self.project).mkdir(parents=True, exist_ok=True)
        helpers.write_env(helpers.env_path(self.project), {
            "OPENCODE_PASSWORD": "secret",
            "SANDBOX_CONFIG_DIR": str(constants.LEGACY_SANDBOX_HOME / "opencode-config"),
            "SANDBOX_DATA_DIR": str(constants.LEGACY_SANDBOX_HOME / "opencode-data"),
        })
        new_home = self.root / ".sandbox-code"
        config_dir = new_home / "opencode" / "config"
        data_root = new_home / "opencode" / "data" / "projects"
        with mock.patch.object(constants, "CONFIG_DIR", config_dir), \
                mock.patch.object(constants, "DATA_ROOT", data_root), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(
                init_cmd.run(self.args(force=True, config_dir=None, data_dir=None)),
                0,
            )
        values = helpers.read_env(helpers.env_path(self.project))
        self.assertEqual(values["SANDBOX_CONFIG_DIR"], str(config_dir))
        self.assertEqual(
            values["SANDBOX_DATA_DIR"],
            str(data_root / helpers.workspace_hash(self.project)),
        )
        self.assertNotIn(str(constants.LEGACY_SANDBOX_HOME),
                         values["SANDBOX_CONFIG_DIR"])
        self.assertNotIn(str(constants.LEGACY_SANDBOX_HOME),
                         values["SANDBOX_DATA_DIR"])

    def test_port_in_use_rejected(self):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
            with self.assertRaises(helpers.SandboxError):
                init_cmd.run(self.args(port=port))

    def test_ssh_and_github_mounts(self):
        ssh = self.root / "ssh"
        gh = self.root / "gh"
        ssh.mkdir()
        gh.mkdir()
        with mock.patch.object(constants, "SSH_DIR", ssh), \
                mock.patch.object(constants, "GH_DIR", gh):
            self.assertEqual(init_cmd.run(self.args(ssh=True, github=True)), 0)
        compose = helpers.compose_path(self.project).read_text()
        self.assertIn('target: "/home/ubuntu/.ssh"', compose)
        self.assertIn('read_only: true', compose)
        self.assertIn('target: "/home/ubuntu/.config/gh"', compose)
        values = helpers.read_env(helpers.env_path(self.project))
        self.assertEqual(values["SANDBOX_SSH"], "1")
        self.assertEqual(values["SANDBOX_GITHUB"], "1")

    def test_missing_ssh_warns_without_mount(self):
        missing = self.root / "missing-ssh"
        stdout = io.StringIO()
        stderr = io.StringIO()
        with mock.patch.object(constants, "SSH_DIR", missing), \
                contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            self.assertEqual(init_cmd.run(self.args(ssh=True)), 0)
        self.assertIn("skipping the SSH mount", stderr.getvalue())
        self.assertNotIn('target: "/home/ubuntu/.ssh"', helpers.compose_path(self.project).read_text())
        self.assertEqual(
            helpers.read_env(helpers.env_path(self.project))["SANDBOX_SSH"],
            "0",
        )

    def test_init_script_created_by_default(self):
        self.assertEqual(init_cmd.run(self.args()), 0)
        self.assertTrue(helpers.init_script_path(self.project).is_file())

    def test_no_init_does_not_create_script(self):
        self.assertEqual(init_cmd.run(self.args(no_init=True)), 0)
        self.assertFalse(helpers.init_script_path(self.project).exists())

    def test_existing_init_script_preserved(self):
        helpers.sb_dir(self.project).mkdir(parents=True, exist_ok=True)
        script = helpers.init_script_path(self.project)
        script.write_text("# custom\n")
        self.assertEqual(init_cmd.run(self.args()), 0)
        self.assertEqual(script.read_text(), "# custom\n")

    def test_no_git_hides_repository(self):
        with mock.patch.object(constants, "GITMIRROR_DIR", self.root / "mirrors"):
            self.assertEqual(init_cmd.run(self.args(no_git=True)), 0)
        compose = helpers.compose_path(self.project).read_text()
        self.assertIn("/workspace/.git", compose)
        self.assertEqual(
            helpers.read_env(helpers.env_path(self.project))["SANDBOX_NO_GIT"],
            "1",
        )

    def test_config_is_not_overwritten(self):
        self.config.mkdir(parents=True)
        existing = self.config / "opencode.jsonc"
        existing.write_text('{"custom": true}\n')
        self.assertEqual(init_cmd.run(self.args()), 0)
        self.assertEqual(existing.read_text(), '{"custom": true}\n')

    def test_env_flags(self):
        self.assertEqual(init_cmd.run(self.args(openspec=True, no_init=True)), 0)
        values = helpers.read_env(helpers.env_path(self.project))
        self.assertEqual(values["SANDBOX_OPENSPEC"], "1")
        self.assertEqual(values["SANDBOX_NO_INIT"], "1")

    def test_denylist_compose(self):
        with mock.patch.object(helpers, "gateway_mode_supported", return_value=True):
            self.assertEqual(init_cmd.run(self.args(
                egress="denylist",
                deny=["bad.example.com"],
            )), 0)
        compose = helpers.compose_path(self.project).read_text()
        self.assertIn("egress-proxy:", compose)
        self.assertIn("port-forward:", compose)
        self.assertTrue(helpers.denylist_path(self.project).is_file())
        self.assertEqual(
            helpers.read_denylist(self.project), ["bad.example.com"],
        )
        conf = helpers.squid_conf_path(self.project).read_text()
        self.assertIn("acl blocked dstdomain bad.example.com", conf)
        self.assertIn("http_access deny blocked", conf)
        self.assertIn("http_access allow all", conf)
        values = helpers.read_env(helpers.env_path(self.project))
        self.assertEqual(values["SANDBOX_EGRESS_MODE"], "denylist")
        self.assertEqual(values["SANDBOX_HARDENED"], "0")

    def test_egress_flag_validation(self):
        with self.assertRaises(helpers.SandboxError):
            init_cmd.run(self.args(egress="direct", allow=["api.example.com"]))
        with self.assertRaises(helpers.SandboxError):
            init_cmd.run(self.args(egress="allowlist", deny=["bad.example.com"]))
        with self.assertRaises(helpers.SandboxError):
            init_cmd.run(self.args(egress="denylist", allow=["api.example.com"]))
        with self.assertRaises(helpers.SandboxError):
            init_cmd.run(self.args(hardened=True, ssh=True))
        self.assertFalse(helpers.compose_path(self.project).exists())

    def test_mode_change_requires_force(self):
        self.assertEqual(init_cmd.run(self.args()), 0)
        with self.assertRaises(helpers.SandboxError):
            init_cmd.run(self.args(egress="denylist"))

    def test_allowlist_compose(self):
        with mock.patch.object(helpers, "gateway_mode_supported", return_value=True):
            self.assertEqual(init_cmd.run(self.args(
                hardened=True,
                egress="allowlist",
                allow=["api.example.com"],
            )), 0)
        compose = helpers.compose_path(self.project).read_text()
        self.assertIn("egress-proxy:", compose)
        self.assertIn("port-forward:", compose)
        self.assertIn("internal: true", compose)
        self.assertIn('gateway_mode_ipv4: "isolated"', compose)
        opencode_section = compose.split("  egress-proxy:")[0]
        self.assertNotIn("ports:", opencode_section)
        self.assertTrue(helpers.squid_conf_path(self.project).is_file())
        self.assertEqual(helpers.squid_conf_path(self.project).parent, helpers.sb_dir(self.project))
        self.assertIn("api.example.com", helpers.squid_conf_path(self.project).read_text())

    def test_allowlist_fallback_warning(self):
        stderr = io.StringIO()
        with mock.patch.object(helpers, "gateway_mode_supported", return_value=False), \
                contextlib.redirect_stderr(stderr):
            self.assertEqual(init_cmd.run(self.args(hardened=True, egress="allowlist")), 0)
        self.assertIn("Docker 29+ is not available", stderr.getvalue())
        self.assertNotIn(
            "gateway_mode_ipv4",
            helpers.compose_path(self.project).read_text(),
        )
        self.assertIn("The allowlist is empty", stderr.getvalue())

    def test_allow_update_touches_only_allowlist(self):
        with mock.patch.object(helpers, "gateway_mode_supported", return_value=True):
            self.assertEqual(init_cmd.run(self.args(
                hardened=True,
                egress="allowlist",
                allow=["a.example.com"],
            )), 0)
        compose_before = helpers.compose_path(self.project).read_bytes()
        env_before = helpers.env_path(self.project).read_bytes()
        self.assertEqual(init_cmd.run(self.args(allow=["b.example.com"])), 0)
        self.assertEqual(helpers.compose_path(self.project).read_bytes(), compose_before)
        self.assertEqual(helpers.env_path(self.project).read_bytes(), env_before)
        self.assertEqual(
            helpers.read_allowlist(self.project),
            ["a.example.com", "b.example.com"],
        )

    # -- integrated (fragment) mode --------------------------------------

    def write_host_compose(self, name: str = "docker-compose.yml") -> pathlib.Path:
        path = self.project / name
        path.write_text(
            'name: "myapp"\nservices:\n  postgres:\n    image: postgres:16\n'
        )
        return path

    def compose_lines(self) -> list[str]:
        return [
            line for line in helpers.compose_path(self.project).read_text().splitlines()
            if line and not line.startswith("#")
        ]

    def test_auto_fragment_with_host_compose(self):
        host = self.write_host_compose()
        before = host.read_bytes()
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            self.assertEqual(init_cmd.run(self.args(no_init=True)), 0)
        self.assertEqual(host.read_bytes(), before)
        lines = self.compose_lines()
        self.assertFalse(lines[0].startswith("name:"))
        compose = "\n".join(lines)
        self.assertIn("  default: {}", compose)
        self.assertIn("      - default", compose)
        self.assertNotIn("sandbox-control", compose)
        self.assertNotIn("docker.sock", compose)
        self.assertNotIn("SANDBOX_CONTROL", compose)
        values = helpers.read_env(helpers.env_path(self.project))
        self.assertEqual(values["SANDBOX_MODE"], "fragment")
        self.assertNotIn("SANDBOX_CONTROL", values)
        self.assertIn("include:", stdout.getvalue())

    def test_standalone_without_host_compose(self):
        self.assertEqual(init_cmd.run(self.args(no_init=True)), 0)
        values = helpers.read_env(helpers.env_path(self.project))
        self.assertEqual(values["SANDBOX_MODE"], "standalone")
        self.assertTrue(self.compose_lines()[0].startswith("name:"))

    def test_standalone_override_with_host_compose(self):
        self.write_host_compose()
        self.assertEqual(init_cmd.run(self.args(no_init=True, standalone=True)), 0)
        compose = "\n".join(self.compose_lines())
        self.assertTrue(self.compose_lines()[0].startswith("name:"))
        self.assertNotIn("sandbox-control", compose)
        self.assertNotIn("docker.sock", compose)
        self.assertEqual(
            helpers.read_env(helpers.env_path(self.project))["SANDBOX_MODE"],
            "standalone",
        )

    def test_override_only_file_is_standalone(self):
        (self.project / "docker-compose.override.yml").write_text("services: {}\n")
        self.assertEqual(init_cmd.run(self.args(no_init=True)), 0)
        self.assertEqual(
            helpers.read_env(helpers.env_path(self.project))["SANDBOX_MODE"],
            "standalone",
        )
        self.assertNotIn("sandbox-control", helpers.compose_path(self.project).read_text())

    def test_compose_in_subdirectory_is_standalone(self):
        sub = self.project / "dev"
        sub.mkdir()
        (sub / "docker-compose.yml").write_text("services: {}\n")
        self.assertEqual(init_cmd.run(self.args(no_init=True)), 0)
        self.assertEqual(
            helpers.read_env(helpers.env_path(self.project))["SANDBOX_MODE"],
            "standalone",
        )

    def test_fragment_without_host_compose(self):
        self.assertEqual(init_cmd.run(self.args(no_init=True, fragment=True)), 0)
        self.assertEqual(
            helpers.read_env(helpers.env_path(self.project))["SANDBOX_MODE"],
            "fragment",
        )
        compose = helpers.compose_path(self.project).read_text()
        self.assertNotIn("sandbox-control", compose)
        self.assertNotIn("docker.sock", compose)

    def test_fragment_rejects_proxy_egress(self):
        self.write_host_compose()
        for mode in ("allowlist", "denylist"):
            with self.assertRaises(helpers.SandboxError):
                init_cmd.run(self.args(no_init=True, egress=mode))
            self.assertFalse(helpers.compose_path(self.project).exists())

    def test_conversion_refused_while_stack_running(self):
        self.assertEqual(init_cmd.run(self.args(no_init=True)), 0)
        self.write_host_compose()
        with mock.patch.object(helpers, "container_exists", return_value=True):
            with self.assertRaises(helpers.SandboxError) as ctx:
                init_cmd.run(self.args(no_init=True, force=True))
        self.assertIn("stop --down", str(ctx.exception))
        self.assertEqual(
            helpers.read_env(helpers.env_path(self.project))["SANDBOX_MODE"],
            "standalone",
        )

    def test_conversion_allowed_when_stopped(self):
        self.assertEqual(init_cmd.run(self.args(no_init=True)), 0)
        self.write_host_compose()
        with mock.patch.object(helpers, "container_exists", return_value=False):
            self.assertEqual(init_cmd.run(self.args(no_init=True, force=True)), 0)
        self.assertEqual(
            helpers.read_env(helpers.env_path(self.project))["SANDBOX_MODE"],
            "fragment",
        )

    def test_pending_conversion_warning(self):
        self.assertEqual(init_cmd.run(self.args(no_init=True)), 0)
        self.write_host_compose()
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            self.assertTrue(helpers.warn_pending_conversion(self.project))
        self.assertIn("init --force", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
