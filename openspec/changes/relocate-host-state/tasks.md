# Tasks

## 1. Relocate the host state root

- [x] 1.1 Update `sandboxcode/constants.py` so `SANDBOX_HOME` is `HOME / ".sandbox-code"`, `CONFIG_DIR` is `SANDBOX_HOME / "opencode" / "config"`, `DATA_ROOT` is `SANDBOX_HOME / "opencode" / "data" / "projects"`, `GLOBAL_ENV_PATH` is `SANDBOX_HOME / "config" / "opencode.env"`, and `GITMIRROR_DIR` stays `SANDBOX_HOME / "gitmirror"`; verify `python3 -c "from sandboxcode import constants; print(constants.SANDBOX_HOME, constants.CONFIG_DIR, constants.GLOBAL_ENV_PATH)"` prints the new paths.
- [x] 1.2 Remove `SERVE_ROOT` from `constants.py`, delete `helpers.serve_dir()`, and remove the legacy-serve removal block from `runtime.cmd_clean`; verify `grep -rn "SERVE_ROOT\|serve_dir" sandboxcode` returns nothing.
- [x] 1.3 Update tests that patched or asserted `SERVE_ROOT` (`tests/test_init.py`, `tests/test_isolated.py`, `tests/test_runtime.py`) and add `tests/test_host_state.py` asserting the new constants layout and that `clean` no longer touches a `serve/` path; verify `python3 -m unittest discover tests` passes.
- [x] 1.4 Update the host-state path references and layout table in `AGENTS.md` and `README.md` (`API keys`, `reset`, `status` sample, layout table, troubleshooting) to the new root; verify `grep -rn "~/.config/sandbox-code" AGENTS.md README.md` returns no matches.

## 2. Fail fast on stale projects

- [x] 2.1 Add a helper that reports whether a project's recorded `SANDBOX_CONFIG_DIR` or `SANDBOX_DATA_DIR` is under `~/.config/sandbox-code`, and call it from `runtime.cmd_run`, `runtime.cmd_build`, and `runtime.cmd_status` before any Docker invocation or host-directory creation; verify a unit test in `tests/test_host_state.py` shows a non-zero exit and an `init --force` message.
- [x] 2.2 Confirm `init --force` rewrites such a project to the new defaults; add an init test asserting the recorded config and data paths point under `~/.sandbox-code`; verify `python3 -m unittest tests.test_init` passes.
- [x] 2.3 Verify `reset` deletes `~/.sandbox-code` and `clean --purge-data` keeps `config/` and `opencode/config/`; update `tests/test_runtime.py` accordingly and run `python3 -m unittest tests.test_runtime tests.test_host_state`.
- [x] 2.4 Add the migration note to `README.md`: back up and remove `~/.config/sandbox-code`, then re-run `init --force` per project; verify the documented commands match the CLI flags (`grep -n "init --force" README.md`).

## 3. Integration verification

- [x] 3.1 Run `python3 -m unittest discover tests` and `openspec validate "relocate-host-state" --strict`; verify both pass.
- [x] 3.2 Run `init` in a throwaway project with a temporary `HOME` and verify it creates `~/.sandbox-code/config/`, `~/.sandbox-code/opencode/config/`, and `~/.sandbox-code/opencode/data/projects/<hash>/` and no `~/.config/sandbox-code` or `serve/` directory.
- [x] 3.3 Scan the repo for `~/.config/sandbox-code` outside `openspec/changes/archive/`; verify the only remaining mentions are intentional: the `LEGACY_SANDBOX_HOME` guard, the README migration note, and the pending spec deltas (the main specs sync on archive).

## Workflow follow-up

- Archive the change after review and verification.
