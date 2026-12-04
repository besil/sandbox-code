# Design

## Context

See `proposal.md` — Why. The sandbox already runs `opencode serve` in the `opencode` container, with `/workspace`, shared config, per-project data, and `OPENCODE_PASSWORD` in the container environment. `run` starts that stack, waits for `/api/info`, and then follows logs or returns with `-d`.

The new requirement is narrower than a serverless mode: users without a host OpenCode install need the TUI rendered in their terminal. The existing server is the natural backend for that TUI. The design therefore attaches a second process inside the already-running container rather than changing the container lifecycle or adding a Compose service.

## Goals / Non-Goals

**Goals:**

- Attach the OpenCode TUI inside the running `opencode` container so the host needs only Docker.
- Reuse the existing server, authentication, workspace, config, and per-project data.
- Keep the change small: no Compose, entrypoint, generated-file, or host-state changes.
- Preserve the existing server-mode behavior and external-client path.
- Stop the stack when the interactive session ends.

**Non-Goals:**

- A serverless standalone TUI or a second `cli` service.
- OpenCode argument passthrough (`--model`, `--agent`, `mini`, etc.); the TUI uses the configured defaults.
- Fragment/Compose-integration mode; `run --cli` targets the standalone lifecycle.
- Managing host clients or changing the host TUI workflow.
- Multiple simultaneous projects or shared global data.

## Decisions

### Attach a TUI client to the existing server

Use `docker compose exec -it` against the running `opencode` service to run:

```text
opencode --server http://127.0.0.1:4096
```

Why: the server is already the project's single source of truth for sessions, config, plugins, permissions, and tool execution. A TUI client gets all of that without a second database or a second server. The host needs only Docker, and the TUI version always matches the image.

Alternatives considered:

- **One-off `docker compose run --rm -it` with `opencode --standalone`.** Rejected: the init-script marker lives in the mounted data directory, so a fresh container would skip re-installing system packages that were lost with the container filesystem. It also creates a second data store while the server data directory is shared.
- **A dedicated persistent `cli` Compose service with `--standalone`.** Rejected: more Compose generation, profile-aware `stop`/`clean`, a second container, and the same init-marker problem on recreation. The server + client design avoids all of it.
- **Host `opencode --server` client.** Rejected: it requires the host OpenCode install this change is meant to avoid.

### Run the TUI over loopback

The TUI connects to `http://127.0.0.1:4096` inside the container. `OPENCODE_PASSWORD` is already in the container environment, so no new secret plumbing is needed. The TUI uses the service's `working_dir` (`/workspace`) and does not receive a directory argument, so the server resolves the session to `/workspace`.

This works in direct and proxy modes. In proxy modes the container is internal-only, but loopback is still available; the TUI does not need the published port or the port-forwarder. External clients keep using the existing publication path.

### Pass terminal environment and require a TTY

`run --cli` requires `stdin` to be a terminal. It passes `TERM` and, when present, `COLORTERM` to `docker compose exec` so truecolor themes and sizing work. The Compose CLI allocates the pseudo-TTY with `-it`, and the service's `working_dir` keeps the TUI in `/workspace`.

Why: the TUI needs raw mode, alternate-screen support, mouse/keyboard input, and resize signals. Without a TTY it cannot render correctly, so the CLI rejects non-interactive use before starting the stack.

### Use the configured model and agents; no passthrough

`run --cli` launches the TUI with no extra OpenCode arguments. The project's `config/opencode.jsonc` already selects the model, agents, and permissions. This keeps the CLI surface small and matches the current configuration.

Alternative considered: support `run --cli -- <opencode args>`. Deferred; it adds parsing and reserved-flag handling (`--server`, `--standalone`) for little benefit while the config already covers model and agent selection.

### Stop the stack when the TUI exits

On a normal TUI exit, Ctrl-C, or a TUI failure, the CLI runs `docker compose stop`. A normal or interrupt exit returns 0; a non-zero TUI exit is propagated.

Why: the user asked for the interactive session to own the lifecycle. `stop`, not `down`, preserves containers, init-installed packages, and project data for the next run. This matches the existing `run` Ctrl-C behavior.

Alternative considered: leave the server running after the TUI exits. Rejected by the user; it also makes the command feel incomplete.

### Keep server-mode output and warnings

CLI mode prints a short start message and an exit message instead of the server URL, password, client example, and web UI URL. `status` remains the place to inspect connection details. The default-password warning still prints before the TUI attaches because the server is still running and exposed as configured.

Why: the user does not need connection details to use the in-container TUI, but the server's exposure has not changed, so skipping the security warning would be misleading.

### Validate before starting the stack

The CLI rejects `--cli` combined with `-d`/`--detach` and rejects a non-TTY invocation before the `up -d --wait` call. Health failures use the existing diagnostic and log-showing path and do not attach the TUI.

Why: starting a server only to fail on a bad terminal or a contradictory flag wastes time and leaves a stack the user did not intend.

## Risks / Trade-offs

- **TUI rendering differences across terminals** → Pass `TERM`/`COLORTERM`, keep the image's UTF-8 locale, and document recommended truecolor terminals. The existing host-client path already has the same terminal assumptions.
- **Signal handling between Python, Docker Compose, and the TUI** → Let the TUI own the terminal; run `docker compose stop` in the exit path and treat `KeyboardInterrupt` as a normal exit. Manual verification covers Ctrl-C.
- **Server remains exposed while the TUI is attached** → Keep the default-password warning; document that CLI-only projects should use `--bind 127.0.0.1`. The change does not alter publication.
- **`--hardened` read-only config** → The TUI may fail to save `cli.json` settings. The data directory remains writable, so sessions work; document the limitation.
- **Clipboard/editor integration inside the container** → Host clipboard and host editor integration may not work. The TUI's shell and tools stay inside the sandbox; this is expected and documented.
- **Multiple TUI clients** → They all connect to one server, so this is safe by design. The change does not add a lock or a single-client restriction.
- **TUI exits while the server is unhealthy** → The exec returns an error; the CLI stops the stack and surfaces the exit code. Use `sandbox-code logs` for details.
- **Pending `run-attached-by-default` change** → The main `sandbox-cli` spec is stale until that change is archived. Archive it first, or treat its attached-default + `-d` behavior as the baseline when applying this delta.
- **Fragment mode** → `run --cli` is not part of the fragment lifecycle. Users of the pending `compose-dev-integration` change can run the equivalent `docker compose exec` manually; adding a fragment-mode command is out of scope.

## Migration Plan

1. Archive `run-attached-by-default` so the `run` lifecycle baseline is current.
2. Release the CLI/runtime change and update README/AGENTS. No generated files or project data change, so existing projects do not need `init --force`.
3. Rollback is a revert of the CLI/runtime change; running stacks and data are unaffected.
