# Design

## Context

See `proposal.md` for motivation. Today `cmd_run` always starts with `docker compose up -d --wait --remove-orphans`, polls `/api/info`, prints connection details, and returns. Its old `--foreground` branch already demonstrated the attached behaviour by running `docker compose logs -f` after startup; the change promotes that branch to the default, makes the old default opt-in as `-d`, and removes the now-redundant flags.

The Compose service is a long-lived server, so the CLI attachment must not own the container lifecycle. `docker compose up -d` keeps containers independent of the CLI process; closing the terminal or interrupting the log follower only ends the client.

## Goals / Non-Goals

**Goals:**
- Make `run` start the stack, print connection details, and follow logs by default.
- Preserve the existing detached lifecycle behind `-d`/`--detach`.
- Make Ctrl-C stop the Compose services, matching `docker compose up`.
- Remove `--foreground`/`-f` and `--no-wait` so `-d` is the only attachment switch.
- Keep the health check in both modes, bounded by `--timeout`.

**Non-Goals:**
- Changing Compose generation, health checks, images, or egress policy.
- Handling SIGTERM/SIGHUP: closing the terminal still leaves the server running.
- Adding a log-tail limit or log filtering option.
- Attaching to the OpenCode TUI or managing clients.

## Decisions

### Start detached, then follow logs

Use the existing `up -d --wait --remove-orphans` plus host health poll, print connection details, then `logs -f`. Do not replace this with a plain attached `docker compose up`.

Why: the detached start keeps the container independent of the CLI, preserves the typed health-failure diagnostic before log streaming, and lets connection details print cleanly before logs. An attached `compose up` would mix Compose build/start output with server logs; the CLI reproduces the one behaviour we want from it (stopping on Ctrl-C) explicitly.

Alternative considered: `docker compose up --wait` attached. Rejected because `--wait` implies detach, and the attached form loses the typed health gate and prints Compose's startup output; stopping on Ctrl-C is handled explicitly instead.

### Ctrl-C stops the stack and returns 0

Catch `KeyboardInterrupt` around the startup and log-follow path, run `docker compose stop`, and return 0. Stop, not `down`: this matches what an interrupted `docker compose up` leaves behind — containers stopped, data and configuration intact.

Why 0 rather than Compose's 130: ending an attached `run` with Ctrl-C is the normal path, so the CLI reports that the stop succeeded rather than an error.

Only SIGINT is handled. SIGTERM and SIGHUP keep the current behaviour, so closing the terminal leaves the stack running, unlike `docker compose up`. This is deliberate: `run` is expected to sit on a workstation or SSH session, and a dropped connection must not kill a long-running agent. `-d` remains the way to leave the server running after the CLI exits.

Alternative considered: propagate the interrupt as exit 130 and let `main` handle it. Rejected because that path leaves the containers running.

### Add `-d`/`--detach`; remove the legacy foreground flags

Add an argparse `-d`/`--detach` flag that selects the old return-after-start path. Do not keep `--foreground`/`-f` as aliases: attachment is the default, so they carry no information and only add a second name for the same state. Removing them makes the surface exactly two modes, matching `docker compose up` and `docker compose up -d`, and makes `run -f` fail loudly instead of silently doing nothing.

With the conflicting flags gone, `-d` is a plain argument alongside `--timeout`; no mutually exclusive group is needed.

Alternative considered: keep `--foreground`/`-f` as hidden, accepted no-ops for compatibility. Rejected because a flag that is accepted but has no effect is harder to reason about than a clean error, and the aliases were introduced recently enough that the compatibility cost is negligible.

### `-d` selects attachment only; both modes wait for health

`-d` changes whether the CLI follows logs, nothing else. Both modes run `up -d --wait --remove-orphans`, poll `/api/info`, and honour `--timeout`. Remove `--no-wait`: its only purpose was to return quickly from a detached start, and `-d` should still report a failed start rather than exit 0 on a dead container.

Trade-off: there is no fire-and-forget mode. A user who needs one can lower `--timeout`, or run `docker compose up -d` directly against the generated file.

Alternative considered: keep `--no-wait` for detached fire-and-forget. Rejected because it splits one concept (start and return) across two flags and hides startup failures.

### Follow the full log history

Use `logs -f` without a tail limit, matching the old attached path. A freshly started stack has little history; re-running against a long-running stack replays more output, which is acceptable and can be bounded later without a spec change.

## Risks / Trade-offs

- **Scripts expect `run` to return** → Documented **BREAKING** change; use `-d`. README and command tables call out the migration.
- **Callers use `-f`/`--foreground`/`--no-wait`** → Removed; `run` exits 2 as unknown arguments. Called out under Compatibility.
- **No fire-and-forget mode** → `-d` always health-checks; use a short `--timeout` or `docker compose up -d` directly.
- **Terminal close during log follow** → SIGTERM/SIGHUP are not handled, so containers keep running; only the CLI attachment ends. Deliberate divergence from `docker compose up`.
- **Accidental Ctrl-C kills the server** → Intended, matching Compose; use `-d` when the server must outlive the CLI.
- **Long log history on re-run** → Full `logs -f` may replay old output. Mitigation: users can use `sandbox-code logs --tail`; a follow-tail option can be added later.
- **Log follower failure** → Return the `docker compose logs` exit code (0 on Ctrl-C) so a failed follow is visible without turning it into a startup failure.
- **Test mocks blur `up` and `logs`** → Update runtime tests to assert call order and distinguish the two Compose commands.

## Migration Plan

1. Release the CLI change with `-d` support, remove the legacy flags, and advertise the two modes in the `run` help text.
2. Update README/AGENTS examples to show the attached default and `run -d` for background use.
3. Rollback is a revert of the CLI change; generated project files and running stacks are unaffected.
