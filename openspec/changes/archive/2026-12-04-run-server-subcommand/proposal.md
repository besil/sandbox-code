# Proposal

## Why

`run` currently has two behaviours selected by flags: the default follows Compose logs and `--cli` attaches the in-container OpenCode TUI. The TUI is the sandbox's primary interactive surface, so the common path is opt-in while the server path is the unnamed default. The server path is still needed for remote clients, log inspection, scripts, and background starts. Modelling `run` as an interactive command with an explicit `server` subcommand makes the common path the default and keeps the server path discoverable.

## What Changes

- **BREAKING** `sandbox-code run` (and the no-subcommand default) SHALL attach the in-container OpenCode TUI instead of following logs.
- Add `sandbox-code run server`: start the stack, wait for health, print connection details, and follow logs.
- Add `-d`/`--detach` to `run server`: start, wait for health, print details, and return while the stack keeps running.
- Remove `--cli`. `-d`/`--detach` belongs to `run server`; `run -d` and `run --cli` are rejected as unknown arguments (exit 2).
- `run` (TUI mode) requires an interactive terminal on stdin and stdout. A non-TTY invocation exits non-zero before starting Docker and points at `run server`.
- `--timeout` bounds the health wait in both modes and is accepted on `run` and `run server`.
- TUI exit, including Ctrl-C, stops the stack and returns 0; a non-zero TUI exit is propagated after stopping. Ctrl-C in `run server` stops the stack; `run server -d` leaves it running.
- TUI mode omits the URL, password, client example, and web UI URL; `run server` prints them. The default-password warning remains in both modes.
- No Compose, entrypoint, generated-file, or host-state changes. Existing projects work as-is.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `sandbox-cli`: `run` defaults to the in-container TUI and gains a `server` subcommand; `-d`/`--detach` moves under `server`; `--cli` is removed; terminal, lifecycle, and output rules follow the selected mode.
- `opencode-runtime`: health-wait and connection-detail requirements follow `run` (TUI) and `run server` instead of a `--cli` flag.

## Impact

- **Code:** `sandboxcode/cli.py` (`run` argument surface), `sandboxcode/runtime.py` (`cmd_run` mode dispatch and TTY gate).
- **Tests:** `tests/test_cli_helpers.py`, `tests/test_runtime.py`.
- **Docs:** `README.md` (quick start, command table, Clients, troubleshooting), `AGENTS.md` (architecture, command table, TUI gotchas).
- **Compatibility:** **BREAKING.** Scripts that call `run` must use `run server`; `run -d` becomes `run server -d`; `run --cli` is removed. Depends on the pending `run-attached-by-default` and `run-cli-mode` changes: archive them first so the `sandbox-cli` baseline is current.
- **Security:** the server still runs and is published as configured, so the default-password and LAN warnings apply in both modes. The TUI inherits the sandbox filesystem and network isolation; with `--hardened`, the read-only config mount may prevent settings writes.
- **Out of scope:** a top-level `server` command, a serverless standalone TUI, OpenCode argument passthrough, host-client pairing/management, and fragment/Compose-integration mode.
