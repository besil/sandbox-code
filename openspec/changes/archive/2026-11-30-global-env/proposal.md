# Proposal

## Why

Every project currently gets its own copy of the API keys in
`.sandbox-code/.env`. That means configuring the same keys again for every
project, and the keys are duplicated across the host.

The sandbox already has a global OpenCode configuration directory. API keys
should be global too: set them once, use them from every project.

## What Changes

- Add a single global API key file:

  ```
  ~/.config/sandbox-code/opencode.env
  ```

  Mode `0600`, `KEY=VALUE` lines, containing the provider API keys.

- `sandbox-code init` SHALL create the global file from the host environment
  when it does not exist. `sandbox-code run` SHALL refresh it from the current
  host environment.
- Every generated Compose file SHALL include the global file via `env_file`,
  after the project `.env`, so the global value wins when the same key appears
  in both.
- The per-project `.sandbox-code/.env` SHALL keep only sandbox settings:
  password, bind, port, mode flags, and other non-secret project settings. It
  SHALL no longer store provider API keys.
- On the next `init`/`run`, known API keys found in an existing project `.env`
  SHALL be copied to the global file and removed from the project file.
- No change to sandbox OpenCode configuration. The existing global
  `~/.config/sandbox-code/opencode-config` remains the source of truth. Host
  `~/.config/opencode` is not mounted or imported.
- No dynamic-port change in this proposal. Port behavior stays as it is.

## Capabilities

### New Capabilities

- `global-credentials`: A host-global API-key environment shared by every
  project, including seeding, refresh, migration from per-project env files, and
  precedence rules.

### Modified Capabilities

- `project-compose`: Include the global env file in the generated stack and
  remove provider API keys from the per-project `.env`.
- `sandbox-cli`: `init` seeds the global file; `run` refreshes it; existing
  per-project keys are migrated once.

## Open Questions

- Should `run` always refresh the global file from the host environment, or
  only when it is missing?
- If the global file already has a different value for a provider, which side
  wins during migration: the global file or the project `.env`?
- Are OAuth credentials in `~/.local/share/opencode/auth.json` out of scope?
  The current decision is yes: this change covers API-key providers only and
  does not share the host data directory.
- Should the global file path be configurable, or fixed at
  `~/.config/sandbox-code/opencode.env`?

## Documentation

- README: replace the per-project API-keys description with the global
  `~/.config/sandbox-code/opencode.env` model, including creation, mode 0600,
  precedence, and the manual bridge until automation lands.
- README: update the generated-files `.env` row, the `reset` description, the
  data/reset table, and the security note about API keys.
- AGENTS.md: update the `.env` and host-state layout, and add a gotcha for the
  global env file and migration.

## Impact

- **Code:** `sandboxcode/helpers.py`, `compose.py`, `init_cmd.py`, `runtime.py`;
  tests.
- **Compose:** one additional absolute `env_file` entry for `opencode`.
- **Host state:** new `~/.config/sandbox-code/opencode.env` with mode 0600.
- **Security:** the global file contains provider credentials. It is outside
  the workspace and not committed. The sandbox config is unchanged.
- **Docs:** README and AGENTS.md must document the global file, seeding,
  refresh, precedence, and migration.
- **Compatibility:** existing projects keep working; their API keys move to the
  global file on the next `init`/`run`. Pinned ports and current port behavior
  are unchanged.
