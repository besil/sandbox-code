from __future__ import annotations

import argparse
import contextlib
import io
import os
import pathlib
import subprocess
import tempfile
import unittest
from unittest import mock

from sandboxcode import constants, helpers, runtime


def result(code: int = 0, stdout: str = "", stderr: str = "") -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess([], code, stdout=stdout, stderr=stderr)


def make_args(workspace: pathlib.Path, **overrides):
    values = dict(
        workspace=str(workspace),
        no_cache=False,
        detach=False,
        run_mode=None,
        timeout=1,
        down=False,
        follow=False,
        tail=None,
        service=None,
        purge_data=False,
        yes=True,
        image="sandbox-code:latest",
    )
    values.update(overrides)
    return argparse.Namespace(**values)


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        self.project = self.root / "project"
        (self.project / constants.SANDBOX_DIR).mkdir(parents=True)
        self.project = self.project.resolve()
        self.global_env = self.root / "opencode.env"
        self.patch_global = mock.patch.object(constants, "GLOBAL_ENV_PATH", self.global_env)
        self.patch_global.start()
        self.addCleanup(self.patch_global.stop)
        self.config = self.root / "config"
        self.data = self.root / "data"
        self.config.mkdir()
        self.data.mkdir()
        (self.project / constants.SANDBOX_DIR / constants.COMPOSE_FILE).write_text("services: {}\n")
        helpers.write_env(
            helpers.env_path(self.project),
            {
                "OPENCODE_PASSWORD": "secret",
                "SANDBOX_BIND": "127.0.0.1",
                "SANDBOX_PORT": "4599",
                "SANDBOX_ISOLATED": "0",
                "SANDBOX_CONFIG_DIR": str(self.config),
                "SANDBOX_DATA_DIR": str(self.data),
            },
        )

    def test_build_isolated_pulls_auxiliary_images(self):
        values = helpers.read_env(helpers.env_path(self.project))
        values["SANDBOX_ISOLATED"] = "1"
        helpers.write_env(helpers.env_path(self.project), values)
        fake = mock.Mock(side_effect=[result(0), result(0), result(0)])
        with mock.patch("sandboxcode.runtime._run", fake), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runtime.cmd_build(make_args(self.project)), 0)
        commands = [call.args for call in fake.call_args_list]
        self.assertIn((self.project, "config", "-q"), [c[:3] for c in commands])
        self.assertIn((self.project, "build"), [c[:2] for c in commands])
        self.assertIn((self.project, "pull", "egress-proxy", "port-forward"), [c[:4] for c in commands])

    def test_run_server_follows_logs(self):
        fake = mock.Mock(return_value=result(0))
        stdout = io.StringIO()
        with mock.patch("sandboxcode.runtime._run", fake), \
                mock.patch("sandboxcode.runtime.helpers.wait_for_health", return_value=(True, {})), \
                contextlib.redirect_stdout(stdout):
            self.assertEqual(runtime.cmd_run(make_args(self.project, run_mode="server")), 0)
        output = stdout.getvalue()
        self.assertIn("Server:", output)
        self.assertIn("Password:  secret", output)
        self.assertIn("Client:", output)
        self.assertIn("streaming (Ctrl-C stops the server)", output)
        commands = [call.args for call in fake.call_args_list]
        self.assertIn((self.project, "up", "-d", "--wait", "--remove-orphans"), commands)
        self.assertEqual(fake.call_args.args, (self.project, "logs", "-f"))

    def test_run_refreshes_global_env(self):
        fake = mock.Mock(return_value=result(0))
        with mock.patch("sandboxcode.runtime._run", fake), \
                mock.patch("sandboxcode.runtime.helpers.wait_for_health", return_value=(True, {})), \
                mock.patch.dict(os.environ, {"OPENAI_API_KEY": "runtime-key"}), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runtime.cmd_run(make_args(self.project, run_mode="server")), 0)
        self.assertEqual(
            helpers.read_env(self.global_env).get("OPENAI_API_KEY"),
            "runtime-key",
        )

    def test_build_seeds_missing_config(self):
        self.assertFalse((self.config / "opencode.jsonc").exists())
        fake = mock.Mock(return_value=result(0))
        with mock.patch("sandboxcode.runtime._run", fake), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runtime.cmd_build(make_args(self.project)), 0)
        self.assertTrue((self.config / "opencode.jsonc").is_file())
        self.assertTrue((self.config / "cli.json").is_file())

    def test_run_seeds_missing_config_without_overwriting(self):
        # Existing user config must win; missing files are seeded.
        (self.config / "opencode.jsonc").write_text('{"custom": true}\n')
        self.assertFalse((self.config / "cli.json").exists())
        fake = mock.Mock(return_value=result(0))
        with mock.patch("sandboxcode.runtime._run", fake), \
                mock.patch("sandboxcode.runtime.helpers.wait_for_health", return_value=(True, {})), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runtime.cmd_run(make_args(self.project, run_mode="server")), 0)
        self.assertEqual(
            (self.config / "opencode.jsonc").read_text(),
            '{"custom": true}\n',
        )
        self.assertTrue((self.config / "cli.json").is_file())

    def test_default_password_warning(self):
        values = helpers.read_env(helpers.env_path(self.project))
        values["OPENCODE_PASSWORD"] = constants.DEFAULT_PASSWORD
        helpers.write_env(helpers.env_path(self.project), values)
        fake = mock.Mock(return_value=result(0))
        stderr = io.StringIO()
        with mock.patch("sandboxcode.runtime._run", fake), \
                mock.patch("sandboxcode.runtime.helpers.wait_for_health", return_value=(True, {})), \
                contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(stderr):
            self.assertEqual(runtime.cmd_run(make_args(self.project, run_mode="server")), 0)
        self.assertIn("default password", stderr.getvalue())

    def test_run_waits_for_health(self):
        fake = mock.Mock(return_value=result(0))
        with mock.patch("sandboxcode.runtime._run", fake), \
                mock.patch("sandboxcode.runtime.helpers.wait_for_health", return_value=(True, {})), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runtime.cmd_run(make_args(self.project, run_mode="server")), 0)
        commands = [call.args for call in fake.call_args_list]
        self.assertIn((self.project, "up", "-d", "--wait", "--remove-orphans"), commands)
        self.assertEqual(fake.call_args.args, (self.project, "logs", "-f"))

    def test_run_detached_skips_log_follow(self):
        fake = mock.Mock(return_value=result(0))
        stdout = io.StringIO()
        with mock.patch("sandboxcode.runtime._run", fake), \
                mock.patch("sandboxcode.runtime.helpers.wait_for_health", return_value=(True, {})), \
                contextlib.redirect_stdout(stdout):
            self.assertEqual(
                runtime.cmd_run(make_args(self.project, run_mode="server", detach=True)),
                0,
            )
        commands = [call.args for call in fake.call_args_list]
        self.assertIn((self.project, "up", "-d", "--wait", "--remove-orphans"), commands)
        self.assertFalse(any("logs" in command for command in commands))
        self.assertIn("Logs:      sandbox-code logs -f", stdout.getvalue())

    def test_run_attaches_tui_by_default(self):
        fake = mock.Mock(return_value=result(0))
        stdout = io.StringIO()
        with mock.patch("sandboxcode.runtime._run", fake), \
                mock.patch("sandboxcode.runtime._stdin_is_tty", return_value=True), \
                mock.patch("sandboxcode.runtime._stdout_is_tty", return_value=True), \
                mock.patch("sandboxcode.runtime.helpers.wait_for_health", return_value=(True, {})), \
                mock.patch.dict(os.environ, {"TERM": "xterm-256color"}, clear=True), \
                contextlib.redirect_stdout(stdout):
            self.assertEqual(runtime.cmd_run(make_args(self.project)), 0)
        output = stdout.getvalue()
        self.assertIn("Starting the OpenCode TUI", output)
        self.assertIn("Stopped the sandbox", output)
        for detail in ("Server:", "Password:", "Client:", "Web UI:"):
            self.assertNotIn(detail, output)
        commands = [call.args for call in fake.call_args_list]
        self.assertEqual(
            commands,
            [
                (self.project, "up", "-d", "--wait", "--remove-orphans"),
                (
                    self.project, "exec", "-it", "-w", "/workspace",
                    "-e", "TERM=xterm-256color",
                    "opencode", "opencode", "--server",
                    "http://127.0.0.1:4096",
                ),
                (self.project, "stop"),
            ],
        )

    def test_run_passes_colorterm(self):
        fake = mock.Mock(return_value=result(0))
        with mock.patch("sandboxcode.runtime._run", fake), \
                mock.patch("sandboxcode.runtime._stdin_is_tty", return_value=True), \
                mock.patch("sandboxcode.runtime._stdout_is_tty", return_value=True), \
                mock.patch("sandboxcode.runtime.helpers.wait_for_health", return_value=(True, {})), \
                mock.patch.dict(
                    os.environ,
                    {"TERM": "screen-256color", "COLORTERM": "truecolor"},
                    clear=True,
                ), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runtime.cmd_run(make_args(self.project)), 0)
        command = fake.call_args_list[1].args
        self.assertIn("TERM=screen-256color", command)
        self.assertIn("COLORTERM=truecolor", command)

    def test_run_requires_tty_on_stdin_and_stdout(self):
        for stream, patch_name in (
            ("stdin", "sandboxcode.runtime._stdin_is_tty"),
            ("stdout", "sandboxcode.runtime._stdout_is_tty"),
        ):
            with self.subTest(stream=stream):
                fake = mock.Mock(return_value=result(0))
                with mock.patch("sandboxcode.runtime._run", fake), \
                        mock.patch("sandboxcode.runtime._stdin_is_tty", return_value=True), \
                        mock.patch("sandboxcode.runtime._stdout_is_tty", return_value=True), \
                        mock.patch(patch_name, return_value=False), \
                        contextlib.redirect_stdout(io.StringIO()):
                    with self.assertRaises(helpers.SandboxError) as raised:
                        runtime.cmd_run(make_args(self.project))
                self.assertIn("run server", str(raised.exception))
                fake.assert_not_called()

    def test_run_tui_rejects_detach(self):
        fake = mock.Mock(return_value=result(0))
        with mock.patch("sandboxcode.runtime._run", fake), \
                contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(helpers.SandboxError):
                runtime.cmd_run(make_args(self.project, detach=True))
        fake.assert_not_called()

    def test_run_server_rejects_no_publish(self):
        values = helpers.read_env(helpers.env_path(self.project))
        values["SANDBOX_NO_PUBLISH"] = "1"
        helpers.write_env(helpers.env_path(self.project), values)
        fake = mock.Mock(return_value=result(0))
        with mock.patch("sandboxcode.runtime._run", fake), \
                contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(helpers.SandboxError) as raised:
                runtime.cmd_run(make_args(self.project, run_mode="server"))
        self.assertIn("no-publish", str(raised.exception))
        fake.assert_not_called()

    def test_run_tui_skips_host_health_when_no_publish(self):
        values = helpers.read_env(helpers.env_path(self.project))
        values["SANDBOX_NO_PUBLISH"] = "1"
        helpers.write_env(helpers.env_path(self.project), values)
        fake = mock.Mock(side_effect=[result(0), result(0), result(0)])
        with mock.patch("sandboxcode.runtime._run", fake), \
                mock.patch("sandboxcode.runtime._stdin_is_tty", return_value=True), \
                mock.patch("sandboxcode.runtime._stdout_is_tty", return_value=True), \
                mock.patch("sandboxcode.runtime.helpers.wait_for_health") as health, \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runtime.cmd_run(make_args(self.project)), 0)
        health.assert_not_called()
        self.assertEqual(fake.call_args_list[0].args[:2], (self.project, "up"))

    def test_status_no_publish_uses_container_health(self):
        values = helpers.read_env(helpers.env_path(self.project))
        values["SANDBOX_NO_PUBLISH"] = "1"
        helpers.write_env(helpers.env_path(self.project), values)
        fake = mock.Mock(return_value=result(0, stdout="NAME STATUS\n"))
        stdout = io.StringIO()
        with mock.patch("sandboxcode.runtime._run", fake), \
                mock.patch("sandboxcode.runtime._container_health", return_value=(True, {})), \
                contextlib.redirect_stdout(stdout):
            self.assertEqual(runtime.cmd_status(make_args(self.project)), 0)
        self.assertIn("Server:    TUI only", stdout.getvalue())

    def test_run_server_does_not_require_tty(self):
        fake = mock.Mock(return_value=result(0))
        with mock.patch("sandboxcode.runtime._run", fake), \
                mock.patch("sandboxcode.runtime._stdin_is_tty", return_value=False), \
                mock.patch("sandboxcode.runtime._stdout_is_tty", return_value=False), \
                mock.patch("sandboxcode.runtime.helpers.wait_for_health", return_value=(True, {})), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runtime.cmd_run(make_args(self.project, run_mode="server")), 0)
        self.assertEqual(fake.call_args.args, (self.project, "logs", "-f"))

    def test_run_propagates_tui_failure(self):
        fake = mock.Mock(side_effect=[result(0), result(7), result(0)])
        with mock.patch("sandboxcode.runtime._run", fake), \
                mock.patch("sandboxcode.runtime._stdin_is_tty", return_value=True), \
                mock.patch("sandboxcode.runtime._stdout_is_tty", return_value=True), \
                mock.patch("sandboxcode.runtime.helpers.wait_for_health", return_value=(True, {})), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runtime.cmd_run(make_args(self.project)), 7)
        commands = [call.args for call in fake.call_args_list]
        self.assertEqual(commands[0][:2], (self.project, "up"))
        self.assertEqual(commands[1][:2], (self.project, "exec"))
        self.assertEqual(commands[2], (self.project, "stop"))

    def test_run_tui_ctrl_c_stops_stack(self):
        fake = mock.Mock(side_effect=[result(0), KeyboardInterrupt(), result(0)])
        with mock.patch("sandboxcode.runtime._run", fake), \
                mock.patch("sandboxcode.runtime._stdin_is_tty", return_value=True), \
                mock.patch("sandboxcode.runtime._stdout_is_tty", return_value=True), \
                mock.patch("sandboxcode.runtime.helpers.wait_for_health", return_value=(True, {})), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runtime.cmd_run(make_args(self.project)), 0)
        commands = [call.args for call in fake.call_args_list]
        self.assertEqual(commands[0][:2], (self.project, "up"))
        self.assertEqual(commands[1][:2], (self.project, "exec"))
        self.assertEqual(commands[2], (self.project, "stop"))

    def test_run_tui_interrupt_exit_code_is_zero(self):
        fake = mock.Mock(side_effect=[result(0), result(130), result(0)])
        with mock.patch("sandboxcode.runtime._run", fake), \
                mock.patch("sandboxcode.runtime._stdin_is_tty", return_value=True), \
                mock.patch("sandboxcode.runtime._stdout_is_tty", return_value=True), \
                mock.patch("sandboxcode.runtime.helpers.wait_for_health", return_value=(True, {})), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runtime.cmd_run(make_args(self.project)), 0)
        self.assertEqual(fake.call_args_list[2].args, (self.project, "stop"))

    def test_run_tui_default_password_warning(self):
        values = helpers.read_env(helpers.env_path(self.project))
        values["OPENCODE_PASSWORD"] = constants.DEFAULT_PASSWORD
        helpers.write_env(helpers.env_path(self.project), values)
        fake = mock.Mock(return_value=result(0))
        stderr = io.StringIO()
        with mock.patch("sandboxcode.runtime._run", fake), \
                mock.patch("sandboxcode.runtime._stdin_is_tty", return_value=True), \
                mock.patch("sandboxcode.runtime._stdout_is_tty", return_value=True), \
                mock.patch("sandboxcode.runtime.helpers.wait_for_health", return_value=(True, {})), \
                contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(stderr):
            self.assertEqual(runtime.cmd_run(make_args(self.project)), 0)
        self.assertIn("default password", stderr.getvalue())

    def test_run_tui_health_failure_does_not_attach(self):
        fake = mock.Mock(return_value=result(0))
        with mock.patch("sandboxcode.runtime._run", fake), \
                mock.patch("sandboxcode.runtime._stdin_is_tty", return_value=True), \
                mock.patch("sandboxcode.runtime._stdout_is_tty", return_value=True), \
                mock.patch("sandboxcode.runtime.helpers.wait_for_health", return_value=(False, "timeout")), \
                contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(helpers.SandboxError):
                runtime.cmd_run(make_args(self.project))
        commands = [call.args for call in fake.call_args_list]
        self.assertTrue(any(command[1] == "up" for command in commands))
        self.assertFalse(any(command[1] == "exec" for command in commands))

    def test_run_ctrl_c_stops_stack(self):
        fake = mock.Mock(side_effect=[result(0), KeyboardInterrupt(), result(0)])
        stdout = io.StringIO()
        with mock.patch("sandboxcode.runtime._run", fake), \
                mock.patch("sandboxcode.runtime.helpers.wait_for_health", return_value=(True, {})), \
                contextlib.redirect_stdout(stdout):
            self.assertEqual(runtime.cmd_run(make_args(self.project, run_mode="server")), 0)
        output = stdout.getvalue()
        self.assertIn("Stopping the stack", output)
        commands = [call.args for call in fake.call_args_list]
        self.assertEqual(
            commands,
            [
                (self.project, "up", "-d", "--wait", "--remove-orphans"),
                (self.project, "logs", "-f"),
                (self.project, "stop"),
            ],
        )

    def test_run_health_failure_raises(self):
        fake = mock.Mock(return_value=result(0))
        with mock.patch("sandboxcode.runtime._run", fake), \
                mock.patch("sandboxcode.runtime.helpers.wait_for_health", return_value=(False, "timeout")), \
                contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(helpers.SandboxError):
                runtime.cmd_run(make_args(self.project, run_mode="server"))
        self.assertEqual(fake.call_args.args, (self.project, "stop"))

    def test_run_detached_health_failure_raises(self):
        fake = mock.Mock(return_value=result(0))
        with mock.patch("sandboxcode.runtime._run", fake), \
                mock.patch("sandboxcode.runtime.helpers.wait_for_health", return_value=(False, "timeout")), \
                contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(helpers.SandboxError):
                runtime.cmd_run(make_args(self.project, run_mode="server", detach=True))
        self.assertFalse(
            any(call.args == (self.project, "logs", "-f") for call in fake.call_args_list)
        )

    def test_logs_ctrl_c_does_not_stop_stack(self):
        fake = mock.Mock(side_effect=KeyboardInterrupt())
        with mock.patch("sandboxcode.runtime._run", fake), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runtime.cmd_logs(make_args(self.project, follow=True)), 0)
        self.assertEqual(
            [call.args for call in fake.call_args_list],
            [(self.project, "logs", "-f")],
        )

    def test_stop_and_down(self):
        fake = mock.Mock(return_value=result(0))
        with mock.patch("sandboxcode.runtime._run", fake), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runtime.cmd_stop(make_args(self.project)), 0)
        self.assertEqual(fake.call_args.args, (self.project, "stop"))

        fake = mock.Mock(return_value=result(0))
        with mock.patch("sandboxcode.runtime._run", fake), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runtime.cmd_stop(make_args(self.project, down=True)), 0)
        self.assertEqual(fake.call_args.args, (self.project, "down", "--remove-orphans"))

    def test_logs_service_filter(self):
        fake = mock.Mock(return_value=result(0))
        with mock.patch("sandboxcode.runtime._run", fake):
            self.assertEqual(
                runtime.cmd_logs(make_args(
                    self.project, follow=True, tail=10, service="egress-proxy",
                )),
                0,
            )
        self.assertEqual(
            fake.call_args.args,
            (self.project, "logs", "-f", "--tail", "10", "egress-proxy"),
        )

    def test_status_healthy(self):
        fake = mock.Mock(return_value=result(0, stdout="NAME  STATUS\n"))
        stdout = io.StringIO()
        with mock.patch("sandboxcode.runtime._run", fake), \
                mock.patch("sandboxcode.runtime.helpers.health_check", return_value=(True, {})), \
                contextlib.redirect_stdout(stdout):
            self.assertEqual(runtime.cmd_status(make_args(self.project)), 0)
        self.assertIn("healthy", stdout.getvalue())

    def test_status_unhealthy(self):
        fake = mock.Mock(return_value=result(0, stdout=""))
        with mock.patch("sandboxcode.runtime._run", fake), \
                mock.patch("sandboxcode.runtime.helpers.health_check", return_value=(False, "down")), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runtime.cmd_status(make_args(self.project)), 1)

    def test_clean_keeps_init_script(self):
        init_script = helpers.init_script_path(self.project)
        init_script.write_text("#!/bin/bash\n")
        helpers.write_allowlist(self.project, ["api.example.com"])
        fake = mock.Mock(return_value=result(0))
        with mock.patch("sandboxcode.runtime._run", fake), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runtime.cmd_clean(make_args(self.project)), 0)
        self.assertFalse(helpers.compose_path(self.project).exists())
        self.assertFalse(helpers.env_path(self.project).exists())
        self.assertFalse(helpers.entrypoint_path(self.project).exists())
        self.assertFalse(helpers.allowlist_path(self.project).exists())
        self.assertFalse(helpers.squid_conf_path(self.project).exists())
        self.assertTrue(init_script.exists())

    def test_clean_removes_empty_sandbox_dir(self):
        fake = mock.Mock(return_value=result(0))
        with mock.patch("sandboxcode.runtime._run", fake), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runtime.cmd_clean(make_args(self.project)), 0)
        self.assertFalse(helpers.sb_dir(self.project).exists())

    def test_clean_purge_data(self):
        marker = self.data / "session.db"
        marker.write_text("x")
        state = self.root / "state"
        global_env = state / "config" / "opencode.env"
        shared = state / "opencode" / "config" / "opencode.jsonc"
        for path in (global_env, shared):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("x")
        mirror = self.root / "mirrors" / helpers.workspace_hash(self.project)
        mirror.mkdir(parents=True)
        (mirror / "HEAD").write_text("x")
        fake = mock.Mock(return_value=result(0))
        with mock.patch("sandboxcode.runtime._run", fake), \
                mock.patch.object(constants, "SANDBOX_HOME", state), \
                mock.patch.object(constants, "GITMIRROR_DIR", self.root / "mirrors"), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runtime.cmd_clean(make_args(self.project, purge_data=True)), 0)
        self.assertFalse(marker.exists())
        self.assertFalse(mirror.exists())
        self.assertTrue(global_env.exists())
        self.assertTrue(shared.exists())

    def test_reset_removes_state(self):
        state = self.root / "state"
        (state / "config").mkdir(parents=True)
        (state / "config" / "opencode.env").write_text("x")
        (state / "opencode" / "config").mkdir(parents=True)
        (state / "opencode" / "config" / "opencode.jsonc").write_text("x")
        with mock.patch.object(constants, "SANDBOX_HOME", state), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runtime.cmd_reset(make_args(self.project, yes=True)), 0)
        self.assertFalse(state.exists())

    def test_version_runs_both_clis(self):
        fake = mock.Mock(return_value=result(0))
        with mock.patch("sandboxcode.runtime.subprocess.run", fake):
            self.assertEqual(runtime.cmd_version(make_args(self.project)), 0)
        command = fake.call_args.args[0]
        self.assertIn("opencode --version; openspec --version", command)
        self.assertNotIn("compose", command)


if __name__ == "__main__":
    unittest.main()
