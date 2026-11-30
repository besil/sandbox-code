# Spec Delta

## MODIFIED Requirements

### Requirement: Secrets and environment
`init` SHALL set a password, defaulting to `sandbox-code`, write it to `.env` with mode 0600, and keep provider API keys out of the project `.env`. API keys SHALL live in the global env file; `init` SHALL seed it and `run` SHALL refresh it. `init`, `run`, and `status` SHALL warn while the default password is in use. `run` SHALL preserve the password, port, and bind settings.

#### Scenario: Default password
- **WHEN** a new project is initialized without `--password`
- **THEN** `.env` contains `OPENCODE_PASSWORD=sandbox-code`

#### Scenario: Default password warning
- **WHEN** the default password is in use
- **THEN** `init`, `run`, and `status` warn that the sandbox is reachable with a known password

#### Scenario: Password override
- **WHEN** the user passes `--password <secret>`
- **THEN** `.env` contains the supplied password instead of the default

#### Scenario: Password preservation
- **WHEN** `init` runs again without `--password`
- **THEN** the existing password is preserved

#### Scenario: API key refresh
- **WHEN** the host environment contains a provider API key at `run` time
- **THEN** the key is written to the global env file and available to the container

#### Scenario: No API keys in project env
- **WHEN** `init` finishes
- **THEN** `.sandbox-code/.env` contains no known provider API key variable

## ADDED Requirements

### Requirement: Compose env files
The generated Compose file SHALL include both `.sandbox-code/.env` and the
absolute global env path on the `opencode` service, with the global file last.

#### Scenario: Global env included
- **WHEN** the Compose file is generated
- **THEN** the `opencode` service has `.env` followed by `~/.config/sandbox-code/opencode.env`

#### Scenario: Existing project regenerated
- **WHEN** an existing project is initialized with `--force`
- **THEN** the regenerated Compose file includes the global env file
