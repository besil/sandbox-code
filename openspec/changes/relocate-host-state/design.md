# Design

## Context

See `proposal.md` - Why. The current implementation centralizes host paths in `sandboxcode/constants.py`:

```python
SANDBOX_HOME    = HOME / ".config" / "sandbox-code"
CONFIG_DIR      = SANDBOX_HOME / "opencode-config"
GLOBAL_ENV_PATH = SANDBOX_HOME / "opencode.env"
DATA_ROOT       = SANDBOX_HOME / "opencode-data" / "projects"
SERVE_ROOT      = SANDBOX_HOME / "serve"
GITMIRROR_DIR   = SANDBOX_HOME / "gitmirror"
```

Every consumer derives from these constants (`helpers.py`, `compose.py`, `runtime.py`, `init_cmd.py`), and the generated Compose file bakes the absolute `GLOBAL_ENV_PATH`; the project `.env` bakes absolute `SANDBOX_CONFIG_DIR` and `SANDBOX_DATA_DIR`. Tests patch the constants rather than hard-coding paths.

## Goals / Non-Goals

**Goals:**
- One host root, `~/.sandbox-code`, with an explicit `config/` versus `opencode/` split.
- Shared OpenCode config across projects; per-project OpenCode data.
- Delete legacy `serve/` handling.
- Keep container mount targets, image, networking, and CLI surface unchanged.

**Non-Goals:**
- Migrating or reading `~/.config/sandbox-code`. Greenfield only.
- Changing where the container mounts config/data.
- Changing egress, hardening, or OpenCode permissions.
- Introducing an environment variable to relocate the root (overrides remain per-project flags).

## Decisions

**D1: Root is `~/.sandbox-code`, not an XDG path.**
A single self-describing directory keeps sandbox-code state together and matches the requested mental model. Alternative: `~/.local/state/sandbox-code` or `$XDG_STATE_HOME`; rejected because the project already uses dot-directories and the user asked for one root. Trade-off: non-XDG tooling will not discover it automatically.

**D2: `config/` holds sandbox-code configuration; `opencode/` holds OpenCode state.**

```
~/.sandbox-code/
├── config/opencode.env                 # sandbox-code config (global API keys, 0600)
├── opencode/config/                    # OpenCode config shared by all projects
├── opencode/data/projects/<hash>/      # per-project OpenCode data
└── gitmirror/<hash>/                   # --no-git mirrors (not OpenCode state)
```

`gitmirror/` stays at the root because it belongs to sandbox-code, not OpenCode. Alternative: nest it under `opencode/data/`; rejected as semantically wrong and it would couple mirror cleanup to OpenCode data.

**D3: Container mount targets are unchanged.**
`opencode/config` still mounts at `/home/ubuntu/.config/opencode` and `opencode/data/projects/<hash>` at `/home/ubuntu/.local/share/opencode`. Only host paths change, so `compose.py` needs no container-path edits - it already consumes `cfg.config_dir` / `cfg.data_dir`.

**D4: Greenfield, with a fail-fast guard for stale projects.**
No migration, symlink, or path rewriting. However, a project initialized before the move records absolute paths under `~/.config/sandbox-code`; Docker would silently create empty source directories if `run` proceeded. `run`/`status` therefore detect recorded paths under the legacy root and exit with a message to run `init --force`. Alternative: silently fall back to new defaults; rejected because it masks missing config and splits data.

**D5: Remove legacy `serve/` support.**
`SERVE_ROOT`, `helpers.serve_dir()`, and the `cmd_clean` legacy-serve block are deleted. With no pre-existing state, there is nothing to clean. Alternative: keep the block for old installs; rejected by the greenfield decision and it would reference a path the new layout never creates.

**D6: Keep overrides but rebase their defaults.**
`--config-dir` and `--data-dir` continue to accept absolute paths and are persisted in `.env`. Their defaults become `~/.sandbox-code/opencode/config` and `~/.sandbox-code/opencode/data/projects/<hash>`; the stale-path guard only rejects paths under the legacy root.

## Risks / Trade-offs

- **Users lose old keys/sessions if they delete `~/.config/sandbox-code` before backing up** → document the manual deletion step and the new path prominently in the README and release note; the code never deletes the old root.
- **Existing projects fail until re-initialized** → the D4 guard turns silent misconfiguration into an actionable error naming `init --force`.
- **Old directory reappears via Docker** → the guard runs before any Docker command, and paths are never created at the legacy location.
- **`config/opencode.env` is easy to confuse with `opencode/config/`** → document the layout as a table and keep the file name `opencode.env` to signal it contains OpenCode provider keys.
- **Non-XDG location surprises users expecting `~/.config`** → one-line note in README; overrides cover unusual setups.

## Migration Plan

1. Back up anything needed from `~/.config/sandbox-code` (global keys, project data).
2. Remove or archive `~/.config/sandbox-code`.
3. Run `init` (or `init --force`) per project to generate paths under `~/.sandbox-code`.
4. Verify with `status` and `features` that config/data paths resolve under the new root.
5. Rollback: revert the code change; old state is not restored automatically, so the backup from step 1 is the rollback path.

## Open Questions

None.
