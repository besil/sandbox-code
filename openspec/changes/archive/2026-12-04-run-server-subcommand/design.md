# Design

## Context

After `run-attached-by-default` and `run-cli-mode`, `run` starts the stack, waits for health, prints connection details, and follows logs; `-d` returns; `--cli` attaches an in-container TUI and stops the stack when it exits. The main spec is current only after both changes are archived. This change inverts the selection: the TUI becomes `run` with no flag, and the server behaviours move under `run server`.

## Goals / Non-Goals

**Goals:**

- Make the in-container TUI the default `run` path.
- Keep the server attach/detach behaviours available, explicit, and unchanged in effect.
- Keep one way to select each mode and no ambiguous combinations.
- Preserve health checking, global-env refresh, egress warnings, and stop-on-exit behaviour.

**Non-Goals:**

- A top-level `server` command or a second Compose service.
- OpenCode argument passthrough (`--model`, `--agent`, etc.).
- Changing Compose generation, the entrypoint, image contents, mounts, or egress policy.
- Host-client pairing/management or a serverless standalone TUI.
- Fragment/Compose-integration mode.

## Decisions

### Model `run` with an optional `server` subcommand

Use `run` for the TUI and `run server` for server mode, with `-d`/`--detach` on `server`.

Why: the mode is part of the command, not a boolean modifier. Help output lists `server` as a subcommand, `run server --help` works naturally, and the grammar has one way to select each mode.

Alternatives considered:

- **`--server` flag** (the original plan): rejected because it keeps two boolean mode flags and reverses the meaning of the default.
- **Top-level `sandbox-code server`**: rejected; the user's mental model is "run the thing, or run its server", and a top-level command would split the lifecycle across two commands.
- **Positional `run server`** without a subparser: rejected; help and per-mode options are worse.

### Make the TUI the default

Why: the sandbox exists to run the agent, and the image already contains the TUI. A host with Docker should not need an extra flag or a host OpenCode install. The server path remains one short subcommand away.

This is breaking; scripts that relied on `run` following logs must use `run server` or `run server -d`.

### Attached server by default under `server`

`run server` follows logs until interrupted; `run server -d` returns after health and leaves the stack running.

Why: this preserves the two existing server behaviours exactly. `-d` is a modifier of server mode, not a third mode.

### Remove `--cli`; reject `run -d`

The TUI is the default, so `--cli` carries no information. `-d` is scoped to `server`, so `run -d` is rejected as an unknown argument (exit 2, before Docker starts).

Why: one way to select each mode; ambiguous or redundant flags are worse than a clear rejection. Document `run server -d` in the migration notes.

### Require a TTY for `run`, not for `server`

Check `stdin` and `stdout` before `up`. If either is not a terminal, exit non-zero with a diagnostic naming `run server`.

Why: the TUI needs raw mode, alternate screen, resize, and mouse input. Checking only stdin is insufficient because a piped stdout still breaks rendering. Failing before `up` avoids starting a stack that cannot be attached. `run server` remains usable in CI and pipes.

Alternative considered: auto-fallback to `run server` with a notice. Rejected because it makes `run` mean different things depending on the environment and hides the mode switch.

### Accept `--timeout` in both positions

`run --timeout N` and `run server --timeout N` both bound the health wait. If both are supplied, the subcommand value wins.

Why: both modes wait for health, and users will naturally put the flag after `server`. Implementation should use a shared parent parser or suppress the subparser default so a pre-subcommand value is not clobbered.

### Reuse the existing TUI and server paths

`_run_cli_tui` stays as-is: same `docker compose exec -it -w /workspace`, `TERM`/`COLORTERM`, loopback URL, and stop-on-exit. `cmd_run` selects the path from `run_mode`; the server path keeps the current print-details/logs/detach code.

Why: the mechanics are already specified and tested; this change is about selection and compatibility, not the container client.

### Output and warning

TUI mode prints a start message and an exit hint but no connection details. `run server` prints the URL, password, client example, and web UI URL. Both keep the default-password warning because the server is running and exposed as configured.

Why: connection details are noise for an in-container TUI, but the security posture has not changed.

## Risks / Trade-offs

- **Breaking scripts:** `run` no longer follows logs; `run -d` and `run --cli` fail. Mitigation: document `run server` and `run server -d`; keep the failures early and explicit.
- **Nested argparse quirks:** optional subparsers can clobber parent option defaults. Mitigation: use distinct or suppressed defaults and test both `--timeout` positions.
- **Non-TTY CI:** the default `run` now fails. Mitigation: the diagnostic names `run server`; docs show the CI form.
- **Docs drift:** README/AGENTS currently describe `--cli`. Mitigation: update the quick start, command table, Clients section, and gotchas in the same change.
- **Hardened projects:** the read-only config mount may block `cli.json` writes. Unchanged from `run-cli-mode`; document it.
- **Naming overlap:** `run server` is unrelated to the OpenCode client flag `opencode --server URL`. Docs should distinguish "server mode" from the client invocation.
- **Unarchived dependencies:** this delta modifies `Interactive CLI mode`, `CLI mode terminal constraints`, and `CLI mode default-password warning`, which `run-cli-mode` adds. They do not exist in the main spec until that change is archived. Archive `run-attached-by-default`, then `run-cli-mode`, before validating or applying this change.

## Migration Plan

1. Archive `run-attached-by-default`, then `run-cli-mode`, so `openspec/specs/sandbox-cli/spec.md` reflects attached logs, `-d`, and the opt-in TUI.
2. Update the CLI, tests, and docs in one change. No Compose, entrypoint, generated-file, or project-data migration is needed; existing projects work as-is.
3. Rollback is a revert of the CLI/runtime change. Running stacks and data are unaffected.
