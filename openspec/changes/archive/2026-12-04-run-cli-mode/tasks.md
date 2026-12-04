# Tasks

## 1. CLI argument surface

- [x] 1.1 Add `--cli` to the `run` subparser in `sandboxcode/cli.py`, mutually exclusive with `-d`/`--detach`; verify `run --help` lists `--cli` and `run --cli -d` exits 2 before starting Docker.
- [x] 1.2 Update the `run` help text to describe the in-container TUI, the no-host-install path, and that the stack is stopped when the TUI exits; verify `run --help` matches the implemented behavior.
- [x] 1.3 Update `tests/test_cli_helpers.py` for `--cli` parsing, the `-d` conflict, and unchanged server-mode flags; verify `python3 -m unittest tests.test_cli_helpers` passes.

## 2. Runtime CLI mode

- [x] 2.1 Add a `cli` branch in `runtime.cmd_run` that shares the existing initialization, global-env refresh, egress warnings, `up -d --wait`, and `wait_for_health` path with server mode; verify a runtime test asserts startup and health run before the TUI command.
- [x] 2.2 Validate `--cli` before startup: require `sys.stdin.isatty()` and reject a non-interactive invocation with a clear diagnostic; verify a runtime test covers the non-TTY path and that Docker is not invoked.
- [x] 2.3 Build the container exec command with `-it`, `-w /workspace`, `TERM`, optional `COLORTERM`, and `opencode --server http://127.0.0.1:4096`; verify the runtime test asserts the exact `docker compose exec` arguments.
- [x] 2.4 Stop the Compose services when the TUI exits and on `KeyboardInterrupt`; return 0 for a normal or interrupt exit and propagate a non-zero TUI exit; verify tests assert the `stop` command and both exit-code paths.
- [x] 2.5 Print a short CLI-mode start/exit message, retain the default-password warning, and do not print the server URL, password, client example, or web UI URL; verify output assertions cover the warning and the absence of connection details.
- [x] 2.6 Update `tests/test_runtime.py` with CLI-mode coverage for command order, TTY handling, exec arguments, stop-on-exit, and exit codes; verify `python3 -m unittest tests.test_runtime` passes.

## 3. Documentation

- [x] 3.1 Update `README.md` quick start, command table, and Clients section for `run --cli`: no host OpenCode install, TUI attaches inside the sandbox, the stack stops on exit, and `--bind 127.0.0.1` is recommended for CLI-only projects; verify every documented command matches the implementation.
- [x] 3.2 Update `AGENTS.md` architecture, command table, and TUI wording: the sandbox still does not manage external clients, but it can attach a TUI inside the sandbox; add gotchas for TTY-only use, stop-on-exit, and `--hardened` read-only config; verify the docs match the spec and code.

## 4. Integration verification

- [x] 4.1 Run `python3 -m unittest discover tests` and confirm the full suite passes.
- [ ] 4.2 Manually verify direct mode: `sandbox-code run --cli` renders the TUI with no host OpenCode binary required, uses `/workspace`, and `sandbox-code status` reports the stack stopped after the TUI exits.
- [ ] 4.3 Manually verify proxy mode: `run --cli` works in allowlist or denylist mode, the TUI reaches a model through the egress proxy, and no published port is required for the TUI itself.
- [ ] 4.4 Manually verify `run --cli -d` exits 2, a non-TTY invocation fails with a diagnostic, Ctrl-C stops the stack, and `--hardened` runs with the documented read-only-config caveat.
- [ ] 4.5 Manually verify server mode is unchanged: `run -d` still starts the server and prints connection details, and `run` still follows logs and stops on Ctrl-C.

## Workflow follow-up

- Archive `run-attached-by-default` first if it is still pending, so the `sandbox-cli` run-lifecycle baseline is current.
- Archive this change after the project's review requirements are satisfied.
