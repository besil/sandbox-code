# Spec Delta

## Purpose

Defines where sandbox-code keeps persistent host state, how that state is split between sandbox-code configuration and OpenCode configuration/data, and what reset and clean remove.

## ADDED Requirements

### Requirement: Host state root
All sandbox-code host state SHALL live under `~/.sandbox-code`. The system MUST NOT read or write `~/.config/sandbox-code` or any other XDG directory for this state, and SHALL create the root on demand.

#### Scenario: Fresh host
- **WHEN** no host state exists and a command needs persistent state
- **THEN** the system creates `~/.sandbox-code`

#### Scenario: Legacy path ignored
- **WHEN** a `~/.config/sandbox-code` directory exists
- **THEN** the system does not read from, write to, or migrate it

### Requirement: Stale project paths
If a project's recorded config or data path is under `~/.config/sandbox-code`, commands SHALL fail with an error directing the user to `init --force` rather than reading or creating directories at the legacy location.

#### Scenario: Legacy recorded path
- **WHEN** `run` or `status` reads a project environment file whose config or data path is under `~/.config/sandbox-code`
- **THEN** the command exits non-zero and instructs the user to run `init --force`

#### Scenario: Re-initialization repairs paths
- **WHEN** the user runs `init --force` on such a project
- **THEN** the recorded config and data paths point under `~/.sandbox-code`

### Requirement: State layout
Under `~/.sandbox-code`, sandbox-code configuration SHALL live in `config/`, OpenCode configuration in `opencode/config/`, per-project OpenCode data in `opencode/data/projects/<workspace-hash>/`, and disposable `--no-git` repositories in `gitmirror/<workspace-hash>/`. The system MUST NOT create a `serve/` directory.

#### Scenario: Layout created
- **WHEN** a project is initialized
- **THEN** `config/`, `opencode/config/`, and `opencode/data/projects/<workspace-hash>/` exist under `~/.sandbox-code`

#### Scenario: No legacy serve directory
- **WHEN** a fresh state root is inspected
- **THEN** it contains no `serve/` directory

### Requirement: Shared config and per-project data
`opencode/config/` SHALL be shared by every project and mounted at `/home/ubuntu/.config/opencode`. Each project's `opencode/data/projects/<workspace-hash>/` SHALL be mounted at `/home/ubuntu/.local/share/opencode` and MUST NOT be visible to another project.

#### Scenario: Config shared
- **WHEN** two projects run concurrently
- **THEN** both mount the same `~/.sandbox-code/opencode/config` directory

#### Scenario: Data isolated
- **WHEN** two projects run concurrently
- **THEN** each project sees only its own data directory

#### Scenario: Config persists
- **WHEN** a project is stopped and started again
- **THEN** shared OpenCode configuration changes remain in place

### Requirement: State location overrides
`--config-dir` and `--data-dir` SHALL override the shared config and project data locations. The resolved absolute paths SHALL be recorded in the project environment file.

#### Scenario: Config override
- **WHEN** `init` runs with `--config-dir PATH`
- **THEN** the project mounts `PATH` as its shared OpenCode config

#### Scenario: Data override
- **WHEN** `init` runs with `--data-dir PATH`
- **THEN** the project mounts `PATH` as its OpenCode data directory

### Requirement: Reset and clean
`reset` SHALL delete the entire `~/.sandbox-code` root. `clean --purge-data` SHALL remove only the project's data directory and git mirror, preserving `config/` and `opencode/config/`.

#### Scenario: Reset removes host state
- **WHEN** the user runs `reset`
- **THEN** `~/.sandbox-code` no longer exists

#### Scenario: Purge keeps shared state
- **WHEN** the user runs `clean --purge-data`
- **THEN** the project's data and git mirror are removed while `config/` and `opencode/config/` remain

#### Scenario: Clean keeps project data
- **WHEN** the user runs `clean` without `--purge-data`
- **THEN** the project's data and git mirror remain
