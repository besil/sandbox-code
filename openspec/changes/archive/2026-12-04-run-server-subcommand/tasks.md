# Tasks

## 1. CLI argument surface

- [x] 1.1 Replace the `run` `-d`/`--cli` mutually exclusive group with an optional `server` subparser (`dest="run_mode"`); keep `--timeout` on `run`; add `-d`/`--detach` and `--timeout` to `server` (suppress the subparser default so a pre-subcommand timeout survives); verify `run --help` lists `server` and `run server --help` lists `-d`/`--detach`.
- [x] 1.2 Remove `--cli` and update the `run` description/help to say the TUI is the default and `run server` selects server mode; verify `run --cli` and `run -d` exit 2 before Docker.
- [x] 1.3 Update `tests/test_cli_helpers.py` for `run` (default, no mode attr), `run server`, `run server -d`, `run -d` rejection, `--cli` rejection, `--timeout` in both positions, and the `run server --help` text; verify `python3 -m unittest tests.test_cli_helpers` passes.

## 2. Runtime mode dispatch

- [x] 2.1 Refactor `runtime.cmd_run` to resolve `run_mode` (`None` → TUI, `"server"` → server) after the shared startup and health check; verify tests assert the TUI is used when no subcommand is given.
- [x] 2.2 Gate the TUI path on `sys.stdin.isatty()` and `sys.stdout.isatty()` before `up -d --wait`, and emit a diagnostic naming `run server`; verify a test asserts Docker is not invoked and the message is on stderr.
- [x] 2.3 Keep the server path's connection details, log following, `-d` return, health-failure diagnostics, global-env refresh, and egress warnings unchanged; verify tests cover both `run server` and `run server -d`.
- [x] 2.4 Reuse `_run_cli_tui` unchanged for the default path, including `exec -it -w /workspace`, `TERM`/`COLORTERM`, loopback URL, stop-on-exit, and exit-code normalization; verify the existing CLI-mode tests are retargeted to `run`.
- [x] 2.5 Update `tests/test_runtime.py` for default TUI, attached server, detached server, non-TTY default, and the rejected-flag paths; verify `python3 -m unittest tests.test_runtime` passes.

## 3. Documentation

- [x] 3.1 Update `README.md` quick start, command table, Clients section, and troubleshooting: `run` is the TUI, `run server` prints details and follows logs, `run server -d` returns, and non-TTY use points at `run server`.
- [x] 3.2 Update `AGENTS.md` architecture, command table, and in-container TUI gotchas for the new modes; verify every documented invocation matches the parser.

## 4. Integration verification

- [x] 4.1 Run `python3 -m unittest discover tests` and confirm the full suite passes.
- [ ] 4.2 Manually verify direct mode: `run` renders the TUI, uses `/workspace`, and `status` reports the stack stopped after exit; `run server` prints details and follows logs; `run server -d` leaves the stack up.
- [ ] 4.3 Manually verify proxy mode: `run` works in allowlist/denylist mode and reaches a model through the egress proxy; `run server` is unchanged; no published port is required for the TUI.
- [ ] 4.4 Manually verify `run -d`, `run --cli`, `--foreground`, `-f`, and `--no-wait` exit 2 without starting Docker; a non-TTY `run` fails before `up`; Ctrl-C stops in both attached modes; `--hardened` shows the documented read-only-config caveat.

## Workflow follow-up

- Archive `run-attached-by-default`, then `run-cli-mode`, before applying or archiving this change.
- Archive this change after the project's review requirements are satisfied.
