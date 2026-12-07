# Spec Delta

## ADDED Requirements

### Requirement: Fragment initialization
`init` SHALL use fragment mode when `--fragment` is supplied, or when a host Compose file is detected in the project root and `--standalone` is not supplied. `--standalone` SHALL force standalone mode.

#### Scenario: Auto-detect host Compose
- **WHEN** the project contains a root `docker-compose.yml` and the user runs `init` without `--standalone`
- **THEN** `init` generates a fragment without a top-level `name`

#### Scenario: Explicit fragment
- **WHEN** the user passes `--fragment`
- **THEN** `init` generates a fragment even if no host Compose file is detected

#### Scenario: Standalone override
- **WHEN** the user passes `--standalone`
- **THEN** `init` generates a standalone Compose file with its own project name

### Requirement: Host Compose detection scope
Detection SHALL consider only `docker-compose.yml`, `docker-compose.yaml`, `compose.yaml`, and `compose.yml` in the project root. Override files and Compose files in subdirectories MUST NOT select fragment mode.

#### Scenario: Override-only project
- **WHEN** the project root contains only `docker-compose.override.yml`
- **THEN** `init` generates a standalone Compose file

#### Scenario: Compose file in a subdirectory
- **WHEN** the only Compose file is in a subdirectory, not the project root
- **THEN** `init` generates a standalone Compose file

### Requirement: Host Compose immutability
`init` MUST NOT modify an existing host Compose file; it prints the `include` snippet instead.

#### Scenario: Host Compose untouched
- **WHEN** the project already has a root host Compose file
- **THEN** `init` leaves it byte-for-byte unchanged and prints the `include` snippet

### Requirement: Conversion safety
`init` SHALL refuse a standalone <-> fragment mode change while the sandbox container still exists. `run` and `status` SHALL warn when a standalone-initialized project gains a root host Compose file, because `init --force` would switch it to fragment mode.

#### Scenario: Conversion with a running standalone stack
- **WHEN** a standalone sandbox stack is running and the user re-runs `init --force` after adding a root host Compose file
- **THEN** `init` exits non-zero and tells the user to run `sandbox-code stop --down` first

#### Scenario: Host Compose appears later
- **WHEN** a standalone-initialized project gains a root host Compose file and the user runs `run` or `status`
- **THEN** the command warns to re-run `sandbox-code init --force`

### Requirement: Integrated lifecycle
In fragment mode the host project SHALL use `docker compose` for `up`, `down`, `restart`, `logs`, and `ps`. The standalone `run`, `stop`, `logs`, and `status` commands MUST NOT be required for the integrated lifecycle.

#### Scenario: Host Compose lifecycle
- **WHEN** the project runs in fragment mode
- **THEN** `docker compose up -d` starts the host services and OpenCode together

#### Scenario: No dev command
- **WHEN** the user inspects the CLI command list
- **THEN** no `dev` subcommand exists

### Requirement: Fragment and proxy egress conflict
`init` MUST reject fragment mode combined with `--egress allowlist` or `--egress denylist`, whether fragment mode is requested by `--fragment` or selected by auto-detection, because proxy egress does not share the host project network.

#### Scenario: Conflicting flags
- **WHEN** the user passes `--fragment` with a proxy egress mode
- **THEN** `init` exits non-zero and writes no files

#### Scenario: Conversion with proxy egress
- **WHEN** an existing proxy-mode project gains a root host Compose file and the user runs `init --force`
- **THEN** `init` exits non-zero without switching modes and tells the user to pass `--egress direct` or `--standalone`
