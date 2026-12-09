# Spec Delta

## MODIFIED Requirements

### Requirement: Generated file set
`sandbox-code init` SHALL create `.sandbox-code/docker-compose.yml`, `.sandbox-code/.env` with mode 0600, `.sandbox-code/entrypoint.sh`, and `.sandbox-code/sandbox-init.sh`. The init script SHALL be copied from the repository template unless `--no-init` is supplied; an existing script MUST NOT be overwritten. `--init-template` SHALL be accepted as a compatibility flag. Proxy egress modes SHALL also create `.sandbox-code/squid.conf` and the active list file, plus `SANDBOX_EGRESS_MODE` in `.env`.

#### Scenario: First initialization
- **WHEN** the user runs `sandbox-code init` in a project without `.sandbox-code/`
- **THEN** the four files are created and `sandbox-init.sh` is fully commented

#### Scenario: No init script
- **WHEN** the user passes `--no-init`
- **THEN** `sandbox-init.sh` is not created and the entrypoint skips it

#### Scenario: Existing init script
- **WHEN** `.sandbox-code/sandbox-init.sh` already exists
- **THEN** `init` preserves its contents

#### Scenario: Compatibility flag
- **WHEN** the user passes `--init-template`
- **THEN** `init` accepts the flag and creates the template when it is absent

#### Scenario: Isolated egress files
- **WHEN** the user initializes with `--isolated`
- **THEN** `.sandbox-code/allowlist.txt` and `.sandbox-code/squid.conf` are created

#### Scenario: Allowlist egress files
- **WHEN** the user initializes with `--egress allowlist`
- **THEN** `.sandbox-code/allowlist.txt` and `.sandbox-code/squid.conf` are created

#### Scenario: Denylist egress files
- **WHEN** the user initializes with `--egress denylist`
- **THEN** `.sandbox-code/denylist.txt` and `.sandbox-code/squid.conf` are created

#### Scenario: Direct egress
- **WHEN** the user initializes with `--egress direct`
- **THEN** no egress list or Squid configuration is created

### Requirement: Config and data mounts
The stack SHALL mount the shared OpenCode config directory read-write by default and the per-project data directory read-write. With `--config-ro`, `--hardened`, or `--isolated`, the config mount SHALL be read-only.

#### Scenario: Default config
- **WHEN** the project is initialized without hardening flags
- **THEN** the config mount is writable

#### Scenario: Read-only config
- **WHEN** the project is initialized with `--config-ro` or `--hardened`
- **THEN** the container cannot modify the shared config files

### Requirement: Default network stack
With `--egress direct`, the generated stack SHALL contain a single service on the default bridge network and publish `${SANDBOX_BIND}:${SANDBOX_PORT}:4096`. With `--egress allowlist` or `--egress denylist`, it SHALL contain the proxy stack instead. The default bind address SHALL be `0.0.0.0` and the default port SHALL be `4096`.

#### Scenario: Default exposure
- **WHEN** the project is initialized without `--bind`, `--port`, or a proxy egress mode
- **THEN** the Compose file publishes `0.0.0.0:4096:4096`

#### Scenario: Proxy egress
- **WHEN** the project is initialized with `--egress allowlist` or `--egress denylist`
- **THEN** the Compose file contains the proxy stack and no direct port on `opencode`

## ADDED Requirements

### Requirement: Egress init options
`init` SHALL support `--egress direct|allowlist|denylist`, `--allow DOMAIN`, `--deny DOMAIN`, and `--hardened`. `--allow` SHALL be valid only with allowlist mode; `--deny` only with denylist mode. `--egress direct` MUST reject both list flags. `--isolated` SHALL be a deprecated alias for `--hardened --egress allowlist`.

#### Scenario: Allowlist initialization
- **WHEN** the user passes `--egress allowlist --allow api.example.com`
- **THEN** the Compose file uses the proxy stack and the allowlist

#### Scenario: Denylist initialization
- **WHEN** the user passes `--egress denylist --deny bad.example.com`
- **THEN** the Compose file uses the proxy stack and the denylist

#### Scenario: Direct with list flag
- **WHEN** the user passes `--egress direct --allow api.example.com`
- **THEN** `init` exits non-zero and writes no files

#### Scenario: Deprecated isolated alias
- **WHEN** the user passes `--isolated`
- **THEN** `init` warns and generates `--hardened --egress allowlist`
