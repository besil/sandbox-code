# Proposal

## Why

Host state is split by name and buried under XDG: sandbox-code's own configuration and OpenCode's shared configuration and per-project data all live directly under `~/.config/sandbox-code`. That conflates sandbox-code configuration with OpenCode state and makes the relationship between shared configuration and per-project data unclear. Consolidating everything under a single `~/.sandbox-code` root, with an explicit `config/` versus `opencode/` split, makes ownership obvious and gives OpenCode state a stable, self-describing home.

This is a greenfield relocation: existing host state under `~/.config/sandbox-code` is treated as disposable and is not migrated.

## What Changes

- **BREAKING**: Move the host state root from `~/.config/sandbox-code` to `~/.sandbox-code`. No migration, compatibility symlink, or automatic rewrite of existing state.
- Introduce a two-level layout under the new root:
  - `config/` for sandbox-code's own configuration, including the global `opencode.env` (mode 0600).
  - `opencode/config/` for the OpenCode configuration shared by every project.
  - `opencode/data/projects/<workspace-hash>/` for each project's OpenCode data.
  - `gitmirror/<workspace-hash>/` for disposable `--no-git` repositories.
- Keep container mount targets unchanged: the shared config at `/home/ubuntu/.config/opencode` and per-project data at `/home/ubuntu/.local/share/opencode`.
- Remove the legacy `serve/` host directory and the `clean` logic that removed it; greenfield installs have no legacy egress state.
- Retarget the default `--config-dir` and `--data-dir` values and the generated Compose env-file reference to the new paths. Both overrides remain supported.
- **BREAKING**: `reset` now deletes `~/.sandbox-code`, and projects initialized before this change must be rebuilt with `init --force`.

## Capabilities

### New Capabilities
- `host-state`: the host filesystem contract for sandbox-code state, including the root location, the `config/` versus `opencode/` split, shared versus per-project ownership, and reset/clean behavior.

### Modified Capabilities
- `global-credentials`: the global API key file moves to `~/.sandbox-code/config/opencode.env`.
- `sandbox-cli`: the global env seeding scenario refers to the new root.
- `project-compose`: the generated Compose env-file scenario points at the new global env path.

## Impact

- **Code**: `sandboxcode/constants.py` defines the new root and derived paths. `helpers.py`, `runtime.py`, `compose.py`, and `init_cmd.py` consume those constants; `SERVE_ROOT`, `serve_dir()`, and the legacy-serve block in `clean` are removed.
- **Tests**: `tests/` patches constants, so most tests follow automatically; `SERVE_ROOT` patches and the legacy-serve assertion are removed, and layout assertions are added.
- **Docs**: `AGENTS.md` and `README.md` path references and layout tables.
- **Unchanged**: container paths, image contents, networking, egress modes, CLI command surface, and per-project OpenCode data isolation.
