# Tasks

## 1. Global env helpers

- [x] 1.1 Add `GLOBAL_ENV_PATH` and helpers to read, write, seed, refresh, and migrate the global env file; verify mode 0600 and key preservation.
- [x] 1.2 Add a helper that removes known provider API keys from a project env dictionary; verify no known key remains.

## 2. Init and Compose

- [x] 2.1 Make `init` create/seed `~/.config/sandbox-code/opencode.env` and migrate existing project keys; verify project `.env` contains no provider API keys.
- [x] 2.2 Include the absolute global env path in the generated `opencode` service after `.env`; verify `docker compose config` shows both files.
- [x] 2.3 Preserve password, port, bind, and non-secret project settings during migration; verify re-init behavior.

## 3. Run and build

- [x] 3.1 Make `run` refresh the global env file from the host environment and migrate project keys before Compose starts; verify updated keys reach the container.
- [x] 3.2 Make `build` ensure the global env file exists before `docker compose config`/build; verify a missing file is created.
- [x] 3.3 Verify a key present in the global file but absent from the host environment is preserved.

## 4. Tests

- [x] 4.1 Add unit tests for global env seeding, refresh, preservation, migration, and conflict handling; verify `python3 -m unittest discover tests` passes.
- [x] 4.2 Add init/compose tests for the global env path, project env without API keys, and `--force` regeneration.
- [x] 4.3 Add runtime tests verifying `run` refreshes the global file and migrates project keys.

## 5. Documentation

- [x] 5.1 Update README: API keys section, generated-files `.env` row, `reset` description, data/reset table, security note, troubleshooting.
- [x] 5.2 Update AGENTS.md: `.env` contents, host state, global env gotcha, migration.
- [x] 5.3 Verify every documented command and path.

## Workflow follow-up

- Implement after write access is restored.
- After implementation and verification, archive the change.
