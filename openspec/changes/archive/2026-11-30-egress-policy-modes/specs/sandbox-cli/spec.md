# Spec Delta

## MODIFIED Requirements

### Requirement: Features inspection
`sandbox-code features` SHALL print the enabled project options without starting or stopping the stack. It SHALL report SSH, GitHub, no-git, hardening, egress mode, init-script state, OpenSpec, bind/port, image, data/config paths, and the active egress list count when a proxy mode is used. It MUST require an initialized project.

#### Scenario: Default project
- **WHEN** the user runs `sandbox-code features` in an initialized project
- **THEN** it prints the enabled and disabled features without invoking Docker

#### Scenario: Isolated project
- **WHEN** the project uses the isolated profile
- **THEN** it prints the allowlist count and path

#### Scenario: Allowlist project
- **WHEN** the project uses allowlist egress
- **THEN** it prints `Egress: allowlist` and the allowlist count/path

#### Scenario: Denylist project
- **WHEN** the project uses denylist egress
- **THEN** it prints `Egress: denylist` and the denylist count/path

#### Scenario: Direct egress
- **WHEN** the project uses `--egress direct`
- **THEN** it prints `Egress: direct` and no active proxy list

#### Scenario: Uninitialized project
- **WHEN** `.sandbox-code/docker-compose.yml` is missing
- **THEN** the command exits non-zero and instructs the user to run `sandbox-code init`

## ADDED Requirements

### Requirement: Egress CLI options
`init` SHALL expose `--egress direct|allowlist|denylist`, `--allow DOMAIN`, `--deny DOMAIN`, and `--hardened`. `--allow` and `--deny` SHALL be mutually exclusive and mode-specific. `--egress direct` MUST reject list flags. `--isolated` SHALL be accepted as a deprecated alias for `--hardened --egress allowlist`.

#### Scenario: Egress mode selection
- **WHEN** the user passes `--egress denylist`
- **THEN** the project is configured for denylist egress

#### Scenario: Invalid list flag
- **WHEN** the user passes `--allow` with denylist mode
- **THEN** `init` rejects the command before writing files

#### Scenario: Deprecated isolated flag
- **WHEN** the user passes `--isolated`
- **THEN** the CLI warns and applies `--hardened --egress allowlist`
