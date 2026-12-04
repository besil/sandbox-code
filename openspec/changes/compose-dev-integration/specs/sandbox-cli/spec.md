# Spec Delta

## ADDED Requirements

### Requirement: Fragment initialization
`init` SHALL use fragment mode when `--fragment` is supplied, or when a host `docker-compose.yml` or `compose.yaml` is detected and `--standalone` is not supplied. `--standalone` SHALL force standalone mode. `--no-control` SHALL omit the control service.

#### Scenario: Auto-detect host Compose
- **WHEN** the project contains `docker-compose.yml` and the user runs `init` without `--standalone`
- **THEN** `init` generates a fragment without a top-level `name`

#### Scenario: Explicit fragment
- **WHEN** the user passes `--fragment`
- **THEN** `init` generates a fragment even if no host Compose file is detected

#### Scenario: Standalone override
- **WHEN** the user passes `--standalone`
- **THEN** `init` generates a standalone Compose file with its own project name

#### Scenario: Control disabled
- **WHEN** the user passes `--no-control`
- **THEN** the generated fragment contains no control service

### Requirement: Integrated lifecycle
In fragment mode the host project SHALL use `docker compose` for `up`, `down`, `restart`, `logs`, and `ps`. The standalone `run`, `stop`, `logs`, and `status` commands MUST NOT be required for the integrated lifecycle.

#### Scenario: Host Compose lifecycle
- **WHEN** the project runs in fragment mode
- **THEN** `docker compose up -d` starts the host services, OpenCode, and the control service together

#### Scenario: No dev command
- **WHEN** the user inspects the CLI command list
- **THEN** no `dev` subcommand exists

### Requirement: Fragment and proxy egress conflict
`init` MUST reject `--fragment` combined with `--egress allowlist` or `--egress denylist`, because proxy egress does not share the host project network.

#### Scenario: Conflicting flags
- **WHEN** the user passes `--fragment` with a proxy egress mode
- **THEN** `init` exits non-zero and writes no files
