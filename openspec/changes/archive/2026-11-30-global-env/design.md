# Design

## Context

Provider API keys are currently copied into each project's
`.sandbox-code/.env`. The sandbox already has a global OpenCode config
directory, but credentials are duplicated per project. This change moves API
keys into one host-global env file. It does not change ports, OpenCode config,
or host `~/.config/opencode`.

## Goals / Non-Goals

**Goals:**

- Store API keys once per host.
- Make every project use the same global keys automatically.
- Keep per-project `.env` for sandbox settings only.
- Migrate existing project keys without losing them.
- Keep existing secrets out of the workspace and Git.

**Non-Goals:**

- Dynamic ports.
- Sharing `~/.config/opencode` or `~/.local/share/opencode`.
- OAuth credentials in `auth.json` (out of scope).
- Reusing host sessions or the host SQLite database.
- Changing the sandbox OpenCode configuration.

## Decisions

### Global env file path and permissions

The global file is fixed at:

```
~/.config/sandbox-code/opencode.env
```

It is written with mode 0600 and `KEY=VALUE` lines. It sits next to the global
sandbox config and data, and `sandbox-code reset` removes it.

### Seeding and refresh

`init` creates the file when missing and fills it from known API key variables
in the host environment. `run` refreshes keys present in the host environment.

`run` MUST NOT delete a key that is absent from the current host environment:
the file may contain keys set intentionally for the sandbox only. This differs
from the current per-project refresh, which removes absent keys.

### Compose precedence

The generated `opencode` service uses:

```yaml
env_file:
  - .env
  - /absolute/path/to/.config/sandbox-code/opencode.env
```

The global file is last, so it wins on duplicate keys. In practice the project
`.env` no longer contains API keys, so conflicts should be rare.

### Project env contents

`.sandbox-code/.env` keeps only:

- `OPENCODE_PASSWORD`
- `SANDBOX_BIND`
- `SANDBOX_PORT`
- mode flags (`SANDBOX_ISOLATED`, `SANDBOX_NO_INIT`, `SANDBOX_OPENSPEC`)
- data/config paths
- other non-secret settings

Known provider API keys are removed.

### Migration

On `init` or `run`, known keys in a project `.env` are moved to the global file
and removed from the project file. If the global file already has a value, the
global value wins and the project entry is removed. This avoids one project
silently changing credentials used by all projects.

### No host config or data sharing

The host `~/.config/opencode` and `~/.local/share/opencode` are not mounted.
The sandbox config remains `~/.config/sandbox-code/opencode-config`; sessions
and OAuth credentials remain per-project. API-key providers are covered by this
change; OAuth providers are a separate concern.

### Existing projects

Existing generated Compose files do not include the global env file. Re-running
`init --force` regenerates the Compose file and preserves the password, port,
and bind. `run` migrates project keys and refreshes the global file. A project
that is not re-initialized continues to work with its project `.env` keys.

## Risks / Trade-offs

- **Global file contains credentials** → Mode 0600, outside the workspace, and
  removed by `reset`. Backups and shell history should be treated accordingly.
- **A missing global file breaks Compose** → `init`, `build`, and `run` ensure
  the file exists before invoking Compose.
- **Existing Compose files lack the global entry** → Re-init with `--force`;
  document the migration.
- **Conflict during migration** → Global value wins; the project key is removed
  and the user can edit the global file if needed.
- **Stale keys** → `run` updates keys present in the host environment but
  preserves sandbox-only keys; the user can remove stale keys manually.
- **OAuth not covered** → Document that `auth.json` and host data sharing are
  out of scope.

## Migration Plan

1. Run `sandbox-code init --force` in each project to regenerate Compose with
   the global env file.
2. `init`/`run` migrate existing project API keys into the global file.
3. Verify `.sandbox-code/.env` contains no provider API keys.
4. Verify the container receives the expected keys from the global file.
5. Roll back by restoring the previous project `.env` keys; standalone behavior
   is unchanged.

## Open Questions

None blocking the specs. Future work: OAuth/auth.json sharing and a
`sandbox-code auth` management command.
