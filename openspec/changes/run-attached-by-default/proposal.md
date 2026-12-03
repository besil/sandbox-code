# Proposal

## Why

`sandbox-code run` currently starts the server detached and returns immediately, so the user sees connection details but not what the server is doing. For an interactive `run`, staying attached to the logs is more useful; the detached behaviour should remain available explicitly for scripts and unsupervised use. The command surface should mirror `docker compose up` and `docker compose up -d`: two modes, one switch.

## What Changes

- **BREAKING** `run` (and the default command) SHALL follow Compose logs after a successful health check instead of returning immediately.
- Add `-d` / `--detach` to `run` to request the current background behaviour: start, wait for health, print connection details, and return.
- Pressing Ctrl-C while `run` is attached SHALL stop the Compose services and exit 0, matching `docker compose up`.
- Remove `--foreground` / `-f`: attached mode is the default, so the flags carry no information and SHALL be rejected as unknown arguments.
- Remove `--no-wait`: `-d` is the only attachment switch, and both modes SHALL wait for health so a failed start is reported instead of returning success.
- Keep `--timeout` as the bound on the health wait in both modes.
- Update the printed connection details to tell the user how to detach and that the server keeps running.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `sandbox-cli`: The run lifecycle defaults to attached log streaming, adds `-d`/`--detach`, and removes the legacy `--foreground`/`-f` and `--no-wait` flags.

## Impact

- **Code:** `sandboxcode/runtime.py` (`cmd_run`), `sandboxcode/cli.py` (`run` argument surface).
- **Tests:** `tests/test_runtime.py`, `tests/test_cli_helpers.py`.
- **Docs:** `README.md` (quick start, example output, command table), `AGENTS.md` (architecture and command table).
- **Compatibility:** Scripts that rely on `run` returning after startup must pass `-d`. `--foreground`/`-f` and `--no-wait` are now rejected as unknown arguments (exit 2). `-d` always waits for health, bounded by `--timeout`; there is no fire-and-forget mode. Ctrl-C now stops the stack; closing the terminal still leaves it running.
- **Unchanged:** Compose generation, image contents, health endpoint, connection details, `stop`, `logs`, `status`, and egress policy.
