# Proposal

## Why

Users currently need OpenCode installed on the host to open the TUI. That is unnecessary: the sandbox image already contains OpenCode. A user with only Docker should be able to start the stack and work in the OpenCode TUI without installing OpenCode on the host.

## What Changes

- Add `sandbox-code run --cli`. It starts the stack exactly like `run`, waits for `/api/info` health, then attaches the OpenCode TUI inside the running `opencode` container with `docker compose exec -it`.
- The in-container TUI connects to the existing server over `http://127.0.0.1:4096` using the configured `OPENCODE_PASSWORD`. It uses the existing `/workspace`, shared config, and per-project data. The host needs only Docker.
- `--cli` requires an interactive terminal and is mutually exclusive with `-d`/`--detach`. `--timeout` still bounds the health wait.
- When the TUI exits, including on Ctrl-C, the CLI stops the Compose stack and returns. A normal or interrupt exit returns 0; a non-zero TUI exit is propagated.
- CLI mode prints a short start/exit message instead of the server URL, password, and client example. The default-password warning still applies because the server is running.
- The TUI uses the project's existing OpenCode configuration (model, agents, permissions). This change does not add `--model` or other OpenCode argument passthrough.
- No Compose service, entrypoint, generated-file, or host-state changes. Existing projects work as-is.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `sandbox-cli`: `run` gains `--cli`; define interactive TUI mode, TTY and `-d` constraints, stop-on-exit behavior, and CLI-mode output. Narrow the "no TUI commands" rule to exclude external client pairing/connection management rather than an in-sandbox TUI client.
- `opencode-runtime`: the sandbox can attach an in-container TUI client to its own server; connection details become a server-mode output rather than a CLI-mode requirement.
- `network-isolation`: the in-container TUI connects over loopback and does not require the published host port; proxy egress behavior is unchanged.

## Impact

- **Code:** `sandboxcode/cli.py` (`run` argument surface), `sandboxcode/runtime.py` (`cmd_run` CLI branch).
- **Tests:** `tests/test_cli_helpers.py`, `tests/test_runtime.py`.
- **Docs:** `README.md` (quick start, Clients, command table), `AGENTS.md` (architecture, commands, TUI wording).
- **Compatibility:** builds on the pending `run-attached-by-default` change (attached default, `-d`). Archive that change first or treat its behavior as the baseline. No Compose, entrypoint, generated-file, or project-data migration is required; existing projects work as-is.
- **Security:** the server still runs and is exposed as configured, so the existing default-password and LAN warnings remain. The TUI inherits the sandbox filesystem and network isolation. With `--hardened`, the read-only config mount may prevent the TUI from saving settings.
- **Out of scope:** fragment/Compose-integration mode, a serverless standalone TUI, OpenCode argument passthrough, and host-client management.
